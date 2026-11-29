# Mở khóa tùy chọn experimental bằng `-XX:+UnlockExperimentalVMOptions`

> **Module:** `JAVA_VERSION_JAVA24` · **Chương:** Cờ tính năng và tương thích
> **Mục tiêu:** hiểu vai trò của `-XX:+UnlockExperimentalVMOptions` trong HotSpot JVM; biết bật, kiểm tra, đánh giá và gỡ một tùy chọn experimental trên **JDK 24**; phân biệt cờ JVM với tính năng preview, incubator và API chuẩn. Khi đem kiến thức này sang JDK mới hơn, luôn kiểm tra trạng thái thực tế của cờ theo phiên bản.

Java 24 có các thay đổi đáng chú ý như Stream Gatherers, Class-File API, cải tiến virtual threads, AOT class loading/linking và thuật toán mật mã hậu lượng tử. Các thay đổi đó **không đồng loạt thuộc nhóm experimental**. Trong Java 24, một ví dụ đúng nghĩa của tùy chọn JVM experimental là **Compact Object Headers (JEP 450)**. Tùy chọn `-XX:+UnlockExperimentalVMOptions` cho phép HotSpot chấp nhận những cờ đã được phân loại experimental, nhưng **không tự bật tất cả các tính năng experimental**.

Phạm vi hướng dẫn là HotSpot trên JDK 24; các JVM khác có thể không nhận cùng tập cờ `-XX`. Theo nguyên tắc chỉ sử dụng kiến thức còn phù hợp hiện nay, bài học phân biệt rõ cú pháp vẫn dùng được với trạng thái *cụ thể của một bản JDK*. Chẳng hạn Compact Object Headers đã chuyển từ experimental ở JDK 24 sang product ở JDK 25 và được bật mặc định ở JDK 27. Không nên sao chép nguyên cấu hình JDK 24 sang môi trường hiện tại.

## 1. Hiểu ba tầng: cờ mở khóa, cờ tính năng và hành vi của ứng dụng

Trong cú pháp HotSpot, `-XX` mở đầu nhóm tùy chọn JVM nâng cao. Với tùy chọn kiểu boolean:

- `-XX:+TenCo`: yêu cầu bật (`true`) một cờ.
- `-XX:-TenCo`: yêu cầu tắt (`false`) một cờ.
- `-XX:TenCo=GiaTri`: đặt giá trị cho một cờ nhận tham số; cú pháp chính xác tùy cờ.

Riêng `-XX:+UnlockExperimentalVMOptions` là **cờ mở khóa**. Nó chỉ cho phép cấu hình những cờ thuộc nhóm experimental; muốn sử dụng một tính năng cụ thể phải có cờ tương ứng.

```text
Dòng lệnh khởi động JVM (HotSpot)
                |
                v
-XX:+UnlockExperimentalVMOptions
   cho phép chỉ định cờ experimental
                |
                v
-XX:+<TenCoExperimentalCuThe>
   yêu cầu bật đúng tính năng đã chọn
                |
                v
JVM khởi tạo cấu hình → kiểm tra hỗ trợ → khởi chạy ứng dụng
```

`<TenCoExperimentalCuThe>` ở sơ đồ là ký hiệu giải thích, **không phải tên cờ thực tế**. Việc cho phép chỉ định cờ không đồng nghĩa mọi máy, mọi kiến trúc hay mọi bản JDK đều hỗ trợ tính năng đó.

| Thành phần | Tác dụng | Điều không thể suy ra |
| --- | --- | --- |
| `-XX:+UnlockExperimentalVMOptions` | Mở quyền **khai báo** các cờ HotSpot experimental | Không bật tự động mọi cờ experimental |
| `-XX:+UseCompactObjectHeaders` trên **JDK 24** | Yêu cầu bật Compact Object Headers | Không chạy được nếu chưa mở khóa và nếu nền tảng không đáp ứng điều kiện |
| `java --version` | Xác nhận bản Java đang được gọi | Không cho biết toàn bộ cấu hình cờ của JVM trong ứng dụng khác |
| `-XX:+PrintFlagsFinal` | In các cờ cùng giá trị được JVM chốt ở thời điểm khởi động | Không chứng minh ứng dụng đã đạt mục tiêu hiệu năng hoặc tương thích |

