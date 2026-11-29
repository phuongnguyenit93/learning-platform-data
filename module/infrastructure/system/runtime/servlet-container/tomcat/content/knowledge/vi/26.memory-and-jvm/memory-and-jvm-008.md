# Session, cache và upload giữ bộ nhớ như thế nào

Một ứng dụng Java chạy trên **Apache Tomcat** có thể gặp hiện tượng bộ nhớ tăng dần, GC liên tục, response chậm hoặc bị hệ điều hành/container chấm dứt dù lượng HTTP request không tăng. Ba nguyên nhân rất thường gặp là **HTTP session giữ đồ thị object quá lớn**, **cache không có giới hạn tăng trưởng**, và **upload được đệm trong RAM hoặc file tạm mà không được giải phóng đúng vòng đời**. Những vấn đề này liên hệ trực tiếp với kiến trúc Servlet, bộ quản lý session, webapp classloader, JVM heap, bộ nhớ native và cách Tomcat xử lý multipart request.

Không phải mọi byte liên quan session, cache và upload đều nằm trong **Java heap**. Một object `byte[]` được giữ bởi `HttpSession` thuộc heap; `ByteBuffer.allocateDirect()` sử dụng vùng nhớ direct/native; file multipart tạm có thể nằm trên disk hoặc `tmpfs` và chịu giới hạn khác; file đã xóa nhưng còn mở vẫn có thể chiếm dung lượng. Nếu chỉ tăng `-Xmx` mà không xác định nguồn đang giữ tài nguyên, sự cố thường tái diễn hoặc chuyển thành **container OOMKilled**, cạn disk, thiếu file descriptor hay GC pause dài.

Bài học hướng dẫn cách hình dung đồ thị tham chiếu giữ object, tính quy mô bộ nhớ theo số session và cache entries, cấu hình session và upload an toàn, giới hạn cache bằng TTL/weight, điều tra retained heap/native memory, phòng ngừa leak khi redeploy WAR và thiết kế runbook production. Ví dụ dùng Jakarta Servlet cho Tomcat 10.1; Tomcat 9 sử dụng namespace `javax.servlet`. Hành vi chính xác của Manager, multipart parser, cache library, JVM và container runtime phụ thuộc phiên bản và cấu hình thực tế.

## 1. Kết quả cần đạt sau bài học

Sau bài này, bạn có thể:

1. Phân biệt heap used, committed, max, retained objects, direct/native memory và storage tạm.
2. Giải thích vì sao `HttpSession`, `static Map`, cache và upload buffer có thể giữ object sống lâu.
3. Nhận diện **GC roots** và đường tham chiếu làm object không được giải phóng.
4. Dự toán memory theo số active sessions, kích thước session, cache capacity và upload concurrency.
5. Cấu hình session timeout, invalidation, quản lý attributes và replication/persistence có kiểm soát.
6. Thiết kế cache bounded, TTL/TTI, weight, eviction và chống cache stampede.
7. Sử dụng `@MultipartConfig` và streaming file upload thay vì đọc toàn bộ vào `byte[]`.
8. Hiểu ranh giới giữa giới hạn request ở Connector, Servlet multipart và reverse proxy.
9. Phân biệt Java `OutOfMemoryError`, native memory pressure, container OOM và disk exhaustion.
10. Dùng metrics, JFR, `jcmd`, heap dump và load test để xác định nguyên nhân có bằng chứng.
11. Ngăn webapp classloader leak và tài nguyên tồn tại sau undeploy/redeploy.
12. Hoàn thiện checklist và runbook xử lý memory pressure trên Tomcat production.

## 2. Sơ đồ: những nơi session, cache và upload chiếm tài nguyên

```mermaid
flowchart TB
    CLIENT["HTTP clients"]
    TOMCAT["Tomcat JVM / Servlet container"]
    SESSION["Session Manager<br/>HttpSession → attributes"]
    CACHE["Application Cache<br/>Caffeine / Map / framework"]
    MULTI["Multipart upload parser"]
    HEAP["Java heap<br/>objects, byte[], maps, buffers"]
    NATIVE["Native / direct memory<br/>NIO, TLS, thread stacks"]
    DISK["Temp disk hoặc tmpfs<br/>multipart files"]
    EXTERNAL["External state<br/>Redis, object storage"]
    CLIENT --> TOMCAT
    TOMCAT --> SESSION --> HEAP
    TOMCAT --> CACHE --> HEAP
    TOMCAT --> MULTI
    MULTI --> HEAP
    MULTI --> DISK
    TOMCAT --> NATIVE
    SESSION -. "Nếu cấu hình external" .-> EXTERNAL
    CACHE -. "Nếu cấu hình distributed" .-> EXTERNAL
    DISK -. "Sau xác thực/scan/commit" .-> EXTERNAL
```

Một cấu hình sử dụng **disk-backed upload** không có nghĩa upload dùng `0 bytes heap`: parser và code ứng dụng vẫn có metadata, stream buffers và object tạm. Ngược lại, lưu một file 200 MiB trên disk không đồng nghĩa heap tăng 200 MiB; điều này chỉ xảy ra nếu code hoặc framework đọc và giữ lượng dữ liệu tương ứng trong RAM.

## 3. Heap, native, direct buffer và disk khác nhau như thế nào?

| Vùng tài nguyên | Ví dụ phát sinh | Giới hạn/quan sát phổ biến |
|---|---|---|
| **Java heap** | Session attributes, cache entries, `byte[]`, object DTO, Strings | `-Xmx`, JVM memory metrics, heap dump |
| **Metaspace/non-heap** | Class metadata, classloader, dynamic proxy | Metaspace metrics, class unloading, JVM flags |
| **Direct/native memory** | NIO direct buffers, TLS/native libraries, allocations ngoài heap | Process RSS, BufferPoolMXBean, Native Memory Tracking khi bật |
| **Thread stack** | Request threads, executor threads, background workers | Thread count, OS/JVM native memory, `-Xss` |
| **Filesystem disk** | Multipart temp file, log file, persisted sessions | Disk usage, inode, disk quota |
| **tmpfs/ephemeral memory-backed storage** | `/tmp` hoặc volume `emptyDir.medium=Memory` | tmpfs usage; có thể tính vào container memory cgroup |
| **External storage** | Redis session, cache cluster, S3/object storage | Giới hạn và metrics của hệ thống tương ứng |

**`Xmx` chỉ giới hạn Java heap**, không phải toàn bộ memory footprint của tiến trình. Một Tomcat có heap thấp hơn giới hạn container vẫn có thể bị OOMKilled do direct memory, Metaspace, stacks, buffers hoặc tmpfs.

Trong thực tế cần theo dõi ít nhất **JVM heap after-GC**, process RSS, container working set/limit và filesystem usage. Đây là những phép đo khác nhau, không được cộng/trừ tùy tiện khi chúng có vùng chồng lấp.

## 4. GC root và retained memory: tại sao object còn sống?

Garbage Collector giải phóng object **không còn được tham chiếu tới từ GC roots**. GC roots có thể gồm live thread stacks, static references từ class đang hoạt động, JNI handles và các nguồn khác do JVM quản lý.

Ví dụ:

```mermaid
flowchart LR
    ROOT["GC root / container"]
    MANAGER["Tomcat Session Manager"]
    SESSION["HttpSession"]
    CART["CartState"]
    LIST["List<OrderLine>"]
    IMAGES["byte[] ảnh / attachment"]
    ROOT --> MANAGER --> SESSION --> CART --> LIST --> IMAGES
```

Nếu session còn hiệu lực và thuộc tính `cart` giữ `CartState`, toàn bộ object graph có thể vẫn sống dù request HTTP tạo nó đã kết thúc. Một số khái niệm quan trọng:

- **Shallow size:** kích thước riêng của object.
- **Retained size:** lượng heap sẽ có thể được giải phóng nếu object đó và các object chỉ còn sống vì nó trở nên unreachable.
- **Allocation rate:** tốc độ tạo object mới.
- **Live set:** lượng object còn sống qua các lần GC.
- **Memory leak:** tài nguyên không còn hữu ích nhưng vẫn được tham chiếu; khác với cache lớn nhưng có chủ đích.

Một object `HttpSession` nông có thể nhỏ, nhưng attributes của nó kéo theo List, Map, entity graph và các mảng lớn. Vì vậy, **đếm session không đủ**; cần biết object graph của mỗi session đang giữ gì.

## 5. Session, cache và upload khác nhau về vòng đời

