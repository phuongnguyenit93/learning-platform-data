# Write barrier, card table và remembered set của G1

## 1. Mục tiêu và phạm vi áp dụng

**G1 (Garbage-First Garbage Collector)** chia Java heap thành nhiều **region** và thường thu gom một tập các region đã chọn (*collection set*, viết tắt **CSet**) thay vì quét toàn bộ heap ở mỗi lần GC. Khi ứng dụng liên tục thay đổi tham chiếu giữa các đối tượng, G1 cần biết **những nơi ở ngoài CSet có thể đang trỏ vào CSet**. Nếu bỏ sót thông tin này, collector có thể không cập nhật được một tham chiếu tới đối tượng đã di chuyển.

Ba cấu phần của cơ chế này là:

1. **Write barrier:** công việc phụ được JVM thực hiện khi mã Java ghi một tham chiếu đối tượng; trong G1 có cơ chế **pre-write** và **post-write** phục vụ hai mục đích khác nhau.
2. **Card table:** bảng siêu dữ liệu chia heap thành những vùng nhỏ gọi là **card**, giúp đánh dấu nơi có thể đã xảy ra thay đổi tham chiếu.
3. **Remembered set (RSet):** dữ liệu theo dõi **các vị trí bên ngoài vùng sắp thu gom** có thể trỏ vào đó, giúp G1 tìm *heap roots* mà không phải duyệt mọi đối tượng trên heap.

Bài này thuộc chương **Tối ưu barrier của G1** trong học phần `JAVA_VERSION_JAVA24`. Chúng ta dùng **JEP 475 — Late Barrier Expansion for G1**, được đưa vào **Java 24**, để hiểu cách HotSpot làm cho việc thực thi write barrier và biên dịch mã hiệu quả hơn. Mục tiêu không phải sửa cấu trúc nội bộ JVM hoặc lập trình với những API `jdk.internal.*`, mà là hiểu hành vi GC, biết quan sát đúng chỉ số và tránh các cách tối ưu lỗi thời.

### Trạng thái hiện hành

| Nội dung | Java 24 | JDK hiện đại, gồm JDK 26–27 |
| --- | --- | --- |
| G1 | GC chính thức, mặc định trong HotSpot thông dụng | Tiếp tục được hỗ trợ và sử dụng rộng rãi |
| Pre-write/SATB và post-write/card tracking | Cơ chế nền tảng của G1 | Nguyên lý vẫn có giá trị |
| JEP 475 | **Đã triển khai**: đẩy *barrier expansion* sang giai đoạn muộn của **C2 JIT** | Kiến thức về ranh giới JIT/GC vẫn còn áp dụng; không phải API preview |
| Kích thước card | **Mặc định 512 byte** trong tài liệu G1 | Tài liệu JDK 27 cũng nêu mặc định 512 byte |
| Cách tổ chức remembered set | Tài liệu Java 24 mô tả phần lớn theo từng region, với cách xử lý riêng cho young regions | Tài liệu JDK 26–27 mô tả **remembered set theo nhóm region** để giảm overhead; không đồng nhất tuyệt đối RSet với từng region |

**Quan trọng:** JEP 475 là **thay đổi triển khai nội bộ HotSpot/C2**, không phải cú pháp Java hay tính năng preview. Ứng dụng bình thường **không cần `--enable-preview`** để hưởng bản dựng JDK có cải tiến này; cũng **không có lời hứa** rằng chỉ nâng JDK sẽ làm mọi ứng dụng nhanh hơn một tỷ lệ cố định.

## 2. Tại sao G1 cần theo dõi tham chiếu giữa các region?

Ví dụ heap có ba region:

```text
                     Java heap
┌────────────────────┐ ┌────────────────────┐ ┌────────────────────┐
│ Region A (old)     │ │ Region B (young)   │ │ Region C (old)     │
│                    │ │                    │ │                    │
│  Owner ────────────┼─┼───→ Child          │ │ Other              │
│                    │ │                    │ │                    │
└────────────────────┘ └────────────────────┘ └────────────────────┘
          nằm ngoài CSet         nằm trong CSet
```

Nếu G1 quyết định evacuate **region B**:

- `Child` có thể được sao chép sang một region đích khác.
- Tham chiếu `Owner.child` ở **region A** phải được cập nhật tới địa chỉ mới.
- Việc quét **chỉ các đối tượng bên trong B** là không đủ: tham chiếu ở A nằm ngoài B.
- G1 cần biết **địa điểm trong A cần kiểm tra** để không phải duyệt toàn bộ heap.

Đó là vai trò của remembered set: chứa **những vị trí ứng viên ở ngoài CSet có thể tham chiếu vào CSet**. Trong thực tế, một entry thường chỉ định một **card chứa nhiều byte/đối tượng**, không phải luôn là địa chỉ chính xác của một field.

### 2.1. Collection set không nhất thiết bằng một region

G1 thu gom nhiều region trong một lần pause. Trong **young collection**, CSet chủ yếu chứa các young regions; trong **mixed collection**, nó còn có thể chứa old regions được chọn. Cần kết hợp thông tin remembered sets của các region được chọn để tìm các tham chiếu từ phần heap **không thuộc CSet**.