**Ý nghĩa đối với dự án:** Đây là cấu hình của **process JVM tại lúc khởi động**, không phải API trong mã nguồn Java và không phải công tắc bật ở thời điểm đang xử lý một request. Mỗi process Java (ứng dụng, chương trình test chạy fork, công cụ build) có bộ tùy chọn khởi động riêng.

## 2. Cú pháp thực tế: luôn khai báo cờ trước điểm vào ứng dụng

Thử với JDK 24 đã cài và xác nhận phiên bản:

```bash
java --version
```

Nếu muốn chỉ kiểm tra cấu hình mà không cần mã nguồn hay file JAR, dùng `-version`:

```bash
# Trên HotSpot JDK 24: mở khóa nhưng chưa bật tính năng cụ thể.
java -XX:+UnlockExperimentalVMOptions -version

# Trên HotSpot JDK 24: bật Compact Object Headers.
java -XX:+UnlockExperimentalVMOptions -XX:+UseCompactObjectHeaders -version
```

Đối với ứng dụng đóng gói sẵn:

```bash
java -XX:+UnlockExperimentalVMOptions -XX:+UseCompactObjectHeaders -jar app.jar
```

**Thứ tự quan trọng:** hãy đặt cờ mở khóa **trước** cờ experimental; cả hai phải nằm **trước** `-jar app.jar` hoặc tên lớp `main`. Nếu đặt `-XX:+UseCompactObjectHeaders` sau tên JAR, đó thường là đối số truyền cho ứng dụng, không phải tùy chọn khởi động JVM.

Trên HotSpot JDK 24, thử chạy:

```bash
java -XX:+UseCompactObjectHeaders -version
```

Khi chưa mở khóa, JVM từ chối tùy chọn vì thuộc loại experimental. Nội dung thông báo cụ thể phụ thuộc bản dựng và nhà cung cấp; dấu hiệu cần nhận diện là JVM báo cờ experimental phải được mở khóa. **Đừng coi lệnh này là phép thử trên JDK 25/26/27**, vì trạng thái cờ đã thay đổi ở các bản đó.

Các lỗi khi nhập tham số có thể xuất hiện trước khi `main()` chạy. Một tùy chọn bị từ chối sẽ làm quá trình khởi động thất bại; cần xử lý bằng cách kiểm tra phiên bản, cú pháp và trạng thái cờ, thay vì bỏ qua lỗi.

## 3. Ví dụ JDK 24: Compact Object Headers

### 3.1. Vì sao tính năng này đáng thử nghiệm?

Mỗi đối tượng Java có phần *object header* chứa thông tin cần cho JVM, ví dụ trạng thái đồng bộ hóa hoặc thông tin kiểu. Trong triển khai HotSpot 64-bit thông dụng trước thay đổi, header chiếm khoảng 12–16 byte tùy cấu hình. **JEP 450** cho phép thử layout header 8 byte, với mục tiêu giảm bộ nhớ heap của ứng dụng có rất nhiều đối tượng nhỏ.

Đây là tối ưu **bố trí đối tượng trong bộ nhớ**, không phải cơ chế nén dữ liệu của chương trình, không thay thế garbage collector và cũng không bắt buộc phải sửa các class Java.

```text
Ví dụ minh họa tổng quát (không theo tỉ lệ)

Header thường:       [          header 12/16 byte          ][dữ liệu][padding]
Header gọn (JDK 24): [      header 8 byte       ][dữ liệu][padding]
```

Lợi ích thực tế phụ thuộc đặc điểm heap, kích thước đối tượng, căn chỉnh bộ nhớ, kiến trúc và workload. Không được lấy chênh lệch vài byte trong sơ đồ để suy ra phần trăm giảm heap hoặc tăng throughput cố định.

### 3.2. Bật trên HotSpot JDK 24

```bash
# Baseline: mặc định của JDK 24, không bật Compact Object Headers.
java -jar app.jar

# Thử nghiệm JDK 24: mở khóa và bật đúng tính năng.
java -XX:+UnlockExperimentalVMOptions -XX:+UseCompactObjectHeaders -jar app.jar
```

Để quan sát thay vì chạy ứng dụng, có thể đổi `-jar app.jar` thành `-version`. Để đo tác động, chạy hai cấu hình với cùng JDK, cùng workload và cùng giới hạn tài nguyên. Nếu sử dụng CDS hoặc AOT cùng layout này, cần kiểm tra các điều kiện tương thích archive của **JDK 24**; không mặc định một archive được dùng lại cho hai layout khác nhau.