| Cơ chế | Ai thường giữ tham chiếu? | Vòng đời mong đợi | Rủi ro chính |
|---|---|---|---|
| `HttpSession` | Tomcat Session Manager | Từ khi tạo tới invalidate/expire/stop | Giữ object lâu sau request, nhân với số user |
| Local cache | Application bean/static reference | Tới TTL/eviction/invalidate/shutdown | Tăng không giới hạn hoặc giữ key/value cũ |
| Request upload buffer | Multipart parser / request | Trong lúc parse và xử lý request | Peak memory cao theo số upload đồng thời |
| Upload temp file | Container/parser hoặc ứng dụng | Tới cleanup/move/expiry | Đầy disk/tmpfs, orphan files |
| App-managed executor/ThreadLocal | Thread, shared executor, static singleton | Tới khi task hoàn tất/stop | Giữ request, session, byte[] sau request |
| Distributed session/cache | Redis hoặc external store | Theo TTL/eviction ở nơi lưu | Tăng memory ở hệ ngoài, vẫn có local buffers |

Nguy cơ thường đến từ **chồng lấp vòng đời**: upload kết thúc nhưng byte[] bị lưu vào session; cache có TTL nhưng executor giữ object trong queue; WAR bị undeploy nhưng thread của ứng dụng vẫn tham chiếu classloader cũ.

## 6. HttpSession được tạo và giữ trong Tomcat thế nào?

Một client gửi cookie session (thường là `JSESSIONID`, tùy cấu hình) để Tomcat định vị phiên HTTP. Container quản lý `HttpSession` và các attributes của nó trong một Manager gắn với web application.

```mermaid
sequenceDiagram
    participant B as Browser
    participant T as Tomcat
    participant M as Session Manager
    participant S as HttpSession
    B->>T: GET /cart + session cookie
    T->>M: Tìm session tương ứng
    M-->>T: Session còn hợp lệ
    T->>S: getAttribute("cart")
    S-->>T: CartState / object graph
    T-->>B: HTTP response
    Note over M,S: Attributes vẫn được giữ sau response
```

**Session không bị xóa khi một request kết thúc.** Nó tồn tại theo vòng đời session, có thể bao gồm các request của nhiều tab hoặc nhiều lần truy cập. Tính memory theo **số session active trong Manager**, không chỉ theo số request đang chạy.

Nếu request không cần tạo phiên, gọi `request.getSession(false)` thay vì `getSession()` hoặc `getSession(true)`, bởi các cách sau có thể tạo session mới khi chưa có.

## 7. Ví dụ: lưu dữ liệu session đủ nhỏ

Mẫu Servlet minh họa lưu tối đa 20 mã sản phẩm, **không lưu đối tượng file hoặc toàn bộ entity graph**:

```java
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import jakarta.servlet.http.HttpSession;
import java.io.IOException;
import java.util.ArrayList;
import java.util.List;

@WebServlet("/cart/add")
public class CartServlet extends HttpServlet {
    @Override
    protected void doPost(
            HttpServletRequest request,
            HttpServletResponse response) throws IOException {

        String sku = request.getParameter("sku");
        if (sku == null || !sku.matches("[A-Z0-9-]{1,32}")) {
            response.sendError(400, "Invalid SKU");
            return;
        }

        HttpSession session = request.getSession(true);
        @SuppressWarnings("unchecked")
        List<String> previous =
            (List<String>) session.getAttribute("cartSkus");

        List<String> next = previous == null
            ? new ArrayList<>()
            : new ArrayList<>(previous);

        if (next.size() >= 20) {
            response.sendError(409, "Cart item limit reached");
            return;
        }

        next.add(sku);
        session.setAttribute("cartSkus", next);
        response.setStatus(HttpServletResponse.SC_NO_CONTENT);
    }
}
```

Ví dụ giúp minh họa kích thước bounded, nhưng **không phải code production hoàn chỉnh**: nhiều request đồng thời cùng một session có thể race khi đọc/sửa cart; cần đồng bộ hoặc lưu trạng thái ở datastore có cơ chế versioning/transaction. API cũng phải có CSRF protection và authorization phù hợp.

Nên lưu **ID hoặc dữ liệu tối thiểu**, thay vì một graph Hibernate/JPA `Entity` có lazy collections, JDBC `Connection`, request/response, `InputStream` hoặc `byte[]` của ảnh upload.

## 8. Tại sao phiên ít người dùng vẫn có thể chiếm nhiều heap?

Một session chứa:

```text
HttpSession
  └─ userProfile
      ├─ customer object
      ├─ List<Order> (2.000 phần tử)
      ├─ Map<ProductId, ProductDetail>
      └─ byte[] attachment (8 MiB)
```

có thể chiếm rất nhiều heap so với một session chỉ giữ user ID và vài mã SKU. Hàng nghìn session như vậy tạo **live set** lớn, GC phải quét nhiều object và có ít chỗ cho request allocation.

Tránh các patterns:

- Lưu entire search result/list theo session thay vì page/token.
- Cache ảnh/Excel/PDF theo session “để người dùng tải lại”.
- Lưu `HttpServletRequest` hoặc object gián tiếp giữ request buffers.
- Đặt state transaction/JPA EntityManager trong session.
- Lưu nhiều phiên bản DTO ở nhiều attributes mà không xóa cũ.
- Giữ references từ session đến singleton chứa cache lớn và ngược lại theo vòng đời khó kiểm soát.

Khi session hết hạn, các object chỉ thuộc session có thể trở thành unreachable. Nhưng nếu một static cache hay background task **còn giữ reference tới chúng**, GC vẫn không giải phóng được.

## 9. Tính dung lượng session theo số phiên đang hoạt động

Một mô hình dự toán sơ bộ:

```text
Session retained heap ≈
    active sessions × retained bytes/session
  + Manager/internal structures
  + serialization/replication overhead (nếu có)
```

Ví dụ **giả định** 30.000 sessions, trung bình mỗi session giữ 16 KiB dữ liệu có thể quy về session:

```text
30.000 × 16 KiB = 480.000 KiB
                 ≈ 468,75 MiB
```

Nếu mỗi session tăng lên 64 KiB, lượng dữ liệu thuộc sessions có thể lên khoảng 1,83 GiB **trước overhead**. Số đo thật có thể cao/thấp hơn vì object sharing, object headers, alignment, hash tables, retained graph và serializer buffers.

Đừng tính retained size của nhiều session bằng cách cộng toàn bộ graph trùng references một cách mù quáng: nhiều session có thể tham chiếu cùng singleton hoặc shared object. Heap profiler có thể đánh giá retained size/dominator tree chính xác hơn.

## 10. Cấu hình session timeout và giới hạn số session

Servlet descriptor có thể đặt session inactivity timeout:

```xml
<web-app xmlns="https://jakarta.ee/xml/ns/jakartaee"
         version="6.0">

    <session-config>
        <session-timeout>20</session-timeout>
    </session-config>
</web-app>
```

Ở `web.xml`, giá trị `session-timeout` tính bằng **phút**. Với API:

```java
HttpSession session = request.getSession(false);
if (session != null) {
    session.setMaxInactiveInterval(20 * 60); // giây
}
```

`setMaxInactiveInterval(int)` tính bằng **giây**, không phải phút. Thời điểm session bị dọn có thể phụ thuộc cơ chế kiểm tra expiry của container; đừng giả định mọi object được thu hồi chính xác tại mili giây timeout.

Trong một số Tomcat Session Manager, có thuộc tính như `maxActiveSessions` để giới hạn số session active, cần đối chiếu implementation/version. Giới hạn số lượng chỉ là một hàng rào: **10.000 sessions × 1 MiB/session vẫn là một lượng heap rất lớn**.

## 11. Invalidate, logout và session lifecycle

Một session có thể trở nên không còn hữu ích trước inactivity timeout, ví dụ user logout hoặc thay đổi tài khoản. Khi đó:

```java
HttpSession session = request.getSession(false);
if (session != null) {
    session.invalidate();
}
```

`invalidate()` làm session không còn hợp lệ và unbind attributes theo hành vi Servlet container. Nó **không cam kết giải phóng ngay byte heap**: GC chỉ thu hồi object khi không còn reference sống khác.

Cần phân biệt:

- **Logout:** yêu cầu bảo mật, thường invalidate session và dọn các tài nguyên đăng nhập tương ứng.
- **Timeout:** session không hoạt động quá hạn, bị container loại bỏ theo policy.
- **Session ID rotation:** giảm session fixation; đổi ID không tự làm nhỏ object graph trong session.
- **Redeploy:** Context dừng và Manager/session state được xử lý theo cấu hình persistence/cluster cụ thể.
- **Cache invalidation:** không mặc định xảy ra cùng lúc với session invalidation.

Không log nguyên session ID hoặc đưa session token vào metrics tags. Một session token bị lộ có thể cho phép session hijacking, không chỉ gây vấn đề bộ nhớ.