**Không đồng nhất** remembered set với "tập tất cả đối tượng còn sống". G1 còn cần các nguồn root khác như stack, static fields, JNI handles và thông tin collector. RSet tập trung vào một vấn đề cụ thể: **tham chiếu trong heap ở ngoài CSet trỏ vào CSet**.

### 2.2. Một tham chiếu được thay đổi liên tục

Trong Java:

```java
final class Node {
    Node next;
}

// Đoạn phác thảo, chưa phải chương trình độc lập.
Node owner = /* đối tượng ở một region */;
Node child = /* đối tượng ở region khác */;
owner.next = child;
```

Về mặt chương trình, câu lệnh cuối chỉ là gán một tham chiếu. Nhưng **JVM có thể cần làm thêm công việc quản lý GC** gần thời điểm ghi đó. Việc gì được thực hiện phụ thuộc collector, trạng thái heap, target region và JIT optimization. Không được suy ra rằng một lần gán Java luôn dẫn tới đúng một lần ghi card, đúng một entry RSet hoặc đúng một dòng GC log.

## 3. Write barrier: công việc phụ quanh một phép ghi tham chiếu

**Write barrier** là mã do runtime/JIT sắp xếp nhằm duy trì invariant của GC khi ứng dụng thay đổi reference. Đây **không phải** `java.util.concurrent.CyclicBarrier`, `CountDownLatch`, hay "memory barrier" theo Java Memory Model dùng để đồng bộ dữ liệu giữa thread.

G1 chủ yếu có **hai mục tiêu** đối với write barrier:

| Loại | Theo dõi cái gì? | Hỗ trợ cơ chế nào? |
| --- | --- | --- |
| **Pre-write barrier** | Tham chiếu **cũ** sắp bị ghi đè khi đồng thời marking | Duy trì **snapshot-at-the-beginning (SATB)** |
| **Post-write barrier** | Vị trí vừa ghi tham chiếu, trong các trường hợp cần tracking | **Card marking**, hàng đợi dirty cards và cập nhật remembered sets |

Về thứ tự khái niệm khi ghi `owner.next = newValue`:

```text
        oldValue = owner.next
                  │
                  ▼
           [Pre-write]       ← có thể ghi nhận oldValue cho SATB
                  │
                  ▼
           owner.next = newValue
                  │
                  ▼
           [Post-write]      ← có thể đánh dấu card chứa nơi ghi
                  │
                  ▼
            code tiếp tục
```

**Sơ đồ chỉ thể hiện semantics**, không phải lệnh assembly hay toàn bộ fast/slow path. Optimizer có thể loại bỏ barrier không cần thiết, gộp thao tác, tạo slow path riêng hoặc dùng cơ chế chuyên biệt cho arraycopy, object initialization và các trường hợp khác.

### 3.1. Vì sao không cập nhật RSet chính xác ngay trong mọi phép ghi?

Ứng dụng có thể ghi hàng triệu reference mỗi giây. Nếu mọi phép ghi đều phải cập nhật toàn bộ cấu trúc remembered set với các thao tác tốn kém, chi phí trên **mutator threads** (threads chạy code ứng dụng) sẽ tăng.

Thiết kế G1 tận dụng **card marking và cơ chế xử lý/refinement**: đường ghi nhanh ghi nhận vùng bộ nhớ có thay đổi; các bước khác có thể quét card và cập nhật thông tin cần thiết. Chi tiết phân công giữa mutator, concurrent refinement và pha GC là một **quyết định triển khai** có thể đổi giữa các JDK.

## 4. Card table: “bản đồ” những vùng heap cần kiểm tra

### 4.1. Card là gì?

Một card tương ứng với **một khoảng địa chỉ nhỏ liên tiếp trong Java heap**. Tài liệu G1 của Oracle ghi kích thước **mặc định là 512 byte mỗi card**; bản đồ card là siêu dữ liệu để runtime biết một phần heap cần xem xét.

```text
                Một đoạn của region A
┌───────────┬───────────┬───────────┬───────────┐
│ Card #100 │ Card #101 │ Card #102 │ Card #103 │
│  512 B    │  512 B    │  512 B    │  512 B    │
└───────────┴───────────┴───────────┴───────────┘
                  │
                  │ tham chiếu trong card #101 đổi
                  ▼
          card table entry #101
               [DIRTY]
```

**512 byte là mặc định**, không phải lời cam kết cho mọi cấu hình/triển khai. Card ở đây là **đơn vị địa chỉ heap**, không phải một `HeapRegion` và cũng không phải chính object. Một card có thể chứa phần của nhiều object hoặc một phần của object lớn.

### 4.2. Tại sao dirty card không đồng nghĩa một tham chiếu chéo đang tồn tại?

Card là đơn vị **xấp xỉ**. Sau khi một card bị đánh dấu thay đổi:

- Có thể chứa một hoặc nhiều field tham chiếu.
- Một field đã đổi nhiều lần trước khi card được xử lý.
- Tham chiếu vừa ghi có thể được ghi đè lại hoặc trở thành `null` trước lúc scan.
- Bên trong card có thể có tham chiếu trỏ **cùng region**, hoặc không còn tham chiếu liên quan nào.

Vì vậy, **dirty card là gợi ý cần kiểm tra**, không phải một cạnh tham chiếu chính xác. Refinement/GC phải quét thông tin liên quan và **lọc** để xây một tập ứng viên hữu ích.

> **Không hiểu nhầm:** card table không phải "bảng đếm số object sống". Nó theo dõi phần heap đã thay đổi và giúp hỗ trợ truy vết tham chiếu; độ chính xác của liveness được xác định bằng các thuật toán GC khác.

### 4.3. Card table khác remembered set

| Cấu trúc | Góc nhìn | Dữ liệu trọng tâm |
| --- | --- | --- |
| **Card table** | Theo **vị trí nguồn** trong heap | Card nào đã bị dirty/cần xem xét |
| **Dirty-card queue/refinement** | Theo **công việc xử lý** | Những card cần scan/lọc để cập nhật tracking |
| **Remembered set** | Theo **đích cần thu gom / nhóm region** | Những card **ở ngoài vùng đích** có thể chứa tham chiếu vào vùng đích |

Ví dụ: một card trong old region A chứa tham chiếu đến young region B. Card table ghi trạng thái card của **A**; remembered set phục vụ việc thu gom **B** cần ghi nhận rằng card đó ở **A** có thể là nguồn tham chiếu tới **B**.

## 5. Post-write barrier và đường đi tới remembered set

Về mặt ý tưởng, một lần ghi tham chiếu có thể đi theo chuỗi:

```text
Java reference store
        |
        v
Post-write barrier
        |
        | Nếu thuộc trường hợp cần theo dõi
        v
Ghi nhận card nguồn (dirty / queue)
        |
        v
Concurrent refinement / xử lý tại GC
        |
        v
Quét card, xác định tham chiếu chéo region
        |
        v
Cập nhật/hoàn thiện remembered-set information
        |
        v
Evacuation pause: xác định các heap roots từ ngoài CSet
        |
        v
Scan và cập nhật tham chiếu khi copy đối tượng
```

Một số phép ghi không cần làm đủ chuỗi trên:

- Ghi `null` hoặc ghi không tạo tham chiếu đáng theo dõi có thể bỏ qua đường xử lý có chi phí cao.
- Ghi tham chiếu tới đối tượng trong **cùng region** không tạo ra *cross-region edge* mới.
- Ghi vào đối tượng **mới khởi tạo**, một số trường hợp ghi vào **young region**, hay card đã được đánh dấu có thể được xử lý bằng tối ưu riêng.
- Ghi giá trị `int`, `long` vào một primitive field **không phải reference store** cần ghi nhận cross-region pointer.

**Không biến danh sách trên thành điều kiện cố định tự viết trong Java:** barrier do HotSpot quyết định và tối ưu dựa trên ngữ cảnh. Từng fast path/slow path và bộ lọc có thể thay đổi qua các JDK.

### 5.1. Tại sao cần remembered set khi evacuate?

G1 có thể copy đối tượng từ CSet sang các region khác. Các tham chiếu **bên ngoài CSet** vẫn phải trỏ đến đúng object sau khi di chuyển. Nhờ remembered sets, GC xác định các card nguồn cần quét mà không cần duyệt toàn heap.

**Một entry remembered set có thể là false positive** (card ứng viên nhưng thực tế không còn trỏ tới CSet), gây làm thêm việc; thiết kế phải tránh bỏ sót **real cross-region pointers** cần cập nhật. Đổi kích thước card hoặc chiến lược xử lý ảnh hưởng trade-off **metadata memory ↔ số card phải scan ↔ chi phí cập nhật**.

### 5.2. Đừng cố định hình ảnh “một RSet riêng cho mỗi region” trên mọi JDK

Trong nhiều tài liệu/giải thích cũ, mỗi old region được vẽ với một RSet riêng. **Tài liệu Oracle JDK 24** vẫn mô tả cách tổ chức phần lớn theo region, ngoại trừ **young regions dùng một remembered set chung**.

Tuy nhiên, **tài liệu Oracle JDK 26–27** mô tả G1 quản lý remembered sets **theo nhóm region**: một RSet có thể bao phủ nhiều region có lợi khi thu gom cùng nhau, giảm tiêu thụ siêu dữ liệu. Khi xảy ra GC, G1 hợp nhất thông tin cho collection set, loại trùng và loại ứng viên không cần thiết.

**Nguyên lý không đổi:** G1 vẫn phải xác định *các địa chỉ ngoài CSet có thể trỏ vào CSet*. Khi học và tối ưu trên JDK mới, hãy nói "**remembered sets phục vụ tập/nhóm region cần evacuate**" thay vì tuyên bố mỗi region luôn có đúng một RSet cố định.

## 6. Pre-write barrier và Snapshot-At-The-Beginning (SATB)