**Những trường hợp cần kiểm thử kỹ:** thư viện/agent/JNI/native code tương tác sâu với layout đối tượng, hệ thống có giới hạn heap chặt, ứng dụng nhạy cảm với độ trễ GC và môi trường chạy ở nhiều kiến trúc. Bản thân việc JVM chấp nhận cờ **không phải** bằng chứng hệ thống đã tương thích.

### 3.3. Trạng thái tính năng thay đổi theo JDK

| Phiên bản | Trạng thái Compact Object Headers | Cách hiểu đúng |
| --- | --- | --- |
| **JDK 24** | **Experimental** — JEP 450; mặc định tắt | Muốn bật trên HotSpot: `-XX:+UnlockExperimentalVMOptions -XX:+UseCompactObjectHeaders` |
| **JDK 25–26** | **Product option** — JEP 519; chưa bật mặc định | Có thể dùng `-XX:+UseCompactObjectHeaders` trực tiếp, không cần cờ mở khóa experimental |
| **JDK 27** | **Product option, bật mặc định** | Thường không cần chỉ định cờ bật; `-XX:-UseCompactObjectHeaders` vẫn có thể dùng để tắt nhưng đã có kế hoạch ngừng hỗ trợ sau này |

Bảng trên phản ánh tài liệu phát hành đến **tháng 11/2026**. Nếu nâng cấp tiếp, hãy kiểm tra release notes và `java --version` của runtime thực tế thay vì giả định trạng thái từ JDK 24 vẫn giữ nguyên. Một cờ có thể chuyển từ *experimental* sang *product*, đổi mặc định, thành *obsolete* hoặc bị xóa.

## 4. Kiểm tra cờ mà JVM thực sự hỗ trợ

### 4.1. Xác nhận JDK, nhà cung cấp và HotSpot

```bash
java --version
java -XshowSettings:properties -version
```

Trong kết quả, kiểm tra các thông tin như `java.version`, `java.vendor`, `java.vm.name` và đường dẫn Java đang dùng. Nhiều môi trường có đồng thời nhiều JDK; terminal, IDE, CI, container hoặc runtime embedded có thể chạy các bản khác nhau.

### 4.2. In trạng thái flags tại thời điểm khởi động

```bash
# Trên JDK 24: liệt kê giá trị các HotSpot flags sau khi mở khóa.
java -XX:+UnlockExperimentalVMOptions -XX:+PrintFlagsFinal -version

# Trên JDK 24: so sánh sau khi yêu cầu bật tính năng.
java -XX:+UnlockExperimentalVMOptions -XX:+UseCompactObjectHeaders -XX:+PrintFlagsFinal -version
```

Kết quả rất dài; khi thao tác trên Linux/macOS, lọc riêng tên cờ:

```bash
java -XX:+UnlockExperimentalVMOptions -XX:+PrintFlagsFinal -version | grep UseCompactObjectHeaders
```

Với PowerShell trên Windows:

```powershell
java -XX:+UnlockExperimentalVMOptions -XX:+PrintFlagsFinal -version | Select-String "UseCompactObjectHeaders"
```

Trên JDK 24, hãy tìm dòng `UseCompactObjectHeaders`: trạng thái kiểu `{experimental}`, giá trị bật/tắt và nguồn gốc giá trị (ví dụ mặc định hay lệnh người dùng). Cách định dạng cột/ký hiệu `=` hoặc `:=` có thể khác tùy bản dựng; đọc **giá trị thực tế** quan trọng hơn ghi nhớ nguyên một mẫu kết quả.

Nếu không tìm thấy cờ, **đừng tự giả định** nó là experimental cần mở khóa. Nó có thể chưa tồn tại, đã đổi tên, bị xóa hoặc chỉ được hỗ trợ bởi một bản dựng JVM khác. Kiểm tra tài liệu của JDK đang chạy trước khi thử thêm tùy chọn.

### 4.3. Kiểm tra process ứng dụng thay vì chỉ lệnh thử

Lệnh `java -version` xác nhận một invocation nhưng không thể chứng minh process ứng dụng đã khởi chạy với cùng flag. Trên một process HotSpot đang hoạt động, có thể xem cấu hình bằng công cụ JDK tương ứng:

```bash
jcmd <PID> VM.command_line
jcmd <PID> VM.flags
```

Thay `<PID>` bằng ID process thực tế; góc ngoặc chỉ là placeholder. Các lệnh này yêu cầu quyền truy cập process thích hợp và JVM có hỗ trợ lệnh chẩn đoán. Giá trị ở `VM.flags` có thể chỉ hiển thị một tập con cờ; nếu cần toàn bộ các flag cuối cùng, dùng `-XX:+PrintFlagsFinal` ở lúc khởi động hoặc chức năng diagnostic tương ứng của JDK.

## 5. Phân biệt experimental HotSpot với các cơ chế khác của Java 24

Đây là lỗi phổ biến nhất khi học tính năng mới: **không phải mọi JEP được công bố ở JDK 24 đều cần `UnlockExperimentalVMOptions`**.

| Nhóm cơ chế | Cách bật/sử dụng | Ví dụ tại **JDK 24** |
| --- | --- | --- |
| **Experimental VM flag** | `-XX:+UnlockExperimentalVMOptions` rồi chỉ định cờ experimental mong muốn | Compact Object Headers — JEP 450 |
| **Diagnostic VM flag** | `-XX:+UnlockDiagnosticVMOptions` rồi chỉ định cờ diagnostic tương ứng | Tùy chọn chẩn đoán chuyên sâu của HotSpot |
| **Preview language/API** | `--enable-preview` lúc biên dịch/chạy khi tính năng yêu cầu; với `javac` dùng `--release` cùng phiên bản hiện hành | Scoped Values (JEP 487), Structured Concurrency (JEP 499) ở trạng thái preview trong JDK 24 |
| **Incubator API/module** | Thêm module phù hợp với `--add-modules`, cùng cấu hình biên dịch khi cần | Vector API (JEP 489) qua `jdk.incubator.vector` |
| **API/tính năng đã chuẩn** | Dùng API hoặc cấu hình product thông thường, không cần mở khóa experimental | Stream Gatherers (JEP 485), Class-File API (JEP 484), thay đổi cách virtual threads tương tác `synchronized` (JEP 491) |
| **Khả năng chuẩn có công đoạn cấu hình riêng** | Làm theo quy trình/cờ được tài liệu chính thức mô tả cho chính JDK đó | AOT class loading/linking (JEP 483); ML-KEM (JEP 496) và ML-DSA (JEP 497) thông qua API/provider phù hợp |

Ví dụ với một **tính năng preview thực sự** trong JDK 24, quy trình về mặt cú pháp là:

```bash
javac --enable-preview --release 24 Example.java
java --enable-preview Example
```

Phải dùng JDK 24 cho ví dụ trên, và `Example.java` cần thật sự sử dụng tính năng preview để việc bật preview có ý nghĩa. Ngược lại, Stream Gatherers và Class-File API đã **chuẩn hóa tại JDK 24**: không cần `--enable-preview`, `--add-modules` hay `-XX:+UnlockExperimentalVMOptions` chỉ để sử dụng hai API này.

Một nguyên tắc thực tế: **đọc trạng thái JEP và trang hướng dẫn của phiên bản JDK đích**, sau đó mới chọn cờ. Không dùng `--enable-preview`, `--add-modules` và `-XX:+UnlockExperimentalVMOptions` thay thế lẫn nhau.

## 6. Thử nghiệm có kiểm soát và khả năng quay lại baseline

Vì experimental là cơ chế chưa có cam kết ổn định như product, cách sử dụng hiệu quả nhất là **thử nghiệm để thu thập bằng chứng**, sau đó quyết định có áp dụng vào bản JDK đang vận hành hay không.

### Bước 1: Xác định lý do sử dụng

Với Compact Object Headers, giả thuyết có thể là: “Ứng dụng giữ rất nhiều đối tượng nhỏ; layout header gọn giúp giảm peak heap, số lần GC hoặc RSS.” Ghi rõ chỉ số thành công, ví dụ heap live set, RSS, throughput, p95/p99 latency, startup, CPU và GC pauses. Không gán một tỷ lệ cải thiện cố định trước khi đo.

### Bước 2: Tạo baseline tái lập