## 12. HttpSessionListener và HttpSessionBindingListener hỗ trợ gì?

Servlet API có lifecycle hooks, ví dụ `HttpSessionListener` quan sát sessionCreated/sessionDestroyed và `HttpSessionBindingListener` quan sát object được bind/unbind vào session.

Ví dụ thống kê session lifecycle:

```java
import jakarta.servlet.annotation.WebListener;
import jakarta.servlet.http.HttpSessionEvent;
import jakarta.servlet.http.HttpSessionListener;
import java.util.concurrent.atomic.AtomicInteger;

@WebListener
public class SessionCountListener implements HttpSessionListener {
    private static final AtomicInteger ACTIVE =
        new AtomicInteger();

    @Override
    public void sessionCreated(HttpSessionEvent event) {
        ACTIVE.incrementAndGet();
    }

    @Override
    public void sessionDestroyed(HttpSessionEvent event) {
        ACTIVE.decrementAndGet();
    }

    public static int activeInThisWebapp() {
        return ACTIVE.get();
    }
}
```

Đây là **counter minh họa trong một webapp/classloader**, không phải authoritative distributed session count. Redeploy, restart, replication và listener registration có thể làm metric khác với toàn bộ cluster.

Không thực hiện cleanup nặng hoặc truy vấn mạng blocking kéo dài trong session destruction callback. Listener cũng **không được dùng làm cơ chế duy nhất bảo đảm xóa dữ liệu ở distributed stores**; cần TTL/expiry ở nơi lưu dữ liệu.

## 13. StandardManager, persistence và replication làm thay đổi chi phí bộ nhớ

Các cách quản lý session tùy Tomcat topology:

| Mô hình | Session state đặt ở đâu? | Rủi ro |
|---|---|---|
| Local in-memory Manager | Heap của webapp/container | Mất state khi node chết (trừ khi persistence hỗ trợ và được bật) |
| Session persistence khi restart | Memory khi chạy; serialization ra storage theo cấu hình | I/O, serializability và thời gian startup/stop |
| Cluster replication | Các node đồng bộ state theo cấu hình | Bản sao state, serialization, network và consistency |
| Distributed session store | Redis hoặc hệ ngoài; heap giữ local objects/buffers | Network latency, cache, TTL, external memory và availability |

Không mặc định mọi `StandardManager` triển khai/persist sessions theo cùng cách ở mọi bản Tomcat và profile runtime. Muốn biết phiên được lưu khi restart hay không, cần xem **cấu hình Manager của chính Context đó**, không suy từ việc class implements `Serializable`.

Session replication có thể làm tăng tổng memory footprint của cluster và tạo chi phí serialization khi attributes thay đổi. Nếu cần multi-node session continuity, xem xét thiết kế data state tối thiểu, sticky routing, replication strategy hoặc external session store theo SLO, bảo mật và failover requirements.

## 14. Serializable không đồng nghĩa tiết kiệm hoặc an toàn

Nếu session có thể được passivate, persist hoặc replicate, attributes thường cần tương thích serialization. Nhưng `implements Serializable` **không giảm kích thước object** và cũng không tự bảo đảm dữ liệu serialized sẽ an toàn để đọc lại.

Những rủi ro:

- Một entity graph lớn có thể serialize nhiều dữ liệu ngoài mong đợi.
- Một object chứa `Connection`, `Thread` hoặc stream thường không phù hợp serialize.
- Thay đổi class definition giữa các WAR versions có thể làm restore thất bại.
- Serialized state có thể chứa token/PII và phải bảo vệ ở nơi lưu.
- Untrusted deserialization là bề mặt bảo mật cần kiểm soát.
- Một thay đổi nhỏ trong cart có thể dẫn tới chi phí serialize/replicate đáng kể theo Manager policy.

Nên lưu **dữ liệu nhỏ, rõ schema và ổn định theo version**, như ID, enum, flags và danh sách có giới hạn. Nếu dữ liệu cần tồn tại lâu, thường nên lưu tại database/cơ chế state chuyên dụng và chỉ giữ reference tối thiểu trong session.

## 15. Cache trong WAR có vòng đời và chủ sở hữu riêng

Một cache local có thể xuất hiện dưới nhiều dạng:

- `static Map` trong một class của webapp.
- Bean singleton trong Spring Context.
- Caffeine/Guava/Cache2k/ehcache tùy project.
- Cache do ORM hoặc framework HTTP tạo.
- In-memory lookup table, decoded template, compiled regular expressions.
- Các local copy của distributed cache.

```mermaid
flowchart TB
    WEBAPP["Webapp ClassLoader / Spring Context"]
    BEAN["Singleton CacheService"]
    MAP["Cache entries"]
    KEYS["Keys"]
    VALUES["Values / DTO / byte[]"]
    WEBAPP --> BEAN --> MAP
    MAP --> KEYS
    MAP --> VALUES
```

Cache được giữ bởi bean/static field có thể sống **tới khi application context dừng**, không chỉ đến khi HTTP request kết thúc. Nếu cache không giới hạn kích thước, mỗi key mới sẽ giữ thêm object mà GC không thể thu hồi.

Cache tăng là **hành vi dự kiến** tới giới hạn cấu hình; nó chỉ thành leak nếu dữ liệu không còn hữu ích nhưng không được loại bỏ, hoặc growth vượt dự tính.

## 16. Cạm bẫy: cache unbounded bằng ConcurrentHashMap

Ví dụ tưởng đơn giản:

```java
import java.util.concurrent.ConcurrentHashMap;

public class ProductCache {
    private static final ConcurrentHashMap<String, byte[]> DATA =
        new ConcurrentHashMap<>();

    public static void put(String sku, byte[] image) {
        DATA.put(sku, image);
    }
}
```

Nếu số SKU và tổng bytes của ảnh không bị giới hạn, `DATA` có thể tăng tới OOM. Ngoài byte arrays, mỗi key String, Map entry và object metadata cũng chiếm heap.

Các rủi ro khác:

- User-controlled key chứa biến thể query/locale tùy ý tạo cache key explosion.
- Dữ liệu cache theo người dùng giữ PII lâu sau logout.
- Mỗi WAR instance có cache riêng, memory tăng theo số node.
- Không có expiry nên dữ liệu cũ tồn tại vô thời hạn.
- Mảng có thể được giữ bởi cả cache và session, khiến phân tích memory khó.

Giới hạn theo **số entry** có thể chưa đủ nếu một entry lớn gấp hàng nghìn lần entry khác. Với payload có kích thước khác nhau, **weight/bytes budget** thường quan trọng hơn entry count.

## 17. Ví dụ Caffeine: giới hạn weight và TTL

Một cache local bounded dùng Caffeine:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

public final class ProductImageCache {
    private final Cache<String, byte[]> images =
        Caffeine.newBuilder()
            .maximumWeight(64L * 1024 * 1024)
            .weigher((String key, byte[] value) -> value.length)
            .expireAfterWrite(Duration.ofMinutes(10))
            .recordStats()
            .build();

    public byte[] get(String sku) {
        return images.getIfPresent(sku);
    }

    public void put(String sku, byte[] encodedImage) {
        if (encodedImage.length <= 1024 * 1024) {
            images.put(sku, encodedImage.clone());
        }
    }