Post-write barrier không giải quyết được **mọi** vấn đề khi G1 đánh dấu đối tượng sống **đồng thời** với ứng dụng. Trong giai đoạn concurrent marking, ứng dụng có thể **xóa hoặc ghi đè một tham chiếu** đang tồn tại khi bắt đầu vòng marking.

Xét tình huống:

```text
Tại thời điểm bắt đầu concurrent mark:
    root ──→ A ──→ B

Ứng dụng thay đổi:
    A.next = null

Nếu chỉ đọc graph mới:
    root ──→ A       B đã không còn nối qua A
```

G1 dùng thuật toán **SATB — Snapshot-At-The-Beginning**: những đối tượng được coi là sống tại thời điểm bắt đầu marking phải được bảo toàn logic cho vòng đánh dấu đó. Vì vậy, khi có ghi đè phù hợp trong lúc marking, **pre-write barrier** có thể ghi nhận **tham chiếu cũ** (ví dụ `B`) vào buffer để GC tiếp tục xử lý.

### 6.1. Pseudocode trực giác

```text
old = A.next
if concurrent_marking_is_active && old != null:
    record_old_reference_for_SATB(old)
A.next = newValue
```

Đây chỉ là **pseudocode semantics**, không phải nội dung chính xác của generated assembly hoặc mọi điều kiện tối ưu. Trong thực tế, G1 dùng buffers và các cơ chế hỗ trợ khác; GC có thể không cần pre-barrier đối với một số thao tác đã được chứng minh an toàn.

**Lưu ý về "liveness":** SATB có thể giữ một số đối tượng đã trở thành unreachable **đến hết vòng marking hiện tại**. Điều này không phải memory leak vĩnh viễn; đối tượng có thể được thu hồi ở vòng sau. Đổi lại, SATB hỗ trợ giảm thời gian dừng khi hoàn tất marking.

### 6.2. Phân biệt rõ SATB và remembered set

| Câu hỏi | SATB pre-write barrier | Post-write / card / RSet |
| --- | --- | --- |
| Mục tiêu | Không bỏ sót graph sống tại đầu vòng concurrent marking | Không bỏ sót tham chiếu từ **ngoài CSet vào CSet** khi evacuate |
| Quan tâm tới | **Giá trị tham chiếu cũ** bị ghi đè | **Vị trí ghi tham chiếu/card nguồn** và các tham chiếu hiện diện |
| Hoạt động quan trọng khi | Concurrent marking đang diễn ra | Theo dõi tham chiếu giữa các vùng để phục vụ các lần GC |
| Sản phẩm khái niệm | Buffer/marking work cho SATB | Dirty cards, refinement, remembered-set information |

Không dùng hai thuật ngữ thay thế nhau: *pre-barrier giữ old value* và *post-barrier theo dõi nơi ghi* là hai công việc khác nhau.

## 7. JEP 475 thay đổi gì trong Java 24?

### 7.1. "Expansion" không đồng nghĩa ghi card hay quét heap

JEP 475 có tên **Late Barrier Expansion for G1**. "**Barrier expansion**" là **cách C2 JIT triển khai mã máy cho những barrier cần thiết**, chứ **không phải** thuật toán quyết định region nào thu gom, hay thao tác application tự gọi `CardTable.mark()`.

Trước JEP 475, G1 dùng cách **early barrier expansion** trong C2: barrier được mở rộng tương đối sớm thành nhiều node của biểu diễn trung gian (IR). Các pass tối ưu hóa C2 phải xem xét và xử lý số lượng lớn node đó trong khi tối ưu mã ứng dụng.

JEP 475 đưa việc mở rộng G1 barriers **sang giai đoạn muộn hơn của pipeline C2**, giảm độ phức tạp IR khi optimizer hoạt động:

```text
C2 trước JEP 475
  Reference store
       |
       v
  Mở rộng G1 barrier sớm thành nhiều IR nodes
       |
       v
  Các pass C2 phải xử lý IR mã ứng dụng + barrier
       |
       v
  Sinh machine code

C2 từ JDK 24 (JEP 475)
  Reference store + barrier ở dạng trừu tượng
       |
       v
  C2 tối ưu mã ứng dụng, với ít chi phí barrier IR hơn
       |
       v
  Mở rộng barrier muộn
       |
       v
  Sinh machine code với chức năng barrier được giữ nguyên
```

**Mục tiêu JEP:** làm đơn giản công việc bảo trì/tối ưu của G1 trong C2 và **giảm compilation overhead**. Đây là thay đổi **nội bộ của HotSpot**, không yêu cầu sửa `Node.next = child` hoặc bật một API mới trong source.

### 7.2. Tác động có thể đo đạc, nhưng không phải lời hứa tăng throughput

C2 trước đây mở rộng nhiều thao tác barrier trong IR ngay từ sớm; việc tối ưu chúng tốn chi phí biên dịch. Thực nghiệm được công bố trong quá trình thiết kế ghi nhận phần việc C2 liên quan barrier có thể tốn kém và **chuyển sang late expansion giúp giảm compilation overhead** mà không quan sát thấy suy giảm hiệu năng ứng dụng đáng kể trong các benchmark đó.