Chạy hệ thống không có cờ experimental; ghi chính xác bản JDK, vendor, OS, kiến trúc, container limit, `-Xms`/`-Xmx`, GC, phiên bản dependency và workload. Trong môi trường kiểm thử, có thể bổ sung unified logging phù hợp:

```bash
java -Xlog:gc=info -jar app.jar
```

### Bước 3: Thử cấu hình experimental trên cùng JDK 24

```bash
java -XX:+UnlockExperimentalVMOptions -XX:+UseCompactObjectHeaders -Xlog:gc=info -jar app.jar
```

Cùng mức tài nguyên và tải đầu vào, chạy đủ số lần để tránh kết luận từ một lần đo nhiễu. Ngoài GC log, dùng JFR, profiler, hệ thống quan sát và test chức năng khi thích hợp. Nếu workload có warmup dài, đo riêng giai đoạn startup và trạng thái ổn định.

### Bước 4: Kiểm thử tương thích trước khi cân nhắc dùng rộng hơn

Đặc biệt kiểm tra serialization, JNI/native, các Java agent, instrumentation, memory-sensitive tooling, checkpoint/startup archives và khả năng phục hồi khi process bị khởi động lại. So sánh dữ liệu với baseline, ghi rõ các sai khác. Kiểm thử chức năng đạt không có nghĩa là cấu hình đã cho lợi ích hiệu năng.

### Bước 5: Có cấu hình quay lại và đánh giá lại khi nâng JDK

Một cách quay lại baseline trên JDK 24 là **gỡ** `-XX:+UseCompactObjectHeaders` khỏi lệnh khởi động (và gỡ cả unlock nếu không còn tính năng experimental khác). Tổ chức nên cô lập cấu hình theo phiên bản, có thể thử nghiệm theo từng nhóm phiên bản JDK trong CI/staging, không đưa hai cờ vào biến môi trường dùng chung một cách vô điều kiện.

Khi chuyển sang JDK 25, 26, 27 hoặc mới hơn, xét lại mặc định và ý nghĩa flag thay vì đơn thuần giữ nguyên flags cũ. Riêng JDK 27 đã bật Compact Object Headers theo mặc định, vì thế lợi ích hoặc tác dụng của thao tác “bật” sẽ không giống JDK 24.

## 7. Những lỗi thường gặp và cách phân tích

| Triệu chứng | Khả năng cần kiểm tra | Cách xử lý phù hợp |
| --- | --- | --- |
| JVM báo một flag thuộc loại experimental, cần unlock | Thiếu `-XX:+UnlockExperimentalVMOptions` khi dùng flag experimental trên JDK tương ứng | Chỉ bổ sung unlock nếu thực sự đang thử tính năng đó và bản JDK hỗ trợ |
| `Unrecognized VM option` | Sai tên, sai JDK, sai JVM vendor, cờ đã bị đổi tên/xóa | Xem `java --version`, release notes, `PrintFlagsFinal` và thông báo lỗi đầy đủ |
| Ứng dụng khởi chạy nhưng không thấy tác động | Chỉ mở khóa mà chưa bật cờ tính năng; cờ nằm sau `-jar`; hoặc hiệu quả nhỏ | Kiểm tra command line của process, giá trị cuối cùng và số liệu đo |
| Chạy được ở máy dev nhưng lỗi ở CI/container | JDK/vendor/kiến trúc/cấu hình khởi động khác nhau | Ghim runtime cần thử, kiểm tra image và lệnh khởi động thật |
| Một flag “experimental” cũ không cần unlock trên bản mới | Flag đã được nâng thành product | Bỏ unlock không cần thiết, đối chiếu trạng thái mới và đo lại |
| Có `--enable-preview` mà vẫn không nhận cờ HotSpot experimental | Preview và experimental JVM là hai cơ chế độc lập | Chọn cờ đúng loại, không thử bật cả hai đại trà |
| Cấu hình mất tác dụng trong test | Process test fork có JVM arguments riêng | Truyền cờ vào đúng JVM chạy test và xác minh process đó |

**Lưu ý quan trọng về phạm vi:** `-XX:+UnlockExperimentalVMOptions` không phải là cơ chế “bỏ qua mọi kiểm tra bảo mật JVM”. Nó chỉ mở quyền khai báo một nhóm cờ của HotSpot. Ngược lại, việc bật một flag cụ thể có thể đổi hành vi runtime hoặc ảnh hưởng hiệu năng/tương thích và cần được kiểm chứng theo đúng workload.