    public void clearOnShutdown() {
        images.invalidateAll();
        images.cleanUp();
    }
}
```

Đây là mẫu có cấu trúc rõ ràng; project phải có dependency Caffeine tương thích, lifecycle bean quản lý cache và chính sách quyền truy cập ảnh.

Giới hạn **64 MiB** trong ví dụ là **tổng `value.length` theo weigher**, **không phải giới hạn heap thực tế**: keys, map nodes, class objects, GC overhead và data copies không được tính. Quyết định clone trong ví dụ tránh caller tiếp tục sửa buffer đã đưa vào cache, nhưng làm tăng allocation tạm; khi `get()` trả `byte[]` cần cân nhắc immutability hoặc defensive copy theo contract của ứng dụng.

Eviction và expiry có thể được thực hiện theo cơ chế bảo trì của cache, không nhất thiết thu hồi bộ nhớ đúng tại mili giây TTL kết thúc. Đừng coi `expireAfterWrite(10m)` là bảo đảm cứng rằng mọi entry sẽ biến mất ngay ở thời điểm đó.

## 18. TTL, TTI, maximumSize và maximumWeight

| Policy | Điều kiện loại bỏ | Hợp với tình huống |
|---|---|---|
| TTL / expire-after-write | Quá thời gian kể từ lúc tạo/ghi | Dữ liệu cần refresh sau một khoảng |
| TTI / expire-after-access | Không được truy cập trong một khoảng | Dữ liệu nóng cần ở lại, dữ liệu nguội tự rời |
| Maximum size | Tổng entries vượt giới hạn | Entries có kích thước gần tương đương |
| Maximum weight | Tổng weight vượt giới hạn | Giá trị có kích thước/chi phí khác nhau |
| Explicit invalidation | Có thay đổi nghiệp vụ cần loại bản cũ | Giá, quyền truy cập, cấu hình thay đổi |
| Memory-pressure eviction | Thư viện tự giảm cache khi áp lực tài nguyên | Chỉ dùng nếu thư viện và monitoring hỗ trợ |

**TTL không thay thế maximum size/weight.** Trong 10 phút TTL, ứng dụng có thể nhận hàng triệu keys khác nhau và OOM trước khi những entries đầu tiên hết hạn.

**Maximum size không thay thế TTL.** Một cache bounded vẫn có thể giữ dữ liệu cũ nhạy cảm đến khi bị eviction hoặc application stop. Nếu policy yêu cầu xóa nhanh dữ liệu đã thu hồi quyền, cần explicit invalidation hoặc thiết kế không cache dữ liệu đó.

## 19. Cache stampede và dữ liệu được load nhiều lần

Khi nhiều request cùng cần một key chưa có trong cache, chúng có thể đồng loạt gọi database hoặc dịch vụ phụ thuộc để nạp cùng dữ liệu. Đây là **cache stampede**.

```mermaid
flowchart LR
    R1["Request A"]
    R2["Request B"]
    R3["Request C"]
    CACHE["Cache miss: SKU-42"]
    SINGLE["Single-flight load / coalescing"]
    DB["Database / downstream"]
    R1 --> CACHE
    R2 --> CACHE
    R3 --> CACHE
    CACHE --> SINGLE --> DB
```

Phòng ngừa:

1. Dùng atomic cache loading API khi phù hợp để gom các load cùng key.
2. Giới hạn số concurrent loads tới downstream.
3. Thêm TTL jitter để không có hàng nghìn keys hết hạn cùng lúc.
4. Cân nhắc stale-while-revalidate cho dữ liệu được phép cũ.
5. Đặt timeout và error caching hợp lý, không giữ exception/negative result mãi.
6. Không tạo unbounded queue các tác vụ refresh.
7. Theo dõi cache hit/miss/eviction và load failure/time.

Cache không được thiết kế đúng có thể đồng thời **ăn heap** và làm dependency quá tải. Một cache tốt phải giảm tải đáng kể mà không đưa thêm điểm nghẽn mới.

## 20. Redis/distributed cache không tự giải quyết mọi bài toán bộ nhớ

Chuyển session/cache sang Redis hoặc hệ thống bên ngoài có thể giảm phần state giữ trong heap của Tomcat, nhưng chuyển vấn đề sang một nơi khác:

| Câu hỏi | Hệ quả cần cân nhắc |
|---|---|
| Redis memory có giới hạn và eviction policy gì? | Vẫn có thể OOM/evict dữ liệu quan trọng |
| Serialization format ra sao? | CPU, allocation buffers và tương thích phiên bản |
| Network timeout hoặc Redis down? | Request chậm, session/cache miss hoặc failover |
| TTL của session/cache có đồng bộ nghiệp vụ? | State hết hạn quá sớm/quá muộn |
| Có local near-cache không? | Heap Tomcat vẫn có bản sao |
| Ai có quyền đọc dữ liệu? | PII/token, encryption và ACL |
| Consistency khi nhiều node cập nhật? | Stale writes, conflict, invalidation |

Nếu đưa cả object graph 5 MiB vào Redis rồi deserialize ở mỗi request, Tomcat vẫn có peak heap allocation lớn và thêm latency. Cần tối ưu **kích thước state**, không chỉ đổi vị trí lưu.

## 21. Upload: ba giai đoạn dễ tạo peak memory

Một request `multipart/form-data` thường trải qua:

1. **Nhận dữ liệu qua Connector/proxy:** socket, TLS, I/O buffers; reverse proxy có thể buffering body riêng.
2. **Parse multipart:** container/framework tạo metadata cho parts; dữ liệu file có thể được đệm trong heap hoặc ghi file tạm tùy threshold.
3. **Code ứng dụng xử lý Part:** đọc stream, kiểm tra, copy, scan, chuyển sang storage dài hạn và dọn tài nguyên.

```mermaid
flowchart LR
    CLIENT["Upload client"]
    EDGE["Proxy body buffers/temp"]
    CONNECTOR["Tomcat Connector"]
    PARSER["Multipart parser"]
    MEMORY["In-memory part buffers"]
    TEMP["Temporary disk/tmpfs"]
    APP["Servlet processing"]
    QUARANTINE["Quarantine/object storage"]
    CLIENT --> EDGE --> CONNECTOR --> PARSER
    PARSER --> MEMORY
    PARSER --> TEMP
    PARSER --> APP --> QUARANTINE
```

Một file upload trên disk thường vẫn tạo object nhỏ trong heap; nhưng đọc lại toàn bộ file bằng `readAllBytes()` hoặc `MultipartFile.getBytes()` có thể tạo **mảng lớn thứ hai**. Nếu giữ mảng đó trong session/cache, lượng heap có thể không giảm sau request.

## 22. @MultipartConfig: giới hạn file, request và threshold

Servlet API cung cấp `@MultipartConfig` cho một Servlet có xử lý multipart:

```java
import jakarta.servlet.annotation.MultipartConfig;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;

@WebServlet("/upload")
@MultipartConfig(
    location = "/srv/orders/upload-staging",
    fileSizeThreshold = 0,
    maxFileSize = 20L * 1024 * 1024,
    maxRequestSize = 25L * 1024 * 1024
)
public class UploadServlet extends HttpServlet {
    // doPost sẽ đọc Part và chuyển nội dung sang quarantine.
}
```

Ý nghĩa:

| Thuộc tính | Ý nghĩa và lưu ý |
|---|---|
| `location` | Đường dẫn container dùng để lưu multipart content tạm theo implementation |
| `fileSizeThreshold` | Ngưỡng bytes mà content được ghi ra disk thay vì giữ trong memory; 0 thường buộc dùng disk cho file content |
| `maxFileSize` | Giới hạn bytes của **một file/part** theo semantics của Servlet multipart implementation |
| `maxRequestSize` | Giới hạn bytes của **toàn multipart request** |

**Không thể kết luận `fileSizeThreshold=0` làm bộ nhớ upload bằng 0.** Parser, request/part metadata, network/TLS buffers và code ứng dụng vẫn cấp phát memory.

Các giới hạn cần được cấu hình và kiểm thử theo bản Tomcat thực tế. Một request chứa rất nhiều parts nhỏ còn có thể gây áp lực metadata/CPU, vì vậy phải kiểm tra thêm giới hạn số part/parameter hỗ trợ của Tomcat và reverse proxy.

## 23. Code upload: stream file vào vùng quarantine, không giữ byte[]

Ví dụ Servlet minh họa tránh `readAllBytes()`. Thư mục `/srv/orders/quarantine` phải được vận hành viên tạo trước, chỉ cho service account quyền cần thiết, **không phục vụ trực tiếp qua webroot**:

```java
import jakarta.servlet.ServletException;
import jakarta.servlet.annotation.MultipartConfig;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import jakarta.servlet.http.Part;
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;

@WebServlet("/upload")
@MultipartConfig(
    location = "/srv/orders/upload-staging",
    fileSizeThreshold = 0,
    maxFileSize = 20L * 1024 * 1024,
    maxRequestSize = 25L * 1024 * 1024
)
public class UploadServlet extends HttpServlet {
    private static final Path QUARANTINE =
        Path.of("/srv/orders/quarantine");