**Không suy ra**:

- Mọi ứng dụng sẽ giảm thời gian GC pause vì JEP 475.
- Mọi lần gọi `System.gc()` chạy nhanh hơn.
- Mọi instruction ghi reference sẽ ít hơn một số lượng cố định.
- Tăng tốc JIT 10–20% ở một số trường hợp sẽ đồng nghĩa toàn bộ request latency tăng/giảm 10–20%.
- Các collector khác như ZGC hoặc Shenandoah cũng dùng chính chuỗi barrier của G1.

Lợi ích thực tế phụ thuộc **tỷ lệ code được C2 compile, heap/GC workload, CPU, JDK build và profile ứng dụng**. Có thể quan sát compilation metrics và application throughput riêng để đánh giá, không gộp chúng thành một chỉ số.

### 7.3. Không cần một cờ JVM "bật late barrier" trong mã ứng dụng

Với một HotSpot JDK hiện đại đã chứa JEP 475, **bạn chỉ cần sử dụng G1 bình thường**:

```bash
java -XX:+UseG1GC -version
```

G1 là collector mặc định trong nhiều bản HotSpot hiện hành, nhưng dùng `-XX:+UseG1GC` trong ví dụ giúp mục đích rõ ràng. Không dùng `--enable-preview` hoặc một flag thử nghiệm không có tài liệu để "bật" JEP 475.

## 8. Bài thực hành: tạo reference churn để quan sát G1

Chúng ta không thể dùng Java source thuần để ép chính xác "object A nằm ở region X, object B nằm ở region Y", vì **vị trí heap do JVM quyết định**. Tuy vậy, có thể tạo workload **ghi đè các reference của những holder tồn tại lâu**, khiến G1 có cơ hội duy trì các thông tin trên khi xảy ra GC.

### 8.1. Ví dụ chạy độc lập: `BarrierGraphDemo.java`

```java
public class BarrierGraphDemo {
    static final int HOLDERS = 4_096;
    static final Holder[] ROOTS = new Holder[HOLDERS];

    static final class Holder {
        Payload child;
    }

    static final class Payload {
        final byte[] bytes = new byte[128];
        final int id;

        Payload(int id) {
            this.id = id;
        }
    }

    public static void main(String[] args) {
        // ROOTS giữ mạnh các Holder, giúp chúng sống qua nhiều lần GC.
        for (int i = 0; i < ROOTS.length; i++) {
            ROOTS[i] = new Holder();
        }

        long observed = 0;
        for (int round = 0; round < 200; round++) {
            for (int i = 0; i < ROOTS.length; i++) {
                // Reference store; có thể cần pre/post G1 barriers.
                ROOTS[i].child = new Payload(round * HOLDERS + i);
            }

            // Tạo áp lực allocation có giới hạn để quan sát các GC cycle.
            byte[][] scratch = new byte[8][];
            for (int j = 0; j < scratch.length; j++) {
                scratch[j] = new byte[128 * 1024];
            }

            observed += ROOTS[round % HOLDERS].child.id;
            if (round % 40 == 0) {
                System.out.println("round=" + round + ", value=" + observed);
            }
        }

        // Đọc sau cùng, tránh việc chương trình trở thành phép ghi vô ích.
        System.out.println("last=" + ROOTS[0].child.id);
        System.out.println("observed=" + observed);
    }
}
```

Điểm quan sát:

- `ROOTS` là static field giữ các `Holder` sống qua nhiều vòng; tùy GC, những holder có thể được promote sang old regions.
- Mỗi lần gán `ROOTS[i].child = ...` thay đổi một **reference field**, có liên quan tới cơ chế write barrier.
- Việc ghi đè reference cũng tạo điều kiện để hiểu **SATB pre-barrier** khi concurrent marking đang hoạt động.
- `scratch` làm tăng allocation rate, có thể tạo các young collection để quan sát log.
- Mã **không xác nhận** một barrier cụ thể đã chạy trên từng phép gán. Trình biên dịch có thể tối ưu mã và vị trí các object là chi tiết runtime.

### 8.2. Chạy với GC logging

Linux/macOS:

```bash
# Dùng JDK 24+ được hỗ trợ. Trước tiên kiểm tra phiên bản:
java --version

# G1 và heap nhỏ đủ để nhiều lần GC có thể xảy ra:
java -Xms64m -Xmx64m -XX:+UseG1GC \
  -Xlog:gc*=info \
  BarrierGraphDemo.java
```

Windows PowerShell:

```powershell
java --version
java -Xms64m -Xmx64m -XX:+UseG1GC -Xlog:gc*=info BarrierGraphDemo.java
```

**Đầu ra mẫu mang tính minh họa**, không khẳng định số lần GC:

```text
[...][info][gc] Using G1
round=0, value=0
[...][info][gc,start] GC(...) Pause Young (Normal) (G1 Evacuation Pause)
...
last=...
observed=...
```

