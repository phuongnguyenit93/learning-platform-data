# JEP 483: Ahead-of-Time Class Loading and Linking

> **Tình trạng tính năng (29/11/2026):** [JEP 483](https://openjdk.org/jeps/483) được **phát hành chính thức trong JDK 24**, không phải preview hay incubator. Nó đưa cơ chế **nạp và liên kết lớp trước thời điểm chạy ứng dụng** vào HotSpot thông qua **AOT cache**. Tính năng tiếp tục có trên các JDK mới. Từ **JDK 25**, [JEP 514](https://openjdk.org/jeps/514) giúp tạo AOT cache bằng một lệnh; **JDK 26** bổ sung khả năng tương thích nhiều garbage collector hơn ([JEP 516](https://openjdk.org/jeps/516)). Bài này ưu tiên **JDK 25 LTS trở lên** cho lệnh thực hành, chỉ giữ quy trình JDK 24 ở dạng tham chiếu lịch sử. Không cần `--enable-preview` để dùng AOT cache.

## 1. JEP 483 giải quyết vấn đề gì?

Khi một ứng dụng Java được khởi động, JVM phải thực hiện nhiều công việc trước khi xử lý được yêu cầu đầu tiên:

1. **Tìm và nạp class:** định vị các `.class` tương ứng từ JDK, classpath, JAR hoặc module path rồi đọc/diễn giải cấu trúc class file.
2. **Liên kết (*linking*):** xác minh bytecode (`verification`), chuẩn bị thông tin runtime (`preparation`), và giải quyết một số tham chiếu symbolic (`resolution`, có thể diễn ra lười theo nhu cầu).
3. **Khởi tạo (*initialization*):** chạy static initializer và khởi tạo các trường static khi Java yêu cầu.
4. **Bắt đầu công việc ứng dụng:** tạo object, gọi framework, kết nối I/O, xử lý request. HotSpot tiếp tục thực hiện JIT compilation khi thích hợp.

Đối với ứng dụng có hàng nghìn class, đặc biệt các service khởi động thường xuyên, việc lặp lại bước 1–2 tốn CPU và tăng độ trễ đến khi hệ thống sẵn sàng (*startup time*, *time to first request*).

**JEP 483** tận dụng nhận xét: nhiều lần chạy của cùng một ứng dụng **nạp phần lớn các class giống nhau**. Thay vì luôn lặp lại toàn bộ công việc nạp/liên kết, JVM có thể **ghi nhận các class thực sự được sử dụng trong một lần chạy huấn luyện**, xây dựng AOT cache chứa các class ở trạng thái đã được xử lý trước, rồi **dùng lại thông tin đó** trong các lần khởi động sau.

### Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt **AOT Class Loading & Linking** với **Class Data Sharing (CDS)**, **AOT compilation thành native executable**, **JIT** và **class initialization**.
- Giải thích ba giai đoạn **training → assembly → production**, điều kiện để cache hợp lệ và khi nào phải tạo lại.
- Tạo và sử dụng AOT cache bằng **JDK 25+** với các cờ `-XX:AOTCacheOutput`, `-XX:AOTCache` và `-XX:AOTMode`.
- Nhận diện khác biệt của **cách dùng JDK 24 so với JDK 25–27**, đặc biệt sự đơn giản hóa của JEP 514 và chế độ `required` trong JDK 27.
- Đánh giá cold start, tính tương thích và rủi ro production mà không coi cache là cơ chế bảo đảm tăng tốc trong mọi tình huống.

## 2. Điều gì thật sự được làm AOT?

**AOT** ở đây có nghĩa là **chuẩn bị trước một phần công việc của JVM**, không có nghĩa toàn bộ ứng dụng được dịch thành mã máy độc lập.

| Khái niệm | Công việc | Có phải kết quả của JEP 483? |
|---|---|---|
| **Class loading** | Định vị/đọc class file và tạo cấu trúc runtime đại diện cho class. | **Có**: một phần công việc được thực hiện trước, lưu vào AOT cache. |
| **Class linking** | Xác minh, chuẩn bị và có thể giải quyết sẵn một số tham chiếu quan trọng. | **Có**: class có thể được dùng ở trạng thái đã liên kết thay vì làm lại từ đầu. |
| **Class initialization** | Chạy `<clinit>` / static initializer có thể tạo hiệu ứng phụ. | **Không được đánh đồng** với toàn bộ quá trình linking. Không dựa vào cache để bỏ qua các hiệu ứng khởi tạo ứng dụng phải thực hiện đúng lúc. |
| **JIT compilation** | Dịch và tối ưu hóa mã Java thành machine code trong runtime. | **Không bị thay thế**; JVM vẫn thực thi theo cơ chế HotSpot thông thường. |
| **AOT native image** | Tạo binary native chạy độc lập khỏi quy trình launcher/JVM Java tiêu chuẩn. | **Không**: `.aot` là dữ liệu cache do HotSpot tiêu thụ, **không phải** tệp thực thi. |

JEP 483 là một bước phát triển từ **Class Data Sharing (CDS)**. CDS vốn có thể chia sẻ dữ liệu class đã được đọc/phân tích; AOT cache mở rộng hướng này tới **trạng thái class đã nạp và liên kết**, giúp chuyển thêm công việc khỏi đường khởi động nóng. Trên những JDK tiếp theo, nền tảng này được dùng cho các cải tiến khác, chẳng hạn JEP 515 về **AOT Method Profiling** trong JDK 25; không nhầm các cải tiến của bản sau với riêng phạm vi JEP 483.

### Không phải mọi class đều có sẵn trong cache

AOT cache được tạo từ **đường chạy thực sự được quan sát** khi training; nó không dự đoán hoàn hảo toàn bộ nhánh chương trình, plugin hoặc class được nạp động trong production. Những class **không** có sẵn trong cache vẫn có thể được JVM nạp/liên kết **bình thường khi cần**.

Do đó:

- Cache có thể **chỉ tăng tốc một phần** của startup.
- Hiệu quả phụ thuộc ứng dụng, framework, classpath, workload và số class xuất hiện trong thời điểm cần tối ưu.
- Không biến cache thành một danh sách cho phép/chặn class. **AOT là tối ưu hiệu năng**, không phải cơ chế phân quyền, sandbox hay thay thế trình xác minh của JVM.

## 3. Kiến trúc ba giai đoạn: training, assembly và production

Ngay từ JDK 24, mô hình AOT cache được thiết kế thành ba giai đoạn:

```text
                     (1) TRAINING
       Chạy ứng dụng với workload đại diện
                         │
                         ▼
              app.aotconfig
          dữ liệu/cấu hình huấn luyện
                         │
                         ▼
                    (2) ASSEMBLY
           JVM tạo các AOT artifacts
                         │
                         ▼
                   app.aot
             AOT cache để triển khai
                         │
                         ▼
                   (3) PRODUCTION
       JVM dùng cache, nạp/liên kết lớp nhanh hơn
```

| Giai đoạn | JVM làm gì? | Sản phẩm cần quan sát |
|---|---|---|
| **Training / record** | **Thực sự chạy ứng dụng** với workload đại diện; ghi lại thông tin về những class và hoạt động cần đưa vào cache. | Một tệp cấu hình tạm hoặc tệp `.aotconfig` khi chạy tách giai đoạn. |
| **Assembly / create** | Dùng dữ liệu training để xây dựng AOT cache. **Không chạy nghiệp vụ của ứng dụng như một production invocation.** | Tệp `.aot` phù hợp với ứng dụng và môi trường. |
| **Production / sử dụng cache** | Chạy ứng dụng với cache đã tạo; HotSpot tận dụng các AOT artifacts tương thích để giảm chi phí startup. | Ứng dụng vẫn trả kết quả đúng; có thể giảm startup/warm-up sau đo lường. |

**JEP 514 trong JDK 25** không loại bỏ mô hình ba giai đoạn, mà **ẩn bước assembly riêng** trong lệnh tiện dụng `-XX:AOTCacheOutput=...`: lệnh đó chạy training, sau đó JVM thực hiện assembly (có thể dùng một JVM process khác) để tạo `.aot`. Đây là lý do một lần gọi `java` có thể tạo cache, nhưng công việc chuẩn bị vẫn tồn tại và có **chi phí CPU, bộ nhớ, thời gian**.

### Phân biệt tệp dữ liệu

- `app.aotconfig`: dữ liệu huấn luyện để JVM dùng trong assembly khi chọn quy trình tách ba giai đoạn; **không** phải cache production hoàn chỉnh.
- `app.aot`: kết quả assembly; file được đưa cùng ứng dụng cho JVM đọc trong lần chạy sau.
- `app.jar` hoặc `classes/`: mã ứng dụng được build; **phải giữ tương thích** với cache. Cache không thay thế mã ứng dụng và không nên đưa vào classpath như một JAR.

## 4. Mốc phiên bản: JEP 483 và các cải tiến còn áp dụng

| JDK | Mốc thay đổi | Hướng thực hành hiện nay |
|---|---|---|
| **JDK 24** | **JEP 483**: AOT class loading và linking; quy trình rõ ràng `record → create → dùng cache`. | Học cơ chế lịch sử; không lấy đây làm mẫu lệnh ưu tiên cho ứng dụng mới. |
| **JDK 25 LTS** | **JEP 514**: tạo cache bằng **một lệnh training + assembly tự động**. **JEP 515**: AOT Method Profiling bổ sung tối ưu cho warm-up/JIT. | **Baseline của ví dụ chính trong bài**; dùng `AOTCacheOutput` rồi `AOTCache`. |
| **JDK 26** | **JEP 516**: AOT object caching có thể làm việc với nhiều GC, kể cả ZGC, qua cách lưu/khôi phục phù hợp hơn. | Xem release notes/GC options của bản chạy thực tế; vẫn phải kiểm thử cache. |
| **JDK 27** | Duy trì AOT cache và các cờ chính. `AOTMode=required` là tên fail-fast rõ nghĩa; `on` là alias **không khuyến nghị tiếp tục sử dụng**. | Ưu tiên `auto` để có fallback trong production; dùng `required` có chủ đích để chẩn đoán. |

**Không có cờ `--enable-preview`:** đây là khả năng của **HotSpot runtime**, không phải một preview API giống Structured Concurrency. Việc biên dịch một lớp bằng `javac --release 25` và tối ưu lúc chạy bằng `java -XX:...` là **hai quyết định độc lập**.

## 5. Thực hành JDK 25+: tạo AOT cache bằng một lệnh

Ví dụ minh họa là ứng dụng Java thuần để người học tập trung vào quy trình tạo cache, không cần Spring hay Gradle. Hãy chạy **toàn bộ lệnh** từ thư mục thực hành tự tạo trên máy có **JDK 25 LTS trở lên**.

### 5.1. Tạo ứng dụng mẫu

Cây thư mục sau khi chuẩn bị:

```text
aot-lab/
├── src/
│   └── demo/
│       └── AotDemo.java
├── out/                 # tạo khi biên dịch
├── app.jar              # tạo khi đóng gói
└── app.aot              # tạo khi training
```

Tạo tệp **`src/demo/AotDemo.java`**:

```java
package demo;

import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.stream.Collectors;

public final class AotDemo {
    record Sale(String region, int amount) { }

    static Map<String, Integer> byRegion(List<Sale> sales) {
        return sales.stream().collect(Collectors.groupingBy(
                Sale::region,
                TreeMap::new,
                Collectors.summingInt(Sale::amount)));
    }

    public static void main(String[] args) {
        List<Sale> sales = List.of(
                new Sale("HCM", 40),
                new Sale("HN", 25),
                new Sale("HCM", 15));

        System.out.println(byRegion(sales));
    }
}
```

Chương trình **không phụ thuộc dữ liệu ngẫu nhiên**, không kết nối network và có đầu ra dễ kiểm tra:

```text
{HCM=55, HN=25}
```

Với service thật, training nên đi qua logic khởi động, container/framework initialization và một vài đường gọi tiêu biểu của request. **Đừng** thêm logic “chỉ để làm JVM nóng” làm thay đổi hệ thống production, chẳng hạn ghi dữ liệu thật vào database trong training.

### 5.2. Biên dịch và tạo JAR

**Bash (Linux/macOS):**

```bash
mkdir -p out
javac --release 25 -d out src/demo/AotDemo.java
jar --create --file app.jar --main-class demo.AotDemo -C out .
java -jar app.jar
```

**PowerShell (Windows):**

```powershell
New-Item -ItemType Directory -Force out | Out-Null
javac --release 25 -d out src/demo/AotDemo.java
jar --create --file app.jar --main-class demo.AotDemo -C out .
java -jar app.jar
```

Đầu ra từ `java -jar app.jar` phải là `{HCM=55, HN=25}`. Việc dùng **JAR có đường dẫn ổn định** (thay vì chạy trực tiếp tệp nguồn `.java`) giúp quy trình training/production rõ ràng; tính tương thích của classpath hoặc `-jar` là một phần quan trọng trong tính hợp lệ của cache.

### 5.3. Training và assembly bằng một lệnh trên JDK 25+

```bash
java -XX:AOTMode=auto -XX:AOTCacheOutput=app.aot -jar app.jar
```

Lệnh này **chạy ứng dụng như một training run**, in `{HCM=55, HN=25}`, đồng thời chuẩn bị tạo cache tại `app.aot`. Khi JVM hoàn thành quá trình kết thúc/assembly thành công, tệp `app.aot` xuất hiện. **Đừng coi lệnh đã hoàn tất chỉ vì ứng dụng đã in ra một dòng**; hãy xác nhận tệp cache tồn tại và quá trình tạo kết thúc không lỗi.

`-XX:AOTMode=auto` là chế độ mặc định. Ta viết **tường minh** để dễ quan sát workflow và nhất quán khi chuyển môi trường; theo tài liệu HotSpot JDK 25–27, khi có `AOTMode` trên command line thì cơ chế **AOT class linking** được bật theo mặc định, trừ khi đã tắt rõ bằng `-XX:-AOTClassLinking`.

### 5.4. Chạy production có cache

```bash
java -XX:AOTMode=auto -XX:AOTCache=app.aot -jar app.jar
```

Kết quả nghiệp vụ vẫn là:

```text
{HCM=55, HN=25}
```

**Khác biệt:** các class đã được ghi nhận trong cache tương thích có thể có sẵn ở trạng thái đã được nạp/liên kết, giảm công việc khi startup. Ứng dụng **vẫn chạy trên JVM HotSpot**, vẫn cần file `app.jar`, và vẫn có thể nạp những class mới không được training.

Để xác nhận cache đã được dùng, bật Unified Logging:

```bash
java -XX:AOTMode=auto -XX:AOTCache=app.aot -Xlog:aot -jar app.jar
```

Log AOT cho biết quá trình tìm/nạp cache, lý do dùng hoặc không dùng. **Không** kết luận “đã tăng tốc” chỉ vì lệnh không báo lỗi; phải đo thời gian và so sánh với lần chạy không dùng cache.

### 5.5. Tại sao ví dụ nhỏ có thể chưa thấy tăng tốc?

Ứng dụng mẫu chỉ tạo vài record và chạy một stream, nên startup overhead của hệ điều hành, JDK hoặc Java launcher có thể lớn so với lượng class của riêng ứng dụng. Cache có thể tốn thêm I/O để mở/ánh xạ, và mức lợi có thể rất nhỏ hoặc nằm trong nhiễu đo.

**Mục tiêu của ví dụ là kiểm chứng quy trình và ngữ nghĩa**, không hứa hẹn một tỉ lệ cải thiện cố định. Với một dịch vụ có nhiều dependency/framework, hãy đo cold start và time-to-ready theo workload tiêu biểu trước khi đưa ra quyết định triển khai.

## 6. Quy trình ba pha còn hữu ích: record và create tách rời

Lệnh một bước ở mục 5 phù hợp cho thử nghiệm và nhiều pipeline build đơn giản. Khi cần **kiểm soát training và assembly riêng** — ví dụ training ở môi trường có dữ liệu mô phỏng, còn assembly trên máy build nhiều RAM — quy trình ba pha của JEP 483 **vẫn được hỗ trợ trong JDK 25–27**.

Với cùng `app.jar` đã build, dùng:

**Pha 1 — record:**

```bash
java -XX:AOTMode=record -XX:AOTConfiguration=app.aotconfig -jar app.jar
```

Chạy workload ứng dụng thật; khi kết thúc, JVM ghi cấu hình vào `app.aotconfig`.

**Pha 2 — create:**

```bash
java -XX:AOTMode=create -XX:AOTConfiguration=app.aotconfig -XX:AOTCache=app.aot -jar app.jar
```

JVM đọc cấu hình và **tạo `app.aot`**, **không chạy lại logic main của ứng dụng** như một phiên production. `-XX:AOTCache=app.aot` ở chế độ `create` chỉ **đặt tên file output** — không phải yêu cầu load cache đã tồn tại.

**Pha 3 — sử dụng:**

```bash
java -XX:AOTMode=auto -XX:AOTCache=app.aot -jar app.jar
```

Mô hình này được dùng xuyên suốt các phiên bản; chỉ riêng **cú pháp và option ergonomic** đã thay đổi qua thời gian. **Không kết hợp** `-XX:AOTCache` với `-XX:AOTCacheOutput` trong **cùng một lệnh**: chúng có vai trò khác nhau và được tài liệu launcher quy định là không dùng chung.

### JDK 24: cú pháp lịch sử của JEP 483

Ở đúng JDK 24, workflow thường gặp là:

```bash
# Chỉ để hiểu cách JEP 483 được giới thiệu trên JDK 24:
java -XX:AOTMode=record -XX:AOTConfiguration=app.aotconfig -jar app.jar
java -XX:AOTMode=create -XX:AOTConfiguration=app.aotconfig -XX:AOTCache=app.aot -jar app.jar
java -XX:AOTMode=auto -XX:AOTCache=app.aot -jar app.jar
```

Cú pháp đó **không sai về nguyên lý**, nhưng khi triển khai với **JDK 25+** nên ưu tiên một bước `AOTCacheOutput` nếu không có nhu cầu tách build. Tính năng JEP 483 **không phải preview**, dù Java 24 chứa nhiều tính năng ngôn ngữ/API khác còn preview.

> **Quan trọng:** `app.jar` build bằng `--release 25` ở mục 5 **không chạy được trên JDK 24** vì bytecode target Java 25. Muốn kiểm chứng riêng JDK 24 phải build ứng dụng bằng một JDK thích hợp với `--release 24` và tạo **AOT cache mới trên chính JDK 24**. Không sao chép tệp `.aot` đã tạo bằng JDK 25/27 sang JDK 24 để dùng lại.

## 7. Các tùy chọn JVM: phải hiểu đúng chức năng

Những cờ dưới đây thuộc **HotSpot**, không phải `javac` và không làm thay đổi public API của mã Java:

| Cờ | Ý nghĩa hiện hành | Lưu ý |
|---|---|---|
| `-XX:AOTCacheOutput=app.aot` | Trong JDK 25+, tạo AOT cache từ training run và bước assembly được tự động hóa. | Tạo cache **mới**, không phải đường dẫn để nạp cache production. |
| `-XX:AOTCache=app.aot` | Chỉ ra cache để dùng khi chạy; với `AOTMode=create` lại là đích ghi. | Không kết hợp cùng `AOTCacheOutput` trong một lần gọi. |
| `-XX:AOTConfiguration=app.aotconfig` | Tệp cấu hình training, dùng với `record` và `create`. | Thường không cần chỉ ra trực tiếp trong one-step mode. |
| `-XX:AOTMode=auto` | Tự chuyển thành record khi có `AOTCacheOutput`, hoặc dùng cache nếu hợp lệ; không hợp lệ thì **fallback** chạy bình thường. | **Ưu tiên trong production** khi availability quan trọng hơn việc bắt buộc phải dùng cache. |
| `-XX:AOTMode=record` | Chạy ứng dụng để ghi dữ liệu training. | Phải cung cấp `AOTConfiguration` hoặc `AOTCacheOutput`. |
| `-XX:AOTMode=create` | Xây cache từ dữ liệu training đã ghi. | Không chạy nghiệp vụ main; cần `AOTConfiguration`. |
| `-XX:AOTMode=off` | Không sử dụng AOT cache. | Dùng cho một phép đo baseline/chẩn đoán, nhưng phân biệt với mặc định có sẵn CDS/AOT của JDK. |
| `-XX:AOTMode=required` | **JDK 27:** yêu cầu cache hợp lệ; nếu không nạp được thì **dừng JVM với lỗi**. | Phù hợp kiểm tra fail-fast, không phải lựa chọn mặc định cho production dễ bị thay đổi cờ. |
| `-XX:AOTMode=on` | Cách gọi fail-fast đã có ở JDK 24/25; **JDK 27 chỉ giữ làm alias cho `required` và không khuyến nghị tiếp tục dùng**. | Không lấy `on` làm ví dụ chuẩn JDK mới khi đã có `required`. |
| `-XX:+AOTClassLinking` | Bật tối ưu nâng cao khi liên kết class trước (ví dụ hỗ trợ sẵn một số resolution cho `invokedynamic`). | Có ràng buộc tương thích với một số JVM/module/agent options. |
| `-XX:-AOTClassLinking` | Tắt phần class linking nâng cao khi cần tính tương thích. | Có thể làm giảm lợi ích; không nên dùng để che một lỗi cấu hình chưa được hiểu. |
| `-Xlog:aot` | In Unified Logging về việc xử lý/nạp AOT cache. | Hữu ích để xác nhận vì sao cache được chấp nhận hoặc bị từ chối. |

Theo tài liệu `java` của JDK 25–27, khi **đưa `-XX:AOTMode=...` tường minh lên command line**, `AOTClassLinking` được bật theo mặc định, trừ khi có `-XX:-AOTClassLinking`. Vì vậy bài viết dùng `-XX:AOTMode=auto` ở cả pha training và production để hành vi rõ ràng. Nếu chỉ nhập một cờ `AOTCacheOutput` rồi trông chờ mọi tối ưu nâng cao, cần đọc và kiểm tra cờ thực tế trong runtime đang dùng.

### Kiểm tra cache đã nạp bằng `required`

Trên **JDK 27**:

```bash
java -XX:AOTMode=required -XX:AOTCache=app.aot -Xlog:aot -jar app.jar
```

Lệnh này cố ý **thất bại** nếu cache không hợp lệ, giúp chẩn đoán sự khác nhau giữa “application vẫn chạy” và “JVM thật sự sử dụng cache”. Nếu `AOTMode=auto`, cùng lỗi tương thích có thể khiến JVM **bỏ qua cache và chạy tiếp** — đó là hành vi mong muốn của chế độ phục vụ production.

Trên **JDK 25**, chế độ fail-fast còn được tài liệu gọi là `-XX:AOTMode=on`. Không ép cùng một chuỗi tùy chọn đó hoạt động giống hệt giữa các JDK; để tránh nhầm, **chương trình chính sử dụng `auto`**, còn `required` chỉ được minh họa riêng cho JDK 27.

## 8. Điều kiện tương thích: khi nào bắt buộc tạo lại cache?

AOT cache **không phải tệp độc lập, mang đi mọi máy đều dùng được**. Theo tài liệu launcher JDK 25–27, cache phụ thuộc ít nhất vào:

1. **Ứng dụng/đường khởi chạy**: classpath, `-jar` hoặc module path; tính nhất quán của các JAR và nội dung được load.
2. **JDK release** được dùng để build cache và chạy ứng dụng.
3. **Hệ điều hành và CPU architecture** (platform).
4. **Một số JVM options và module/agent settings** tác động đến class loading/linking.

| Thay đổi giữa training và production | Rủi ro | Hành động khuyến nghị |
|---|---|---|
| Đổi phiên bản JDK, bản build hoặc image JDK | Không đúng runtime tương thích với cache. | **Tạo lại cache** bằng JDK và môi trường đích. |
| Nâng phiên bản dependency JAR / đổi classpath hoặc module path | Model class, module graph hay đường dẫn không còn khớp. | **Tạo lại cache**, kiểm thử classpath và cả framework packaging. |
| Chạy trên OS/CPU khác, ví dụ khác kiến trúc | Cache không hỗ trợ chạy xuyên nền tảng. | Tạo cache riêng cho từng nhóm môi trường. |
| Thêm Java agent/JVMTI hook để sửa class khi load | Class có thể không còn giống thời điểm training; JEP 483 có hạn chế khi class bị biến đổi. | Kiểm tra agent compatibility; thử chế độ `auto` và xem `-Xlog:aot`. |
| Dùng `--patch-module`, `--upgrade-module-path`, `--limit-modules` hoặc module options khác biệt | Có thể làm sai module graph/cản trở CDS/AOT linking. | Tránh cấu hình không nhất quán; tạo lại hoặc bỏ cache nếu cần. |
| Workload production kích hoạt class chưa có trong training | Cache **thiếu những class đó**, nhưng ứng dụng vẫn có thể nạp bình thường. | Bổ sung workload training tiêu biểu; không coi là lỗi correctness mặc nhiên. |
| Thay tham số nghiệp vụ nhưng giữ nguyên build và classpath | Có thể thay các nhánh class được dùng, giảm hiệu quả cache. | Kiểm thử ngữ nghĩa và coverage của training, không mặc định phải tạo lại chỉ vì một argument. |

Về vận hành, nên coi `app.aot` là **artifact của đúng cặp (ứng dụng, runtime, platform)**. Gắn nó với tag/version hoặc digest của build, không tạo một cache toàn cục dùng cho mọi service. Khi phát hành một image/container mới, tốt nhất **đóng gói cache và JDK/artifact ứng dụng tương thích cùng nhau** hoặc tạo cache phù hợp ở môi trường triển khai.

### Đường dẫn classpath có thể làm cache kém hiệu quả

Khi training, có thể vô tình chạy với classpath chứa **thư viện test, agent hoặc class mà production không dùng**. Cache lúc đó chứa dữ liệu không cần thiết, tăng kích thước và chi phí tải; ngược lại nếu training không đi qua các lớp khởi tạo thường dùng ở production, lợi ích sẽ thấp.

Với framework đóng gói **nested JAR** hoặc custom class loader (ví dụ một số dạng executable Spring Boot JAR), hãy xem tài liệu **JVM AOT Cache** của chính framework và quy trình đóng gói hỗ trợ (có thể cần unpacked archive) trước khi áp dụng nguyên lệnh `-jar` đơn giản từ ví dụ học thuật. Không thể giả định mọi kiểu packaging/plugin đều tương thích hoàn toàn.

## 9. Training hiệu quả và tránh hiệu ứng phụ

AOT cache chỉ thực sự giúp ích khi training **đại diện cho class-loading pattern của production**:

| Yêu cầu | Cách triển khai |
|---|---|
| **Tính đại diện** | Khởi động đúng framework/component, mô phỏng những đường xử lý request phổ biến và các feature flags thực sự dùng. |
| **Không gây tác động phụ nguy hiểm** | Dùng database, queue, secret và endpoint **test/sandbox**; tránh training gửi email, thanh toán hay ghi dữ liệu production. |
| **Giữ nguyên đường chạy** | Dùng cùng packaging/runtime options phù hợp, không đưa `test-classpath`, debugger hoặc agent không có ở production vào quy trình ghi cache. |
| **Có điểm kết thúc training** | Training là một lần **chạy ứng dụng**; service sống mãi sẽ không tự tạo cache khi không được yêu cầu kết thúc. Dùng cơ chế shutdown an toàn hoặc điều phối bên ngoài. |
| **Bảo mật cache** | Bảo vệ `.aot` như artifact build đáng tin cậy; cân nhắc dữ liệu/heap objects có thể được lưu, không training bằng bí mật thật nếu không cần thiết. |
| **Quan sát được hiệu quả** | Thu log AOT, số class đã được cache/được load bổ sung khi có thể, và đo startup trước/sau bằng metric nghiệp vụ. |

### Training service chạy dài

Một web server không tự thoát khi hết một request. Với `-XX:AOTCacheOutput=...`, cache chỉ được assembly sau khi training phase đi tới bước kết thúc/được điều phối. Không nên mặc định “gửi một HTTP request xong thì app.aot đã có”.

Gợi ý trình tự có kiểm soát:

1. Khởi động **phiên training** của service với AOT options trên cùng loại deployment.
2. Chờ service **ready**, gửi các request đại diện (gồm đường nóng và cấu hình có liên quan).
3. Gửi tín hiệu **shutdown có kiểm soát** cho service, đợi quá trình training + assembly kết thúc.
4. Kiểm tra exit code, log và tồn tại của `app.aot`; chỉ sau đó đóng gói cache cho production.

JDK 25+ còn có `jdk.management.HotSpotAOTCacheMXBean.endRecording()` cho trường hợp muốn dừng recording theo một điểm điều khiển, nhưng **không cần** thêm API quản lý vào business logic chỉ để dùng JEP 483. Tác động của việc đưa logic training riêng vào code có thể làm lệch workload so với production; nếu dùng, hãy đánh giá thật kỹ hoặc ưu tiên hệ thống điều phối bên ngoài.

### Chi phí của one-step assembly

Trên JDK 25+, lệnh `AOTCacheOutput` có thể tạo **JVM process thứ hai** trong giai đoạn assembly. Máy build với heap lớn có thể cần nhiều bộ nhớ tạm thời hơn một phiên production; bộ nhớ khả dụng, giới hạn container và `-Xms/-Xmx` phải được tính đến. Nếu one-step gây áp lực tài nguyên, hãy **tách record và create** như mục 6 để assembly chạy trên máy đủ CPU/RAM.

## 10. Đo hiệu năng đúng: cold start quan trọng hơn một lần chạy

**AOT cache là tối ưu hiệu năng, không phải thay đổi semantics ứng dụng.** Bắt đầu bằng ba kịch bản, cố định cùng `app.jar`, JDK, phần cứng và tham số chạy:

| Kịch bản | Ví dụ | Ý nghĩa |
|---|---|---|
| **Không dùng AOT cache** | `java -XX:AOTMode=off -jar app.jar` | Baseline tắt AOT, nhưng có thể khác chế độ mặc định có JDK CDS; phải ghi lại cấu hình. |
| **Mặc định, không có cache ứng dụng riêng** | `java -XX:AOTMode=auto -jar app.jar` | Cho thấy hành vi JVM/JDK khi không cung cấp `app.aot`. |
| **Có cache ứng dụng** | `java -XX:AOTMode=auto -XX:AOTCache=app.aot -jar app.jar` | Kết quả muốn so sánh; xác minh cache thật sự nạp bằng `-Xlog:aot`. |

Đo nhiều lần ở mỗi kịch bản; dùng cả **warm filesystem** và **cold filesystem/container** nếu workload startup thực tế yêu cầu. Khi đánh giá service, metric giá trị hơn thời gian in một dòng là:

- **Time to ready:** từ lúc process/container khởi động đến khi readiness probe trả thành công.
- **Time to first successful request** và **p50/p95** độ trễ những request đầu.
- **CPU time khi khởi động**, **RSS/heap footprint** và số thread.
- **Thời gian warm-up JIT** và throughput ở phút đầu; AOT Method Profiling của JDK 25 có thể làm ảnh hưởng tới phần này, nên không gán mọi cải thiện về riêng JEP 483.
- **Thời gian, dung lượng và tài nguyên tạo cache** trong pipeline build.

Tham khảo nhanh cách đo thủ công một invocation:

**Bash (Linux/macOS):**

```bash
/usr/bin/time -p java -XX:AOTMode=auto -jar app.jar
/usr/bin/time -p java -XX:AOTMode=auto -XX:AOTCache=app.aot -jar app.jar
```

**PowerShell (Windows):**

```powershell
Measure-Command { java -XX:AOTMode=auto -jar app.jar | Out-Null }
Measure-Command { java -XX:AOTMode=auto -XX:AOTCache=app.aot -jar app.jar | Out-Null }
```

Đây **chỉ là ví dụ đo nhanh**, **không** phải benchmark đủ độ tin cậy để kết luận. Chạy lặp, thống kê trung vị/độ phân tán, kiểm soát file-system cache, JIT warm-up và chi phí shell. Với service, đo qua readiness và load generator sẽ phản ánh nghiệp vụ tốt hơn.

## 11. Chẩn đoán lỗi và kiểm thử triển khai

| Dấu hiệu | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Không thấy `app.aot` sau lệnh training | Ứng dụng chưa kết thúc; assembly chưa chạy/không đủ tài nguyên; sai đường dẫn; exit code lỗi. | Kiểm tra log, tiến trình còn sống, quyền ghi và hoàn thành của bước assembly. |
| Lệnh với `-XX:AOTCache` vẫn chạy nhưng không tăng tốc | Chế độ `auto` đã fallback; cache ít class hữu ích; workload khác hoặc ứng dụng quá nhỏ. | Bật `-Xlog:aot`, kiểm tra tính hợp lệ và đo nhiều lần. |
| `AOTMode=required` không khởi động | Cache không tồn tại hoặc không tương thích với runtime/flags. | Dùng `auto` để phục vụ, xác định nguyên nhân bằng log và tạo lại cache. |
| `Unrecognized VM option 'AOTCacheOutput'` | Đang chạy bằng JDK cũ hơn mức hỗ trợ tiện ích one-step, ví dụ JDK 24. | Kiểm tra `java -version`; dùng JDK 25+ hoặc workflow `record/create` của JDK 24. |
| Cache bị từ chối sau nâng Java hoặc dependency | JDK/app/classpath/JAR không còn khớp. | **Tạo lại cache** trên artifact và nền tảng mới. |
| Có agent/monitoring khiến cache không nạp | JVMTI class-file load hook hoặc option runtime thay đổi class. | Kiểm thử agent configuration, xem log AOT, cân nhắc fallback. |
| Startup giảm nhưng throughput hoặc RSS xấu đi | Hiệu quả khác nhau theo workload, kích thước cache và I/O/GC. | Đánh giá tổng thể, không chỉ một metric; tắt AOT nếu lợi ích không bù chi phí. |
| Training đã nạp class mà production không dùng | Workload training không đại diện, cache có thể phình. | Giảm dependency test và mô phỏng đúng đường chạy production. |

### Checklist trước khi phát hành

1. **Đồng nhất artifact**: xác minh checksum/digest của JAR, JDK build và kiến trúc nền tảng; tạo cache gắn với release tương ứng.
2. **Nội dung training**: không có dữ liệu thật nhạy cảm, giao dịch ngoài ý muốn, agent không tương thích hoặc đường xử lý giả xa thực tế.
3. **Cache hữu hiệu**: tệp `.aot` đã xuất hiện, log `-Xlog:aot` xác nhận HotSpot sử dụng nó trên runtime đích.
4. **Tính đúng**: response, error handling, module loading, reflection và dynamic class loading giống khi chạy không dùng cache.
5. **Rollback**: lệnh production có thể chuyển về `AOTMode=auto` (fallback) hoặc `AOTMode=off` nếu cache không hợp lệ, không buộc dừng ứng dụng.
6. **Đo hiệu năng**: đủ lần chạy và đúng load; lưu cả startup/ready, CPU, memory, throughput và overhead tạo cache.
7. **Quyền truy cập**: cache và JAR do pipeline đáng tin cậy cung cấp; không cho tác nhân không có quyền ghi đè AOT artifacts trên máy production.

## 12. Câu hỏi và bài tập

1. **JEP 483** chuyển phần việc nào từ lúc khởi chạy ứng dụng sang trước lúc khởi chạy? Giải thích vì sao `.aot` không phải native executable.
2. Vẽ lại ba giai đoạn `record → create → production` và xác định ý nghĩa của `.aotconfig` so với `.aot`.
3. Trên JDK 25, vì sao chỉ cần `-XX:AOTCacheOutput=app.aot` cho training/assembly một bước, trong khi trên JDK 24 thường cần hai lệnh tách riêng?
4. Nếu cùng một service dùng JDK 25 khi build cache nhưng chạy bằng JDK 27, có nên dùng lại cache đó? Cần thay đổi pipeline như thế nào?
5. Phân biệt `-XX:AOTMode=auto` và `-XX:AOTMode=required` trong JDK 27 khi cache bị từ chối. Vì sao default production nên chọn chế độ cho phép fallback?
6. Nếu một framework chỉ khởi tạo một tính năng khi nhận request đầu tiên, cần thay đổi workload training thế nào để cache có lợi cho cold start của tính năng đó?
7. Tại sao `java -Xlog:aot ...` giúp xác nhận cache đã nạp nhưng **không đủ** để chứng minh startup đã nhanh hơn có ý nghĩa thống kê?
8. Nếu bật Java agent đo tracing trong production nhưng training không bật agent đó, những điều kiện nào có thể làm cache không tương thích?
9. Trong ứng dụng có container memory limit nhỏ, khi nào nên tách giai đoạn `record` và `create` thay vì dùng one-step `AOTCacheOutput`?
10. Tại sao JEP 515 về AOT Method Profiling (JDK 25) không phải “tính năng đúng như JEP 483 nhưng thêm cờ preview”? Phân biệt nội dung tối ưu của hai JEP.

## 13. Tài liệu chính thức

- [OpenJDK — JEP 483: Ahead-of-Time Class Loading & Linking](https://openjdk.org/jeps/483): mục tiêu, kiến trúc và phạm vi tối ưu chính thức từ Java 24.
- [Oracle — Significant Changes in JDK 24](https://docs.oracle.com/en/java/javase/25/migrate/significant-changes-jdk-24.html): xác nhận JEP 483 thuộc nhóm performance/runtime improvements trong JDK 24.
- [Oracle — `java` launcher, JDK 24](https://docs.oracle.com/en/java/javase/24/docs/specs/man/java.html): cách dùng `AOTMode=record/create` và `AOTConfiguration` ở phiên bản ban đầu.
- [OpenJDK — JEP 514: Ahead-of-Time Command-Line Ergonomics](https://openjdk.org/jeps/514): cơ chế một lệnh tạo cache từ JDK 25.
- [Oracle — `java` launcher, JDK 25](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): `AOTCacheOutput`, `AOTCache`, `AOTMode`, `AOTClassLinking` và vấn đề tương thích.
- [Oracle — `java` launcher, JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html): hành vi hiện hành của `auto`/`required`, cách kiểm tra `-Xlog:aot` và ràng buộc tương thích.
- [Oracle — Significant Changes in JDK 25](https://docs.oracle.com/en/java/javase/25/migrate/significant-changes-jdk-25.html): JEP 514 và [JEP 515: Ahead-of-Time Method Profiling](https://openjdk.org/jeps/515), công việc bổ sung cho startup/warm-up.
- [Oracle — Significant Changes in JDK 26](https://docs.oracle.com/en/java/javase/26/migrate/significant-changes-jdk-26-release.html): [JEP 516: Ahead-of-Time Object Caching with Any GC](https://openjdk.org/jeps/516), khả năng dùng AOT cache với nhiều garbage collectors.
- [Oracle — `HotSpotAOTCacheMXBean`, JDK 27](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.management/jdk/management/HotSpotAOTCacheMXBean.html): tùy chọn quản lý kết thúc recording; không bắt buộc khi dùng AOT cache.
- [Spring Framework — JVM AOT Cache](https://docs.spring.io/spring-framework/reference/integration/aot-cache.html): lưu ý thực tế về executable JAR/unpacked archive và tích hợp với framework.

**Ghi nhớ:** **JEP 483 chuyển trước một phần chi phí nạp và liên kết class**, nhờ AOT cache dựa trên training run; ứng dụng vẫn chạy trên HotSpot, không biến thành native executable. Trên **JDK 25+**, dùng `AOTCacheOutput` để tạo cache thuận tiện và `AOTCache` để chạy lại; **JDK 27** khuyến nghị `AOTMode=auto` cho fallback và `required` để kiểm tra fail-fast khi cần. Cache phải phù hợp **ứng dụng, JDK, OS/CPU và JVM options**; luôn xác minh bằng log, kiểm thử tính đúng và đo startup trên workload thực tế trước khi phát hành.