    @Override
    protected void doPost(HttpServletRequest req,
                          HttpServletResponse res)
            throws ServletException, IOException {

        if (!req.isUserInRole("uploader")) {
            res.sendError(403);
            return;
        }

        Part part = req.getPart("file");
        if (part == null || part.getSize() == 0) {
            res.sendError(400, "File is required");
            return;
        }

        Path staged = Files.createTempFile(
            QUARANTINE, "incoming-", ".bin");
        boolean saved = false;

        try {
            try (InputStream in = part.getInputStream()) {
                Files.copy(in, staged,
                    StandardCopyOption.REPLACE_EXISTING);
            }

            // Content chưa được public/execute;
            // pipeline scan và metadata phải do hệ thống khác quản lý.
            saved = true;
            res.setStatus(HttpServletResponse.SC_CREATED);
        } finally {
            if (!saved) {
                Files.deleteIfExists(staged);
            }
            try {
                part.delete();
            } catch (IOException cleanupError) {
                getServletContext().log(
                    "Multipart cleanup failed", cleanupError);
            }
        }
    }
}
```

**Mẫu này chỉ để học kỹ thuật giới hạn memory, không phải upload service hoàn chỉnh.** Production cần authz theo tenant, chống CSRF nếu dùng cookie, malware scan, content/type validation, metadata, quota, audit, cleanup orphan files và workflow chuyển/quản lý tệp. Nếu chỉ lưu quarantine mà không có worker/TTL cleanup, disk vẫn sẽ tăng vô hạn.

Code không dùng tên file do client cung cấp làm đường dẫn; `Part.getSubmittedFileName()` là dữ liệu không đáng tin, có thể gây path traversal hoặc file overwrite nếu dùng trực tiếp.

## 24. getPart/getParts có thể parse trước khi code bắt đầu đọc stream

Một lưu ý quan trọng với Servlet multipart API: khi gọi `request.getPart()` hoặc `getParts()`, container có thể phải **parse multipart request và tạo các parts trước khi trả control** cho ứng dụng.

Do đó:

- Code dùng `part.getInputStream()` không đảm bảo upstream chưa buffer dữ liệu.
- `fileSizeThreshold` quyết định đường đi của một phần content theo implementation.
- Proxy có thể đã ghi request body vào disk **trước khi Tomcat nhìn thấy request**.
- Có thể xuất hiện peak tmp storage tại proxy và Tomcat cùng lúc.
- Bất kể app có đọc file hay không, việc parse có thể đã tiêu thụ tài nguyên đáng kể.
- Multipart request vượt giới hạn có thể bị từ chối trước khi method `doPost()` xử lý bình thường.

Cần kiểm thử tổng pipeline dưới tải: browser → reverse proxy → Connector → multipart parser → Servlet → object storage. Một unit test chỉ gọi method và truyền mock `Part` không thể tái hiện memory/disk footprint của parser.

## 25. Lỗi thường gặp: đọc upload vào byte[] rồi giữ trong session

Ví dụ **không nên dùng**:

```java
Part upload = request.getPart("file");

byte[] wholeFile = upload.getInputStream().readAllBytes();

request.getSession(true).setAttribute("avatar", wholeFile);
```

Giả sử một ảnh/video 8 MiB, 10.000 phiên người dùng đã upload và vẫn giữ mảng trong session:

```text
10.000 × 8 MiB = 80.000 MiB ≈ 78,125 GiB
```

Con số giả định cho thấy không thể scale theo kiểu này, chưa kể object/session overhead hoặc replication. Nếu code còn chuyển Base64, tạo String, JSON buffer hoặc nhiều bản copy để gửi xuống client, **peak allocations** có thể lớn hơn kích thước file nhiều lần.

Hướng tốt hơn:

- Upload file vào quarantine/object storage có giới hạn.
- Scan/validate rồi chuyển sang storage được phê duyệt.
- Lưu **file ID/metadata nhỏ** vào database/session nếu cần.
- Phục vụ file bằng cơ chế download/stream có kiểm soát.
- Xóa file tạm và có job cleanup orphaned uploads.
- Không lưu binary payload vào session hoặc cache nếu không có memory budget rõ.

## 26. Base64 và các phép copy làm tăng peak heap

Một file 12 MiB được chuyển thành Base64 sẽ lớn hơn bản gốc khoảng **4/3 về số ký tự/bytes mã hóa** (chưa tính padding, String encoding và bản sao khác). Một luồng xử lý không tối ưu có thể đồng thời giữ:

```text
byte[] source upload           12 MiB
byte[] encoded Base64          16 MiB (xấp xỉ)
String/JSON serialization       thêm memory tùy implementation
HTTP response buffer            thêm memory
Multipart parser temp/buffers    thêm memory/disk
```

Không dùng công thức trên để khẳng định Java String luôn chiếm 2 bytes/ký tự: cách lưu String phụ thuộc phiên bản JDK và nội dung; đây chỉ là cảnh báo **có thể tồn tại nhiều bản copy đồng thời**.

Với file lớn, ưu tiên streaming và tránh nhét binary vào JSON/Base64 khi không bắt buộc. Nếu phải Base64, dùng stream encoder có giới hạn và đo peak memory trên bản JDK/framework thực tế.

## 27. Temp files, tmpfs, disk quota và cleanup

Tomcat/multipart parser và ứng dụng có thể viết dữ liệu tạm vào các vị trí khác nhau:

- `java.io.tmpdir` hoặc thư mục tạm do container/framework cấu hình.
- `@MultipartConfig.location`.
- `CATALINA_BASE/temp` hoặc working directory tùy thực thi.
- Volume riêng của Pod/container.
- Quarantine hoặc object-store staging area do ứng dụng quản lý.

Một file tạm 500 MiB không thuộc heap, nhưng nếu thư mục lưu là **tmpfs**, nó tiêu thụ memory-backed storage và có thể góp vào cgroup memory pressure. Nếu nằm trên persistent/ephemeral disk, rủi ro là **đầy disk/inode** và khả năng node bị evict.

Các chính sách cần có:

1. Giới hạn kích thước mỗi file và toàn request.
2. Giới hạn số upload đồng thời để tránh tích lũy đột biến.
3. Chọn directory không public, có ACL/owner và quota riêng.
4. Cleanup trên success, failure, client disconnect và orphan timeout.
5. Phân biệt file tạm của container với file copy do ứng dụng tự tạo.
6. Thu gom metrics temp space, inode và số file đang chờ.
7. Kiểm tra quy tắc xóa của framework cụ thể, không giả định restart luôn dọn sạch.
8. Với volume chia sẻ, bảo đảm tên file duy nhất và không overwrite file người khác.

`Part.delete()` có thể yêu cầu xóa vùng lưu tạm của part; không thay thế cleanup của **file ứng dụng tự copy**. Cần quản lý cả hai vòng đời.

## 28. Servlet multipart limits không giống Connector và proxy limits

Có nhiều giới hạn khác nhau:

| Vị trí | Loại giới hạn | Không nên nhầm |
|---|---|---|
| Reverse proxy/ingress | Tổng request body, buffering, upload timeout | Không thay thế Servlet multipart parser limits |
| Tomcat Connector | `maxPostSize`, `maxSwallowSize`, parameter/count limits tùy bản | `maxPostSize` không phải hard cap mọi loại request body |
| Servlet multipart | `maxFileSize`, `maxRequestSize`, `fileSizeThreshold` | Không tự bảo vệ temp volume khỏi nhiều upload đồng thời |
| Ứng dụng | Tenant/user quota, MIME/content validation, file count | Không thay thế socket/body parsing protection |
| Filesystem/container | Disk bytes, inode, ephemeral-storage, tmpfs/memory limit | Không thay thế HTTP status và abuse handling |

Một kịch bản an toàn cần cấu hình giới hạn **phối hợp**, test ở mỗi hop và quyết định trạng thái lỗi thích hợp, ví dụ `413 Content Too Large` cho body quá lớn khi proxy/container hỗ trợ. Không mở `maxRequestSize=-1` rồi kỳ vọng reverse proxy bảo vệ mọi đường truy cập backend: có thể có route bypass/traffic nội bộ khác.

Trong một số Tomcat version, số parts/parameters có giới hạn riêng, tên thuộc tính khác nhau; phải kiểm tra tài liệu của Connector/parser phiên bản mục tiêu.

## 29. Slow upload và peak concurrency

Giả sử cho phép 100 upload đồng thời, mỗi file 8 MiB. Nếu code đọc toàn bộ vào một `byte[]`, phần content in-memory đã có thể lên:

```text
100 × 8 MiB = 800 MiB
```

Chưa tính session/cache/JVM, metadata, temporary copies và direct/native buffers. Nếu Servlet nhận upload từ client chậm, kết nối có thể giữ mở lâu hơn, tăng số request in-flight, temp files và memory cho state.

Phòng vệ:

- Upload limit theo user/tenant/API key.
- Giới hạn concurrency và queue, không chỉ giới hạn file size.
- Request/body receive timeout phù hợp tại proxy và Connector.
- Không chạy virus scan hoặc ảnh/video transcoding nặng ngay trên Tomcat request thread nếu không có bounded executor.
- Dùng cơ chế direct-to-object-storage upload có signed short-lived URL khi kiến trúc/bảo mật phù hợp; backend chỉ giữ metadata và xác minh kết quả.
- Với file lớn, dùng chunked/resumable upload protocol có idempotency và cleanup chặt chẽ.
- Giữ reverse proxy và Tomcat temp directories dưới quota riêng.

Một signed upload URL cần scopes, expiry, giới hạn object name/size, integrity checks và xác minh quyền; không được coi mọi file tải trực tiếp vào bucket là an toàn để public.

## 30. ThreadLocal, background tasks và references giữ upload lâu

Ngay cả khi session/cache đã có eviction, object vẫn có thể bị giữ bởi:

```text
Request thread (tái sử dụng trong pool)
  └─ ThreadLocal value
       └─ UploadContext
            └─ byte[] / Part / HttpServletRequest