Bạn nên tìm **những loại sự kiện** như `Pause Young`, `Pause Remark`, `Pause Cleanup`, `Pause Young (Mixed)` **nếu có**; với workload ngắn, việc không xuất hiện concurrent mark hoặc mixed GC là hoàn toàn bình thường.

### 8.3. Xem thêm thông tin remembered set/refinement

Nếu workload và bản JDK có xuất thêm chi tiết, thử:

```bash
java -Xms64m -Xmx64m -XX:+UseG1GC \
  -Xlog:gc*=debug \
  BarrierGraphDemo.java
```

Khi muốn lọc chính xác tag, kiểm tra trước:

```bash
java -Xlog:help
```

Trong HotSpot JDK hiện đại có các tag **`gc`**, **`remset`**, **`refine`**, **`phases`**. Ví dụ:

```bash
java -Xms64m -Xmx64m -XX:+UseG1GC \
  -Xlog:gc=info,gc+phases=debug,gc+remset=debug,gc+refine=debug \
  BarrierGraphDemo.java
```

**Không bảo đảm** mọi selector đều in ra dòng giống nhau trên mọi JDK hoặc workload: tag cho biết **nhóm log được phép hiển thị**, không ép JVM thực hiện GC phase đó. Chạy trong môi trường test vì `gc*=debug` có thể tạo output lớn và ảnh hưởng đo độ trễ.

### 8.4. Nếu không thấy "dirty card" trong log?

Điều đó **không chứng minh write barrier không hoạt động**. Thông tin card có thể đã được lọc/tổng hợp, không có sự kiện phù hợp với mức log, hoặc đi qua một fast path mà log không ghi. **Không coi unified GC logging là trace mỗi phép gán reference**.

## 9. Diễn giải GC phases mà không đoán mò

Các cụm từ thường hữu ích khi xem G1 log:

| Pha/log | Nói về gì? | Không đồng nghĩa |
| --- | --- | --- |
| `Pause Young (G1 Evacuation Pause)` | Pause thu gom các young regions | Không bảo đảm old → young references đã xuất hiện trong ví dụ |
| `Pause Young (Mixed)` | Pause có thể gồm young và old regions được chọn | Không phải Full GC quét toàn heap |
| `Merge Heap Roots` | Hợp nhất/chuẩn bị thông tin tham chiếu từ ngoài CSet | Không phải thời gian Java code ghi field |
| `Scan Heap Roots` | Quét các nguồn heap roots/card cần xem xét | Không phải bằng chứng một card đúng một field |
| `Concurrent Mark` và `Remark` | Quá trình đánh dấu đối tượng sống; SATB có vai trò | Không phải cùng chức năng với card table |
| `Pause Full (G1 Compaction Pause)` | Full GC khi G1 không thu hồi đủ theo chu kỳ bình thường hoặc lý do khác | Không phải lợi ích mặc định của JEP 475 |

**Tài liệu Oracle JDK 24–27** gợi ý điều tra `Merge Heap Roots` và `Scan Heap Roots` khi hai pha này chiếm tỷ lệ lớn trong GC pause. Những phase đó chịu tác động bởi lượng card/entry cần xử lý, **không thể kết luận một phép ghi field của ứng dụng là nguyên nhân duy nhất** chỉ từ một log.

### 9.1. Overhead của mutator và pause time không trùng nhau

Cần tách ba nhóm chi phí:

1. **Mutator write-barrier overhead**: mã phụ chạy trên đường ghi reference của ứng dụng; có thể ảnh hưởng throughput/CPU.
2. **Concurrent refinement/metadata overhead**: xử lý các card bị dirty, cập nhật structures; cạnh tranh tài nguyên với ứng dụng.
3. **Pause-time scan overhead**: hợp nhất và scan heap roots/candidate cards trước hoặc trong evacuation; ảnh hưởng pause latency.

Một tối ưu giảm công việc trên mutator có thể đẩy chi phí sang refinement/GC. JEP 475 lại chủ yếu thay đổi **cách JIT biên dịch barrier**, không phải cam kết giảm mọi chi phí kể trên.

## 10. Tối ưu và lựa chọn cấu hình hợp lý

### 10.1. Bắt đầu từ mặc định và đo đạc

Với HotSpot G1 trên các JDK hiện hành, ưu tiên:

```bash
java -XX:+UseG1GC -Xmx2g -XX:MaxGCPauseMillis=200 -jar app.jar
```

Đây là **ví dụ cú pháp**, không phải cấu hình tối ưu cho mọi ứng dụng. `MaxGCPauseMillis` là **mục tiêu mềm** (soft goal), không phải SLA đảm bảo. Trước khi tuning, ghi lại phiên bản/vendor JDK, heap size, CPU limit, allocation rate, throughput, p95/p99 và thời gian GC từng pha.

Tài liệu Oracle khuyến nghị **khởi đầu với G1 defaults**, nếu cần có thể đặt `-Xmx` và mục tiêu pause. Tránh cố định young generation bằng `-Xmn` như cách tối ưu mặc định: G1 dùng kích thước young để điều chỉnh thời gian pause.