## 8. Bài thực hành ngắn

Bài thực hành này giả định **HotSpot JDK 24**. Nếu đang dùng JDK 25 hoặc mới hơn, trước tiên đọc bảng thay đổi phiên bản ở mục 3.3; đừng dùng kết quả đó để kết luận hành vi của JDK 24.

1. Chạy `java --version` và lưu lại version/vendor/VM. Giải thích vì sao JDK trên máy phát triển chưa chắc là JDK trong container.
2. Chạy `java -XX:+UseCompactObjectHeaders -version`. Giải thích vì sao việc JVM từ chối cờ khi chưa unlock là đúng trên JDK 24.
3. Chạy `java -XX:+UnlockExperimentalVMOptions -version` rồi `java -XX:+UnlockExperimentalVMOptions -XX:+UseCompactObjectHeaders -version`. Nêu sự khác biệt giữa **cho phép đặt flag** và **bật flag**.
4. Dùng `-XX:+PrintFlagsFinal` để tìm `UseCompactObjectHeaders` và quan sát giá trị khi tắt/bật. Mô tả cách kiểm tra tương tự trên process ứng dụng bằng `jcmd`.
5. Thiết kế so sánh baseline và experimental cho ứng dụng giữ nhiều đối tượng nhỏ. Nêu tối thiểu hai chỉ số hiệu năng và hai nhóm kiểm thử tương thích.
6. Nếu chuyển ứng dụng sang JDK 27, giải thích lý do không nên giữ nguyên cặp cờ JDK 24 chỉ vì “trước đây chạy ổn”.

**Câu hỏi tự kiểm tra:**

- Vì sao chỉ thêm `-XX:+UnlockExperimentalVMOptions` không tự làm Compact Object Headers hoạt động trên JDK 24?
- Cờ `-XX:+UnlockDiagnosticVMOptions` khác cờ mở khóa experimental ở điểm nào?
- Vì sao `--enable-preview` không thay thế được `-XX:+UnlockExperimentalVMOptions`?
- Cách xác minh cờ đã áp dụng cho JVM của ứng dụng thực tế là gì?
- Khi lên JDK mới hơn, nên kiểm tra những gì trước khi giữ hoặc bỏ một JVM flag?

## 9. Nguồn tham khảo chính thức

Các tài liệu sau cung cấp cú pháp và trạng thái theo từng release. Khi cần áp dụng trong dự án hôm nay, ưu tiên tài liệu **trùng JDK và vendor thực tế**, kể cả khi một blog cũ nói rằng tính năng “vẫn experimental”.

- [Oracle JDK 24 — `java` command: advanced options](https://docs.oracle.com/en/java/javase/24/docs/specs/man/java.html): cú pháp `-XX`, `UnlockExperimentalVMOptions`, `PrintFlagsFinal`, `--enable-preview`.
- [Oracle — JDK 24 Release Notes](https://www.oracle.com/java/technologies/javase/24-relnote-issues.html): cờ kích hoạt Compact Object Headers experimental và lưu ý về CDS archives trên bản 24.
- [OpenJDK JEP 450 — Compact Object Headers (Experimental)](https://openjdk.org/jeps/450): mục đích kỹ thuật và trạng thái tại JDK 24.
- [Oracle — Significant Changes in JDK 25](https://docs.oracle.com/en/java/javase/25/migrate/significant-changes-jdk-25.html) và [OpenJDK JEP 519 — Compact Object Headers](https://openjdk.org/jeps/519): nâng từ experimental lên product.
- [Oracle — JDK 27 Consolidated Release Notes](https://www.oracle.com/java/technologies/javase/27all-relnotes.html): Compact Object Headers được bật mặc định trong JDK 27.
- [OpenJDK — JDK 24 project/JEP list](https://openjdk.org/projects/jdk/24/): phân loại chính xác những thay đổi chuẩn, preview và incubator trong phiên bản 24.

**Kết quả cần đạt:** có thể dùng `-XX:+UnlockExperimentalVMOptions` đúng phạm vi **khi và chỉ khi** JDK đang chạy cần mở khóa một cờ experimental cụ thể; xác minh được cờ thực sự áp dụng, đo hiệu quả/tương thích và điều chỉnh cấu hình khi trạng thái thay đổi giữa các phiên bản Java.