```

Nếu `ThreadLocal.remove()` không chạy trong `finally`, worker threads sống lâu của Tomcat có thể giữ object thuộc request cũ. Điều này gây memory retention và có thể giữ **Webapp ClassLoader** sau redeploy.

Ví dụ:

```java
private static final ThreadLocal<String> REQUEST_ID =
    new ThreadLocal<>();

public void executeWithRequestId(
        String requestId, Runnable task) {

    REQUEST_ID.set(requestId);
    try {
        task.run();
    } finally {
        REQUEST_ID.remove();
    }
}
```

Không lưu `HttpServletRequest`, `HttpSession`, `Part` hoặc mảng upload lớn vào ThreadLocal nếu không có cơ chế chặt chẽ. Với Servlet async/reactive code, ThreadLocal cũng không tự propagation đúng qua callback/thread mới.

Background job queue cũng có thể giữ request state qua `Runnable` closure. Chỉ truyền **ID và dữ liệu nhỏ cần thiết** vào task, có bounded queue và lifecycle cleanup.

## 31. Webapp classloader leak sau redeploy

Tomcat cấp Webapp ClassLoader riêng cho mỗi WAR/Context. Khi redeploy, classloader cũ chỉ có thể được GC thu hồi nếu không còn reference sống từ bên ngoài giữ class hoặc object của WAR cũ.

```mermaid
flowchart TD
    COMMON["Common/container-level service"]
    THREAD["Long-lived thread / ThreadLocal"]
    LISTENER["Old listener or cache bean"]
    LOADER["Old Webapp ClassLoader"]
    OBJECTS["Old session/cache/upload objects"]
    COMMON --> THREAD --> LISTENER --> LOADER --> OBJECTS