### 10.2. Khi Scan Heap Roots / Merge Heap Roots quá cao

Nếu log cho thấy hai pha này chiếm tỷ trọng lớn, có thể cân nhắc:

- **Giảm số tham chiếu chéo region ở cấp thiết kế dữ liệu** nếu hợp lý. Ví dụ tránh giữ graph mutable khổng lồ liên kết qua nhiều thế hệ khi không cần thiết; không phá vỡ tính đúng đắn ứng dụng để "né barrier".
- **Xem xét `-XX:G1HeapRegionSize`**: region lớn hơn có thể giảm một số tham chiếu chéo region, nhưng cũng thay đổi cấu trúc heap, humongous-object threshold và khối lượng evacuation. Chỉ thay đổi sau khi đo trên workload thật.
- **Xem xét kích thước card `-XX:GCCardSizeInBytes`** nếu tài liệu/chính bản JVM hỗ trợ và bài toán thật sự cần. Card nhỏ hơn có thể giảm việc quét dư, **đổi lại tốn thêm metadata**. Đây không phải cờ nên áp dụng đại trà.
- **Đo mức độ object lifetime/promotions**; cách ứng dụng tạo dữ liệu có thể có ảnh hưởng lớn hơn chi tiết mở rộng barrier trong JIT.

Oracle nêu gợi ý điều chỉnh khi chi phí Merge/Scan Heap Roots rất cao, nhưng **không khuyến nghị đổi GC flags hàng loạt**. Nếu không có số liệu rõ ràng, giữ mặc định.

### 10.3. Đừng "tắt write barrier" để lấy tốc độ

**Không có API Java chuẩn** cho phép ứng dụng tùy ý tắt G1 write barriers. Các kiểm tra này là điều kiện cho tính đúng đắn của GC. Cố can thiệp vào HotSpot internals/Unsafe để bỏ qua các rào chắn có thể làm mất dữ liệu, crash JVM hoặc tạo lỗi khó tái hiện.

Trong phạm vi ứng dụng, cách là **thiết kế dữ liệu ít mutable hơn khi phù hợp**, giảm ghi đè reference không cần thiết và theo dõi hiệu năng, **không can thiệp vào invariant GC**.

## 11. Những hiểu lầm thường gặp

### "G1 chỉ cần nhớ tham chiếu từ old sang young"

Old → young là trường hợp tiêu biểu của generational GC, nhưng G1 thu gom theo **region** và có thể thực hiện mixed collections. Do đó tracking tham chiếu **giữa các region** và từ **ngoài CSet vào CSet** là mô hình đầy đủ hơn. Không được mô tả toàn bộ RSet chỉ bằng một thế hệ.

### "Một card dirty bằng một object bị thay đổi"

**Sai.** Card là khoảng byte của heap, có thể chứa nhiều fields/objects; nó chỉ mô tả một vùng cần kiểm tra.

### "Một region luôn có một remembered set riêng"

**Không còn là mô tả chung cho JDK mới.** Tài liệu JDK 26–27 mô tả **RSet theo nhóm regions**, trong khi mô hình per-region thường xuất hiện trong bài viết cũ và một số mô tả Java 24. Nên hiểu **vai trò** thay vì cố định layout metadata.

### "Pre-write và post-write làm cùng một việc"

**Sai.** Pre-write phục vụ SATB marking bằng cách quan tâm giá trị **cũ**; post-write phục vụ card/RSet bằng cách quan tâm **vị trí cập nhật** và các tham chiếu liên quan.

### "Dùng `volatile` sẽ thay thế GC write barrier"

**Sai.** Java Memory Model synchronization và GC tracking là **hai bài toán khác nhau**. `volatile`/`synchronized` không làm mất nhu cầu GC theo dõi tham chiếu trên heap.

### "JEP 475 giảm tất cả GC pause 20%"

**Sai.** JEP 475 chuyển barrier expansion về muộn trong **C2 compilation pipeline**. Các con số thử nghiệm liên quan compilation overhead không phải tỷ lệ tăng hiệu năng hay giảm pause được bảo đảm.

### "Ứng dụng phải viết code xử lý card table"

**Sai.** `Owner.child = value` là Java bình thường. JVM quản lý write barriers, card table, remembered set và các tối ưu C2. Không dùng package nội bộ HotSpot để trực tiếp cập nhật chúng.

## 12. Bài tập tư duy, kiểm thử và đáp án gợi ý

### Bài 1 — Xác định nguồn tham chiếu

Region A chứa một object `Owner` với field trỏ tới đối tượng ở region B. B nằm trong CSet nhưng A không nằm trong CSet. Khi evacuate B, G1 cần biết vùng nhớ nào?

**Gợi ý:** card/địa chỉ tham chiếu nằm trong **A**, là nguồn ở ngoài CSet trỏ vào B; remembered set giúp xác định vị trí ứng viên để scan.

### Bài 2 — Trình bày đường xử lý card