```

Nguồn giữ tham chiếu thường gặp:

- Executor/timer thread do WAR tạo nhưng không `shutdown()`.
- ThreadLocal value trên worker thread của container.
- JDBC driver registration và connection pool do WAR sở hữu không được dọn.
- Cache loader/listener/scheduler còn chạy sau Context stop.
- Static collection trong classloader chia sẻ giữ object của WAR.
- MBeans/listeners đã đăng ký global nhưng chưa deregister.
- WebSocket sessions, callbacks hoặc upload tasks chưa kết thúc.

Dấu hiệu là mỗi lần redeploy Metaspace/class count và retained heap tăng, dù session count của WAR mới không tăng tương ứng. Cần so sánh classloader generations bằng heap dump/JFR và shutdown hooks theo framework. Không dựa hoàn toàn vào Tomcat leak warnings để kết luận mọi leak đã được xử lý.

## 32. Direct ByteBuffer, Connector I/O và bộ nhớ ngoài heap

Tomcat NIO Connector, HTTP/TLS và một số thư viện I/O có thể dùng vùng nhớ không nằm trực tiếp trong Java heap, ví dụ **direct byte buffers** và native allocations.

Để phân biệt:

- `ByteBuffer.allocate(...)` dùng heap buffer.
- `ByteBuffer.allocateDirect(...)` yêu cầu direct/native memory cho nội dung buffer.
- TLS/native libraries và thread stacks có thể tiêu thụ memory ngoài heap.
- `-XX:MaxDirectMemorySize` liên quan giới hạn direct-buffer allocation của JVM theo semantics phiên bản, **không giới hạn mọi native allocation**.
- BufferPoolMXBean có thể cung cấp số direct buffers và memory used/capacity; không đồng nhất với toàn bộ RSS.
- JVM heap dump **không thể mô tả đầy đủ** native allocations và filesystem tmpfs.

Vì vậy nếu heap sau GC ổn định nhưng process/container memory vẫn tăng, cần điều tra direct buffers, threads, Metaspace, native libraries và tmpfs thay vì chỉ tìm Java `byte[]` trong heap dump.

## 33. Heap used, heap committed, RSS và container memory limit

Một tình huống vận hành:

```text
Container memory limit:   2 GiB
JVM -Xmx:                 1.4 GiB
Heap used after GC:       0.9 GiB
Process RSS:              1.7 GiB
tmpfs files / page cache: thay đổi theo topology
```

Các số chỉ minh họa. Process RSS bao gồm nhiều vùng resident pages của tiến trình và không phải tổng cộng của tất cả filesystem cache. Nếu một Pod có memory-backed volume, usage của volume có thể được tính trong memory cgroup theo platform, dù không phải JVM heap.

Không dùng công thức `container limit = Xmx`. Phải dự phòng cho:

- Metaspace, Code Cache và JIT.
- Thread stacks và số threads/executors.
- Direct/off-heap buffers, JNI/TLS/native libraries.
- GC bookkeeping, JVM runtime allocations.
- tmpfs volumes và những thành phần cùng cgroup.
- Burst do upload/serialization/JSON/base64.
- Sidecar containers nếu share giới hạn ở cấp Pod theo topology.

Khi container bị **OOMKilled**, JVM có thể không kịp ghi `java.lang.OutOfMemoryError` hoặc heap dump; kernel/container runtime đã chấm dứt process từ bên ngoài JVM. Cần kiểm tra Pod/OS events, cgroup metrics và restart reason.

## 34. Sizing thực tế: cộng các ngân sách khác nhau

Giả sử một Tomcat instance có những vùng memory cần dự toán:

| Thành phần | Ước lượng minh họa |
|---|---:|
| Sessions: 20.000 × 12 KiB retained | khoảng 234 MiB |
| Cache weight/data + overhead | khoảng 180 MiB |
| Request/JSON/temporary allocations | 150–300 MiB trong workload test |
| Framework/classes/khác trong heap | 200–350 MiB |
| Metaspace/direct/threads/native | cần đo riêng |
| tmpfs uploads | có thể biến động mạnh, đo ngoài heap |

Đây là **capacity worksheet**, không phải phép cộng chính xác: retained graphs có thể chia sẻ objects, allocations có thể ngắn hạn, cache weight không phản ánh toàn bộ heap và off-heap không nằm trong `-Xmx`.

Quy trình sizing nên:

1. Đo live heap sau GC ở tải ổn định.
2. Tăng session cardinality và cache key cardinality trong staging.
3. Tạo upload concurrency theo workload thực tế.
4. Đo peak heap, GC pause, RSS, tmpfs, disk, FD và HTTP p95.
5. Đặt memory headroom đủ cho burst, deploy/redeploy và sự cố downstream.
6. Giới hạn sessions/cache/uploads theo **budgets có thể kiểm chứng**.
7. Cấu hình `-Xmx` và container limit theo đo lường và chính sách restart/availability.
8. Load test lại sau khi nâng JDK, Tomcat, logging, cache library hoặc multipart config.

Không dùng một tỷ lệ Xmx/container cố định cho mọi hệ thống nếu không biết phần native và tmpfs thực tế.

## 35. Metrics nên theo dõi để phát hiện giữ bộ nhớ

| Nguồn | Metric cần quan sát | Hành vi đáng chú ý |
|---|---|---|
| JVM | Heap used/max, after-GC occupancy, GC pause | Live set tăng đều, pause dài |
| JVM non-heap | Metaspace used, class count | Tăng sau nhiều lần redeploy |
| OS/container | RSS, working set, memory limit, OOM events | Memory cgroup sát limit dù heap còn dư |
| Tomcat Session Manager | Active sessions, creations, expirations, rejected sessions nếu có | Session count cao hoặc không giảm |
| Cache library | Estimated size, weighted size, hit/miss, evictions, load duration | Keys không giới hạn, eviction không diễn ra |
| Upload application | In-flight uploads, bytes, temp files, rejects, cleanup errors | Peak uploads hoặc orphan files tăng |
| Temp filesystem | Bytes/inodes và quota | Disk/tmpfs gần hết |
| Direct buffers/threads | BufferPoolMXBean, thread count, NMT | RSS tăng không tương ứng heap |
| HTTP | Requests/s, p95/p99, 4xx/5xx, upload duration | Tải/burst trùng thời điểm memory spike |

Tên metric không được bảo đảm giống nhau giữa Tomcat, Micrometer, Prometheus và framework. Một số cần instrumentation bổ sung hoặc JMX MBeans; không mặc định Tomcat export sẵn toàn bộ cache/upload metrics.

**Không dùng session ID, file name, user ID hoặc request ID làm Prometheus tags**: cardinality có thể tăng không kiểm soát và còn lộ dữ liệu nhạy cảm.

## 36. Dấu hiệu phân biệt leak thật và cache/session tăng hợp lệ

| Quan sát | Khả năng | Cách xác minh |
|---|---|---|
| Heap sau GC tăng cùng active sessions | Session state lớn hoặc session growth | Đo retained bytes/session, attrs, expiry |
| Heap sau GC tăng cùng cache entries | Cache growth hoặc capacity chưa ổn định | Cache size/weight/eviction metrics |
| Heap tăng nhanh rồi giảm sau GC | Allocation burst bình thường | GC log/JFR allocation profiling |
| Heap không giảm dù sessions expire | Reference còn sống từ cache/thread/static | Heap dump dominator/paths to GC roots |
| Metaspace tăng qua nhiều redeploy | Webapp ClassLoader leak | Classloader generations, threads, MBeans |
| RSS tăng trong khi heap ổn định | Native/direct/thread/tmpfs pressure | NMT, buffer pools, cgroup metrics |
| Disk/tmpfs tăng khi upload | Temp files chưa dọn hoặc peak concurrency | File inventory, quota, cleanup |
| OOM xuất hiện lúc upload file lớn | `readAllBytes()`/Base64/serializer copies | Allocation profiling, code path |
| GC pause tăng và throughput giảm | Live set lớn, allocation pressure hoặc GC config | GC telemetry, heap after-GC, CPU |
| Chỉ một node tăng memory | Cache/session stickiness, leak hoặc version drift | So sánh node config, traffic, deployment |

Không nên kết luận “memory leak” chỉ từ việc heap usage tăng giữa hai lần GC. Java có thể mở rộng committed heap và giữ lại để tái sử dụng, trong khi live set sau GC vẫn ổn định.

## 37. Công cụ chẩn đoán: jcmd, JFR, heap dump và NMT

Các công cụ Java có thể giúp thu thập bằng chứng trên staging hoặc production theo quy trình được phê duyệt.

Lệnh quan sát JVM bằng JDK tools (ví dụ, PID là tiến trình Tomcat):

```bash
jcmd <PID> VM.version
jcmd <PID> GC.heap_info
jcmd <PID> Thread.print
```

Có thể xem histogram:

```bash
jcmd <PID> GC.class_histogram
```

Một số thao tác histogram có thể tạo pause, tăng overhead hoặc yêu cầu quyền attach; tùy JDK/flags, có biến thể khác nhau. **Không thực thi hàng loạt lên production JVM đang bị áp lực** mà chưa đánh giá tác động.

JFR cho phép ghi sự kiện allocation, GC, thread và những hoạt động JVM khác theo profile:

```bash
jcmd <PID> JFR.start name=memory-check settings=profile duration=2m
jcmd <PID> JFR.dump name=memory-check filename=/srv/diagnostics/tomcat.jfr
```

Lệnh mẫu giả định `/srv/diagnostics` writable và JFR hoạt động trên JDK đang chạy. Việc kích hoạt JFR có overhead, cấu hình capture phải phù hợp phiên bản và độ nhạy dữ liệu.

Heap dump:

```bash
jcmd <PID> GC.heap_dump /srv/diagnostics/tomcat-heap.hprof
```

**Heap dump có thể lớn, gây pause/đầy disk và chứa passwords, tokens, session data, PII.** Chỉ thu thập khi có phê duyệt, quota và quy trình bảo mật; không upload heap dump lên nơi chia sẻ công khai.

Native Memory Tracking (NMT) cần được bật khi JVM khởi động theo cấu hình hỗ trợ, ví dụ `-XX:NativeMemoryTracking=summary`:

```bash
jcmd <PID> VM.native_memory summary
```

NMT chỉ cho biết những nhóm native memory mà JVM theo dõi; không bao quát mọi native allocation của thư viện bên thứ ba hoặc tmpfs. Khi JVM chưa bật NMT từ startup, không thể giả định lệnh summary sẽ cung cấp dữ liệu cần thiết.

## 38. Phân tích heap dump: tìm retained graph thay vì chỉ đếm bytes

Với heap dump và công cụ phân tích như Eclipse Memory Analyzer (MAT), quy trình:

1. Xác định loại object tăng: `byte[]`, `HashMap$Node`, `ArrayList`, session objects, cache entries.
2. Xem **dominator tree** và retained sizes.
3. Tìm **path to GC roots** cho những object lớn.
4. Kiểm tra root là Session Manager, cache singleton, static Map, ThreadLocal, executor queue hay classloader cũ.
5. So sánh heap dumps tại những thời điểm/tải tương đương nếu có.
6. Đối chiếu object count với session/cache/upload metrics.
7. Xác định object phải biến mất sau timeout/logout/eviction/redeploy nhưng vẫn còn reference ở đâu.
8. Sửa đúng owner/lifecycle, rồi chạy lại test để xác minh live set giảm.

Ví dụ một `byte[]` 30 MiB có thể là file được upload đang xử lý hợp lệ. Chỉ gọi là leak nếu nó sống **sau khi công việc kết thúc** và không còn lý do giữ nó. Ngược lại, hàng triệu object nhỏ từ session attributes cũng có thể gây áp lực heap đáng kể dù không có một “big object” nổi bật.

## 39. Runbook sự cố: heap cao hoặc OOMKilled

Khi Tomcat gặp cảnh báo memory:

1. **Đánh giá tác động:** latency, 5xx, restart, OOM, cgroup memory và disk/tmpfs.
2. **Phân loại nguồn:** heap GC, native/RSS, Metaspace, temp disk hay upload tmpfs.
3. **Đối chiếu workload:** active sessions, cache entries, upload in-flight, RPS, deploy gần đây.
4. **Kiểm tra tài nguyên còn lại:** heap headroom, disk, inode, FD, database pool, thread count.
5. **Giảm tác động có kiểm soát:** chặn upload lớn, giới hạn concurrency, tắt feature không thiết yếu hoặc rollback bản phát hành nghi vấn.
6. **Không xóa dữ liệu phiên/upload tùy tiện:** có thể mất giao dịch hoặc dữ liệu người dùng.
7. **Thu thập bằng chứng an toàn:** metrics, logs, GC telemetry, JFR; heap dump nếu được phép và còn dung lượng.
8. **Kiểm tra reference owners:** session Manager, cache, classloader, static map, ThreadLocal, executors.
9. **Sửa lifecycle:** invalidate session hết hiệu lực, bounded cache, stream upload, cleanup temp và shutdown resources.
10. **Triển khai canary/rolling:** quan sát heap after-GC, RSS, temp usage và OOM/restart rate.
11. **Xác minh hồi phục:** memory ổn định khi cùng tải, cache eviction hoạt động, upload temp giảm sau requests.
12. **Postmortem:** bổ sung capacity budgets, alerts, regression tests và quy trình giữ bằng chứng.

Một thay đổi `-Xmx` lớn hơn có thể tạm giảm OOM heap, nhưng cũng có thể **vượt memory limit của container** nếu không tăng headroom cho native/tmpfs. Không xem restart mỗi vài giờ là giải pháp chính thức cho leak.

## 40. Thực hành A: đo ảnh hưởng của Session

**Mục tiêu:** chứng minh số session và kích thước attributes có ảnh hưởng đến live heap.

1. Chuẩn bị Tomcat staging và một Servlet tạo session có dữ liệu **nhỏ, bounded**.
2. Tạo một số session test với clients riêng biệt, ghi lại active sessions.
3. Thêm một attribute giới hạn kích thước (ví dụ mảng 4 KiB) **chỉ trong môi trường thử nghiệm**.
4. So sánh heap after-GC và session count trước/sau.
5. Gọi logout/invalidate cho các sessions hoặc đợi timeout theo cấu hình.
6. Quan sát sau khi GC chạy tự nhiên và session manager cleanup; không mặc định memory giảm tức thì.
7. Thêm static cache tham chiếu thử nghiệm để quan sát objects còn sống sau invalidate, rồi cleanup.
8. Kiểm tra Webapp ClassLoader khi redeploy một vài lần trên staging.
9. Lưu số đo và giải thích chênh lệch do GC, object graph sharing và memory committed.

Không dùng dữ liệu tài khoản thật, token hoặc PII trong heap test.

## 41. Thực hành B: cache bounded và cache stampede

**Mục tiêu:** chứng minh growth không giới hạn khác với eviction có kiểm soát.

1. Tạo cache unbounded nhỏ trên staging, nạp một tập keys giả và đo heap/entry count.
2. Thay bằng cache bounded theo `maximumWeight` hoặc `maximumSize`.
3. Nạp nhiều keys mới, quan sát cache weight/estimatedSize và eviction count.
4. Test nhiều request cùng truy cập một key chưa có để quan sát số lần gọi loader.
5. Sử dụng single-flight/atomic loading hoặc concurrency limit rồi đo số lần nạp lại.
6. Thử TTL ngắn; xác minh expiry qua thao tác truy cập/maintenance của cache.
7. Kiểm tra không có user ID/file name/raw URL nằm trong metric tags.
8. Dừng/redeploy ứng dụng và xác minh cache/executor được cleanup.
9. Ghi lại hit rate, load latency, maximum observed heap và các trade-off.

Không tạo unbounded Map với hàng triệu entries trên máy dùng chung; tăng tải từ từ và có giới hạn dừng.

## 42. Thực hành C: upload lớn mà không tăng heap tương ứng

**Mục tiêu:** phân biệt file tạm, heap buffer và concurrency.

1. Chuẩn bị staging với quota temp directory và quarantine volume riêng.
2. Triển khai Servlet `@MultipartConfig` có giới hạn file/request.
3. Upload file 1 MiB, 8 MiB và file vượt giới hạn; ghi HTTP status và memory.
4. Kiểm tra `getPart()` tạo temp file ở đâu, không chỉ quan sát controller code.
5. So sánh xử lý bằng streaming với một implementation test dùng `readAllBytes()` (không đưa implementation thứ hai lên production).
6. Thử 5, 20, 50 uploads đồng thời **trong quota staging**; theo dõi heap, RSS, temp bytes, FD và p95.
7. Thử client disconnect hoặc lỗi I/O giữa chừng, xác minh temp files được dọn.
8. Nếu dùng tmpfs, xem memory cgroup; nếu dùng disk, xem disk bytes/inodes.
9. Thử parser vượt `maxRequestSize` và quan sát lỗi tại đúng tầng.
10. Dùng lifecycle cleanup và orphan cleanup policy; xác nhận không còn file tạm sau test.
11. Không public file quarantine chưa scan và không dùng submitted filename làm disk path.
12. Khôi phục config và lập báo cáo peak resources theo concurrency.

Việc tải file thử nghiệm phải được phê duyệt; tránh làm đầy storage chung và tránh chạy trên production.

## 43. Troubleshooting theo triệu chứng

| Triệu chứng | Nguyên nhân thường gặp | Hướng xác minh |
|---|---|---|
| Heap used tăng cùng sessions | Session attributes lớn hoặc inactivity timeout quá dài | Session count, retained attrs |
| User logout nhưng heap không giảm | GC chưa chạy hoặc object còn trong cache/static/thread | Paths to GC roots |
| Heap tăng liên tục sau mỗi redeploy | Webapp ClassLoader/leak từ threads/listeners/driver | Classloaders, Metaspace, JFR/dump |
| GC pause tăng, HTTP p99 cao | Live set/allocations lớn, heap sizing hoặc GC pressure | GC telemetry, heap after-GC |
| RSS tăng nhưng heap ổn định | Direct buffers, threads, native libs, tmpfs | BufferPoolMXBean, NMT, cgroup metrics |
| Pod OOMKilled, không có Java OOME | Cgroup limit bị vượt, kernel kill JVM | Pod events, RSS/tmpfs, limit |
| Upload nhỏ OK, file lớn OOME | `readAllBytes()`, Base64 hoặc nhiều copies | Allocation profiling, servlet code |
| Upload trả 413 | Proxy/Servlet multipart limits chặn request | Xem tầng trả lỗi và cấu hình |
| Upload chậm làm nghẽn Tomcat | Too many in-flight requests, parser/disk/scan | Concurrency, proxy, thread dump |
| Temp directory đầy | Multipart files orphan, quota thiếu | Disk/inode, cleanup logs |
| Cấu hình threshold=0 nhưng heap vẫn tăng | Metadata/buffers/ứng dụng copy payload | Heap allocations, code path |
| Cache memory không giảm sau TTL | Eviction maintenance chưa chạy hoặc reference khác giữ value | Cache stats, heap roots |
| Cache hit rate thấp, DB overload | Cache stampede, key design sai, TTL đồng loạt | Load count, misses, DB RPS |
| Memory tăng theo tenants | Cache/session keys không giới hạn cardinality | Per-tenant budgets/quota |
| Redis đã dùng nhưng Tomcat vẫn OOM | Local cache/serialization buffer/near-cache | Heap dump, buffers, Redis client |
| Dọn file nhưng disk không giảm | File descriptor còn mở hoặc filesystem snapshot | File handles, storage quota |
| Không thấy Tomcat session metrics | Manager/MBean/binder chưa bật hoặc khác phiên bản | JMX/config/monitoring integration |
| Tăng Xmx rồi Pod lại OOMKilled | Thiếu headroom cho native/tmpfs | Container limit và process memory |
| Session replication làm băng thông/heap tăng | Attributes lớn, nhiều bản sao và serialization | Cluster Manager metrics, network |

Không thay đổi đồng thời session timeout, cache policy, Xmx, upload threshold và proxy limits khi chưa biết tác động. Chọn một giả thuyết có thể đo, sửa có kiểm soát và xác minh sau triển khai.

## 44. Checklist production: Session, cache và upload

- [ ] Phân biệt heap, Metaspace, direct/native, thread stacks, disk và tmpfs.
- [ ] Theo dõi heap after-GC và RSS/container memory, không chỉ heap used tức thời.
- [ ] Session attributes giữ dữ liệu nhỏ, không giữ file bytes hoặc toàn bộ entity graph.
- [ ] Route không cần session dùng `getSession(false)` để tránh tạo phiên không cần thiết.
- [ ] Session timeout và invalidate/logout được kiểm thử đúng đơn vị.
- [ ] Session Manager/replication/persistence được thiết kế theo footprint và failover.
- [ ] Không xem `Serializable` là cơ chế giảm memory hay bảo mật dữ liệu.
- [ ] Có giới hạn active sessions và chính sách chống session abuse khi phù hợp.
- [ ] Cache local bounded theo size/weight, có TTL/TTI và explicit invalidation.
- [ ] Cache memory budget tính cả keys, metadata, copies và một phần headroom.
- [ ] Không dùng raw URL, token hoặc user-controlled unbounded key vô tình làm cache phình.
- [ ] Có cache hit/miss/eviction/load-failure metrics và chống stampede.
- [ ] Biết external cache/session store vẫn có TTL, cost, network và security risks.
- [ ] Upload có giới hạn per-file, toàn request, số part và concurrency.
- [ ] Multipart temp directory/quarantine không public, có ACL/quota/retention rõ.
- [ ] Dùng streams/chunking thay `readAllBytes()` cho file lớn.
- [ ] Không lưu `Part`, `InputStream` hoặc `byte[]` upload trong session/static cache.
- [ ] Tránh Base64/JSON copies cho binary lớn khi không cần thiết.
- [ ] Có cleanup file tạm của parser và file ứng dụng tự tạo, kể cả lỗi/disconnect.
- [ ] Không dùng client filename để tạo đường dẫn storage.
- [ ] Có malware scan/content validation/tenant quota trước khi public file.
- [ ] Phân biệt reverse proxy, Connector và Servlet multipart limits.
- [ ] ThreadLocal, executor, listeners, cache và connections được dọn khi undeploy.
- [ ] Có kiểm tra classloader generations và Metaspace sau nhiều lần redeploy.
- [ ] Xmx và container limit có headroom cho native/direct/threads/tmpfs.
- [ ] Theo dõi active sessions, cache weight, upload in-flight và temp bytes/inodes.
- [ ] Heap dump/JFR có nơi lưu an toàn, quota và quy trình phê duyệt truy cập.
- [ ] Có cảnh báo OOM events, GC pause, RSS pressure, disk/tmpfs quota và cleanup failures.
- [ ] Test tải tăng dần với session count, cache cardinality và upload concurrency thực tế.
- [ ] Không mặc định tăng Xmx là cách sửa cuối cùng khi memory tăng.
- [ ] Có runbook phân loại heap/native/disk, rollback và kiểm chứng sau khi sửa.

**Session giữ trạng thái người dùng giữa nhiều request; cache giữ dữ liệu để tái sử dụng; upload giữ content và buffers trong quá trình truyền/parse/xử lý.** Cả ba có thể tiêu thụ lượng tài nguyên rất lớn nếu **số lượng × kích thước × thời gian tồn tại** không có giới hạn. Trong Tomcat production, biện pháp cốt lõi là **giữ session nhỏ, cache bounded, upload streaming với quota và cleanup, hiểu GC roots, phân biệt heap với native/tmpfs và giám sát theo workload thật**. Khi đo được đúng vùng đang giữ bộ nhớ, đội vận hành mới có thể xử lý nguyên nhân thay vì chỉ tăng `-Xmx` rồi chờ sự cố tái diễn.