Vẽ chuỗi `reference store → post-write barrier → dirty card → refinement → RSet → evacuation scan`. Nói bước nào xảy ra đồng bộ với write, bước nào có thể làm sau, và vì sao không thể khẳng định một RSet entry chính xác cho từng phép gán.

### Bài 3 — Mô tả SATB

Tại đầu concurrent marking có `root → A → B`. Sau đó ứng dụng ghi `A.next = null`. Nếu chưa đánh dấu B, vì sao cần pre-write barrier?

**Gợi ý:** ghi lại **old reference B** để bảo toàn logical snapshot, tránh bỏ sót một đối tượng được coi là sống ở đầu vòng marking.

### Bài 4 — Đánh giá JEP 475

So sánh **early barrier expansion** với **late barrier expansion** trong C2. Liệt kê một metric liên quan compilation, một metric liên quan GC pause, và giải thích vì sao chúng không đồng nhất.

### Bài 5 — Đọc tài liệu theo phiên bản

Một slide cũ khẳng định: “G1 bảo đảm mỗi region có đúng một RSet vĩnh viễn”. Hãy đối chiếu tài liệu Oracle JDK 24 với JDK 27 để sửa phát biểu.

**Gợi ý:** tài liệu mới mô tả **remembered sets theo nhóm regions**, trong khi invariant cần theo dõi tham chiếu ngoài CSet vẫn giữ nguyên.

### Bài 6 — Kiểm tra workload

Chạy `BarrierGraphDemo.java` với G1 và GC logs. Giải thích vì sao:

- Một số lần chạy có nhiều `Pause Young` nhưng không có `Pause Young (Mixed)`.
- Không có log dirty card **không chứng tỏ** barrier không tồn tại.
- Thời gian mỗi phase thay đổi khi số lượng holders, heap size và hardware thay đổi.

### Bài 7 — Tuning an toàn

GC log cho thấy `Scan Heap Roots` cao hơn mong đợi. Bạn sẽ đo dữ liệu nào trước khi thử đổi `-XX:G1HeapRegionSize` hoặc card size? Nêu ít nhất một rủi ro của việc thay đổi region size.

**Gợi ý:** đo phase times trên nhiều chu kỳ, tỷ lệ p95/p99, memory footprint, allocation/promotion, CPU limit, cross-region references; region lớn hơn có thể làm thay đổi humongous-object threshold, kích thước CSet và thời gian evacuate.

## 13. Tài liệu chính thức và kiến thức còn áp dụng

- [OpenJDK — JEP 475: Late Barrier Expansion for G1](https://openjdk.org/jeps/475): lý do chuyển barrier expansion từ sớm sang muộn trong C2 JIT, Java 24.
- [Oracle — Significant Changes in JDK 24](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html): xác nhận JEP 475 là cải tiến **performance/runtime**, không phải preview API.
- [Oracle JDK 24 — Garbage-First (G1) Garbage Collector](https://docs.oracle.com/en/java/javase/24/gctuning/garbage-first-g1-garbage-collector1.html): regions, collection set, remembered set, SATB marking và kích thước card mặc định.
- [Oracle JDK 27 — Garbage-First (G1) Garbage Collector](https://docs.oracle.com/en/java/javase/27/gctuning/garbage-first-g1-garbage-collector.html): remembered set **theo nhóm regions** và vai trò trong evacuation, giúp tránh suy diễn từ layout cũ.
- [Oracle JDK 24 — Garbage-First Garbage Collector Tuning](https://docs.oracle.com/en/java/javase/24/gctuning/garbage-first-garbage-collector-tuning.html): hướng dẫn đọc `Merge Heap Roots`/`Scan Heap Roots` và tối ưu dựa trên log.
- [Oracle JDK 27 — Garbage-First Garbage Collector Tuning](https://docs.oracle.com/en/java/javase/27/gctuning/garbage-first-garbage-collector-tuning.html): đối chiếu hướng dẫn tuning hiện hành trên JDK mới.
- [Inside Java — When should a compiler expand garbage collection barriers?](https://inside.java/2024/02/16/when-should-a-compiler-expand-gc-barriers/): giải thích trực giác early/late expansion, chi phí biên dịch và trade-off chất lượng machine code.
- [Oracle — `java -Xlog` / Unified Logging](https://docs.oracle.com/en/java/javase/24/docs/specs/man/java.html): cú pháp các log selector để phân tích hành vi G1 khi chạy chương trình thật.

**Tổng kết:** **write barrier** duy trì các invariant của GC khi ứng dụng ghi tham chiếu. **Pre-write** giúp bảo toàn thông tin SATB của giá trị cũ; **post-write** giúp đánh dấu card và tổ chức tracking các tham chiếu ngoài CSet. **Card table** ghi nhận nơi thay đổi, còn **remembered set** xác định các card nguồn cần scan khi thu gom. **JEP 475 (Java 24)** tối ưu **cách C2 biên dịch barrier**, không thay đổi trách nhiệm viết mã của lập trình viên. Với JDK mới, đặc biệt cần ghi nhớ rằng **RSet có thể được tổ chức theo nhóm region** và hiệu năng phải được đo trên workload thực tế.
