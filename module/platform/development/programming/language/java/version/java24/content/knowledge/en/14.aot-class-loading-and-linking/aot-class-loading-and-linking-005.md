# Chạy ứng dụng bằng AOT cache và kiểm tra cache được sử dụng

## 1. Bài toán: từ tạo cache đến xác nhận JVM thật sự dùng cache

Một ứng dụng Java thường phải tải, phân tích, xác minh và liên kết nhiều lớp trong giai đoạn khởi động. Với dịch vụ có thời gian sống ngắn, chức năng serverless hoặc nhiều instance liên tục được triển khai mới, chi phí này có thể chiếm tỷ lệ đáng kể trong **startup time** và **warm-up time**.

**Ahead-of-Time Class Loading & Linking (JEP 483)**, được tích hợp chính thức từ **JDK 24**, cho phép JVM thực hiện trước một số công việc nạp và liên kết lớp bằng một **AOT cache** được tạo từ quá trình chạy thử (*training run*). Khi chạy thực tế, JVM có thể tận dụng những dữ liệu đã chuẩn bị thay vì thực hiện lại toàn bộ công việc tương ứng. Đây là một hướng tối ưu của **Project Leyden** và cơ chế CDS trong HotSpot; **không phải** trình biên dịch toàn bộ ứng dụng thành native executable như GraalVM Native Image.

Chủ đề của bài, thuộc chương **Nạp và liên kết lớp AOT** trong module `JAVA_VERSION_JAVA24`, là một quy trình có thể lặp lại:

1. Đóng gói ứng dụng thành JAR nhất quán.
2. **JDK 24:** chạy training với `-XX:AOTMode=record`, tạo cache với `-XX:AOTMode=create`.
3. Chạy đúng ứng dụng bằng `-XX:AOTCache=...`.
4. **Kiểm tra cache được sử dụng**, chứ không chỉ kiểm tra có file `.aot`.
5. Thử cache thiếu/không tương thích để biết sự khác nhau giữa **fallback** và **fail-fast**.
6. Dùng workflow đơn giản hơn ở JDK 25 LTS và JDK 26–27 khi phát triển hiện nay.

**Điểm quan trọng nhất:** Một ứng dụng chạy thành công với tham số `-XX:AOTCache=app.aot` **không tự chứng minh** JVM đã nạp cache đó. Với `AOTMode=auto`, HotSpot có thể **chạy tiếp mà không sử dụng cache** khi cache không dùng được. Vì vậy phải đọc chẩn đoán JVM, hoặc sử dụng chế độ fail-fast trong quá trình xác minh.

### Trạng thái theo phiên bản (cập nhật ngày 29/11/2026)

| JDK | JEP | Điều còn cần áp dụng |
| --- | --- | --- |
| **24** | [JEP 483](https://openjdk.org/jeps/483) | AOT class loading/linking **final**; tạo cache qua **hai lệnh JVM**: `record` rồi `create`. |
| **25 LTS** | [JEP 514](https://openjdk.org/jeps/514), [JEP 515](https://openjdk.org/jeps/515) | `-XX:AOTCacheOutput=app.aot` cho phép **training và assembly bằng một lệnh người dùng**; cache còn hỗ trợ **method execution profiles** nhằm cải thiện warm-up. |
| **26** | [JEP 516](https://openjdk.org/jeps/516) | Cải tiến lưu trữ đối tượng AOT để dùng được với nhiều garbage collectors, gồm ZGC. |
| **27** | Tiếp tục cơ chế AOT | Dùng `AOTCacheOutput`, `AOTCache`; chẩn đoán bằng `-Xlog:aot` và có **`AOTMode=required`** để xác minh fail-fast. |

**JDK 24 non-LTS** là bối cảnh học JEP 483. Nếu tạo một hệ thống mới, ưu tiên JDK đang được hỗ trợ trong môi trường triển khai, chẳng hạn JDK 25 LTS, và **không sao chép nguyên lệnh cũ vào JDK 27 nếu có cú pháp hiện hành rõ ràng hơn**. Các tùy chọn `-XX:...` là cơ chế của **HotSpot/JDK tương thích**, không phải lời bảo đảm mọi JVM vendor hoặc Java SE implementation có cùng tùy chọn.

## 2. AOT cache lưu gì, và không lưu gì?

Trong **JDK 24**, AOT cache chứa những tạo tác được chuẩn bị trước cho quá trình nạp và liên kết lớp, bao gồm **dữ liệu lớp Java và các đối tượng heap có thể lưu trữ an toàn**. Nó kế thừa ý tưởng chia sẻ dữ liệu lớp (CDS), đồng thời cho phép tối ưu một số bước liên kết trước khi ứng dụng chạy thực tế.

Khi một ứng dụng khởi động:

```mermaid
flowchart LR
    A["app.jar + JDK phù hợp"] --> B["Training: chạy workload đại diện"]
    B --> C["app.aotconfig"]
    C --> D["Assembly: tạo app.aot"]
    D --> E["Deploy app.jar + app.aot"]
    E --> F["Production JVM"]
    F --> G{"Cache hợp lệ?"}
    G -->|"Có"| H["Sử dụng dữ liệu AOT"]
    G -->|"Không + auto"| I["Fallback; ứng dụng vẫn chạy"]
    G -->|"Không + required/on"| J["JVM báo lỗi và thoát"]
```

Ý nghĩa chính:

- **Training** quan sát đường thực thi của ứng dụng để biết những lớp và tạo tác cần chuẩn bị.
- **Assembly** dựng file cache `.aot` dựa trên dữ liệu ghi nhận.
- **Production** tải cache phù hợp để giảm một phần chi phí khởi động; JIT, GC, class loading và các công việc runtime khác **vẫn tồn tại**.
- **Không phải snapshot RAM của tiến trình** để phục hồi toàn bộ trạng thái như một điểm checkpoint. Session người dùng, giao dịch, kết nối mạng và trạng thái request không tự được “đóng băng rồi khôi phục” theo nghĩa đó.
- **Không phải compiler native-image**. Đầu vào vẫn là ứng dụng Java, đầu ra chạy bằng `java` trên JVM phù hợp.
- **Không cam kết cải thiện một tỷ lệ cố định**. Startup phụ thuộc CPU, classpath, I/O, framework, workload training, cấu hình JVM và chính ứng dụng.

Từ JDK 25, AOT còn lưu **method execution profiles** qua JEP 515 để hỗ trợ JIT tối ưu sớm hơn. Đừng diễn giải điều này thành “JDK 24 đã biên dịch toàn bộ mã máy trước” hay “JDK 27 không cần JIT”; đó là những mô tả không chính xác.

## 3. Chuẩn bị ứng dụng JAR có thể tái hiện

Ta xây một chương trình Java nhỏ để có **đầu ra xác định**. Hãy coi những lệnh bên dưới là hướng dẫn thực hành ở **một thư mục demo riêng**; worker tạo bài học này không tạo thêm file nguồn Java ngoài hai tệp Markdown/YAML được giao.

Lưu nội dung sau thành **`AotStartupDemo.java`** trong môi trường thực hành:

```java
import java.util.List;

public final class AotStartupDemo {

    record Item(String name, int unitPriceCents, int quantity) {}

    static final class PricingService {
        int totalWithDiscount(List<Item> items) {
            int subtotal = items.stream()
                    .mapToInt(item ->
                            Math.multiplyExact(
                                    item.unitPriceCents(),
                                    item.quantity()))
                    .sum();

            // Giảm giá 10% theo quy tắc số nguyên của ví dụ.
            return subtotal - subtotal / 10;
        }
    }

    public static void main(String[] args) {
        List<Item> items = List.of(
                new Item("book", 1_200, 2),
                new Item("pen", 300, 4));

        int amount = new PricingService().totalWithDiscount(items);
        System.out.println("Invoice total (cents) = " + amount);
    }
}
```

Giải thích phép tính: `2 × 1200 + 4 × 300 = 3600` cents; giảm 10% còn **3240** cents. Mọi lần chạy thành công cần in:

```text
Invoice total (cents) = 3240
```

Đây chỉ là ví dụ tính toán số học có tải lớp, record, lambda, stream và một lớp service. Vì ứng dụng rất nhỏ, **có thể không đo được cải thiện startup đáng kể**. Khi đánh giá hệ thống thật, dùng ứng dụng và workload tương ứng, không dựa vào ví dụ này để khẳng định tốc độ.

### 3.1. Biên dịch và đóng gói

Dùng **chính JDK sẽ tạo/chạy cache** (ví dụ JDK 24 cho workflow JEP 483):

```bash
java -version
javac -version
javac --release 24 -d classes AotStartupDemo.java
jar --create --file app.jar --main-class AotStartupDemo -C classes .
java -jar app.jar
```

Nếu thực hành trên JDK 25/26/27, có thể vẫn dùng `javac --release 24` để giới hạn ngôn ngữ/bytecode và API ở baseline JDK 24 cho chương trình demo; **điều đó không cho phép tái sử dụng AOT cache giữa các JDK**.

Chọn **JAR thay vì class directory** để tránh một số hạn chế/khác biệt của AOT/CDS khi đường dẫn lớp chứa thư mục chưa đóng gói. Với ứng dụng có nhiều dependency, phải bảo đảm chúng được đóng gói và đưa vào classpath theo cấu trúc tương thích với AOT.

### 3.2. Giữ đầu vào chạy ổn định

Cả training, assembly và production cần nhất quán ở những thành phần liên quan:

- `app.jar` phải **đúng phiên bản**, cùng nội dung, tránh build lại JAR giữa các pha.
- Nếu ứng dụng dùng `-cp` gồm nhiều dependency JAR, giữ **cùng classpath và thứ tự**. Tránh wildcard `*` làm thay đổi thứ tự hoặc thành phần lúc triển khai.
- Dùng **JDK release, OS và CPU architecture phù hợp**. Cache không phải file có thể chuyển tùy ý từ JDK 24 sang JDK 25 hoặc từ Linux x64 sang Windows/AArch64.
- Giữ những VM/module/classloader options ảnh hưởng class loading/linking nhất quán; một số Java agents hay JVMTI class-file load hooks có thể làm cache không dùng được.
- Tạo cache trong quy trình build/deploy có thể truy vết: khi JAR hoặc nền tảng thay đổi, phải **tạo lại cache**.

Nhớ rằng **có một file `app.aot` trên đĩa chỉ là tiền đề**, chưa phải bằng chứng JVM đã tải file đó.

## 4. Quy trình chính xác trên **JDK 24**: record → create → production

Trong JEP 483, quy trình đầy đủ có **ba pha** và tương ứng **hai lệnh chuẩn bị cộng một lệnh sản phẩm**.

### 4.1. Pha 1 — Training (`record`)

```bash
java -XX:AOTMode=record -XX:AOTConfiguration=app.aotconfig -jar app.jar
```

Điều gì xảy ra?

1. **Ứng dụng thực sự chạy**: `main` được gọi, output là `Invoice total (cents) = 3240`.
2. HotSpot theo dõi công việc tải/liên kết lớp trong workload training.
3. Khi training kết thúc, thông tin cần cho assembly được ghi vào **`app.aotconfig`**.

**`.aotconfig` chưa phải cache dùng trong production.** Đây là dữ liệu trung gian cho pha sau. Đừng chạy ứng dụng bằng `-XX:AOTCache=app.aotconfig`.

Với server không tự thoát, cần **xây dựng điểm dừng training có kiểm soát** để đạt trạng thái warm-up đại diện, rồi kết thúc một cách sạch sẽ. Không được training bằng cách tùy tiện kill tiến trình rồi mặc định file ghi nhận đã được tạo hoàn chỉnh. Nếu phải truy cập DB, broker hoặc API bên ngoài, dùng môi trường thử nghiệm an toàn; **training thực thi code thật, có thể tạo side effects**.

### 4.2. Pha 2 — Assembly (`create`)

```bash
java -XX:AOTMode=create -XX:AOTConfiguration=app.aotconfig -XX:AOTCache=app.aot -jar app.jar
```

Pha này **đọc `app.aotconfig` và tạo `app.aot`**. JVM **không chạy lại `main`** ở chế độ `create`. Không chờ một dòng `Invoice total` thứ hai; hãy kiểm tra tệp `app.aot` đã được sinh và lệnh kết thúc thành công.

Việc giữ `-jar app.jar` ở lệnh tạo cache giúp JVM có cùng ngữ cảnh ứng dụng như training. Với ứng dụng lớn, assembly có thể cần bộ nhớ/CPU riêng; đặt nó vào pipeline build hoặc giai đoạn chuẩn bị, không chạy lại mỗi lần deploy.

Sau khi `app.aot` được tạo, có thể loại bỏ `app.aotconfig` trong quy trình deploy (giữ lại khi debug nếu có nhu cầu). **Production chỉ cần ứng dụng và cache phù hợp**, không cần chạy lại bước `record`.

### 4.3. Pha 3 — Production (`AOTCache`)

```bash
java -XX:AOTCache=app.aot -jar app.jar
```

Output nghiệp vụ vẫn là:

```text
Invoice total (cents) = 3240
```

Nếu cache hợp lệ, JVM có thể dùng các tạo tác nạp/liên kết lớp đã chuẩn bị. Nếu không, **chế độ mặc định `auto` có thể fallback** và vẫn in đúng output. Vì vậy **đừng dừng bước kiểm tra ở đây**.

Bạn có thể viết tường minh chế độ thông thường:

```bash
java -XX:AOTMode=auto -XX:AOTCache=app.aot -jar app.jar
```

`AOTMode=auto` phù hợp với production khi độ sẵn sàng quan trọng hơn bắt buộc phải dùng cache. Nhưng với thử nghiệm xác minh, ta cần **log JVM** và một kiểm tra **fail-fast**.

## 5. **Xác nhận JVM thật sự dùng cache trên JDK 24**

### 5.1. Bật log `-Xlog:cds`

Oracle hướng dẫn dùng log CDS để chẩn đoán việc AOT cache được tải trong JDK 24:

```bash
java -XX:AOTMode=auto -XX:AOTCache=app.aot -Xlog:cds=info -jar app.jar
```

Đọc log JVM, tìm thông tin cho thấy **archive/cache cụ thể được mở và ánh xạ thành công**; không chỉ tìm dòng “application started”. Nếu cache bị từ chối, log có thể nêu lý do: sai classpath, không mở được file, cấu hình VM không tương thích, JDK khác hay metadata không khớp.

**Cách đọc đúng:**

- Có log xác nhận **cache `app.aot` được nạp**: dấu hiệu sử dụng thực tế.
- Có log từ **CDS mặc định của JDK**: chưa đủ để khẳng định cache **của ứng dụng** được dùng; JVM vẫn có archive chuẩn đi kèm JDK.
- Không có log AOT rõ ràng, nhưng ứng dụng chạy: chưa đủ chứng cứ; tăng mức log phù hợp hoặc dùng `AOTMode=on`.
- File `app.aot` tồn tại và có kích thước lớn hơn 0: xác nhận đã tạo file, **không** xác nhận runtime dùng nó.

Có thể xem nguồn nạp lớp:

```bash
java -XX:AOTCache=app.aot -Xlog:class+load=info -jar app.jar
```

Khi các lớp được nạp từ archive, log class loading có thể có nguồn dạng **`shared objects file`**. Đây là bằng chứng hỗ trợ, nhưng **vẫn phải phân biệt các lớp ứng dụng** như `AotStartupDemo` với những lớp hệ thống vốn đã nằm trong default CDS archive.

### 5.2. Kiểm tra fail-fast với `AOTMode=on` (JDK 24)

```bash
java -XX:AOTMode=on -XX:AOTCache=app.aot -jar app.jar
```

Trên **JDK 24**, `on` yêu cầu JVM dùng AOT cache đã chỉ định. Nếu cache không thể được tải, JVM **báo lỗi và thoát** thay vì fallback. Vì vậy, khi lệnh chạy thành công với chính cache `app.aot` phù hợp, đó là tín hiệu xác minh mạnh hơn việc chạy `auto` đơn thuần.

**Không khuyến nghị đặt fail-fast như trên trong mọi môi trường production**: một thay đổi VM option do nền tảng triển khai hoặc agent quan sát thêm vào có thể khiến tiến trình không khởi động. Dùng nó trong **smoke test/CI sau build**; nếu production cần độ sẵn sàng khi cache không tương thích, ưu tiên `auto`, đồng thời có giám sát để phát hiện cache bị bỏ qua.

### 5.3. Thử nghiệm âm: mô phỏng cache không có

```bash
# 1) Auto: ứng dụng có thể vẫn chạy bình thường nhờ fallback.
java -XX:AOTMode=auto -XX:AOTCache=missing.aot -Xlog:cds=info -jar app.jar

# 2) On: yêu cầu cache; phải báo lỗi khi không tìm thấy/không dùng được.
java -XX:AOTMode=on -XX:AOTCache=missing.aot -jar app.jar
```

Khi `missing.aot` **thực sự không tồn tại**, trường hợp thứ nhất có thể in kết quả nghiệp vụ 3240 dù không dùng cache; trường hợp thứ hai phải không thể khởi động bình thường. Nếu cả hai đều “thành công”, kiểm tra lại tên file, đường dẫn hiện tại, lựa chọn JVM và phương thức launcher.

**Đừng chỉ cố tình xóa cache trong production để làm thử nghiệm**. Thực hiện các phép thử âm trong môi trường cô lập, bảo đảm không ảnh hưởng dịch vụ đang phục vụ khách hàng.

## 6. **JDK 25–27:** tạo cache đơn giản hơn bằng `AOTCacheOutput`

JEP 514 trong **JDK 25** bổ sung tùy chọn:

```bash
java -XX:AOTCacheOutput=app.aot -jar app.jar
```

Một lệnh này sẽ:

1. Khởi chạy ứng dụng trong **training run**.
2. Ghi thông tin cấu hình cần thiết.
3. Tự thực hiện **assembly** trong một tiến trình JVM bổ sung.
4. Tạo **`app.aot`** cho những lần chạy sau.

Đối với ứng dụng demo có `main` ngắn, cách này phù hợp để học. Trong dự án thật, cần kiểm soát việc kết thúc training và tài nguyên; lệnh **không phải tính năng của JDK 24**.

Sau khi tạo cache:

```bash
java -XX:AOTCache=app.aot -jar app.jar
```

Đây là **workflow khuyến nghị cho phần lớn ứng dụng chạy JDK 25 LTS hoặc mới hơn**, vì ngắn gọn và giảm các bước thủ công. Khi cần điều chỉnh tài nguyên khác nhau cho training và assembly, vẫn có thể dùng các pha `record`/`create` riêng (JDK 25–27 tiếp tục hỗ trợ).

### 6.1. Chẩn đoán theo JDK 27

Trên **JDK 27**, Oracle khuyến nghị log **`-Xlog:aot`** khi kiểm tra cache:

```bash
# Bật log để xem JVM có chấp nhận app.aot không.
java -XX:AOTMode=auto -XX:AOTCache=app.aot -Xlog:aot=info -jar app.jar

# Bắt buộc dùng đúng cache: kiểm tra fail-fast.
java -XX:AOTMode=required -XX:AOTCache=app.aot -Xlog:aot=info -jar app.jar

# Thử âm: file không tồn tại sẽ làm chế độ required thất bại.
java -XX:AOTMode=required -XX:AOTCache=missing.aot -Xlog:aot=info -jar app.jar
```

**`required` là tên nên dùng trong JDK 27.** `AOTMode=on` còn là alias của `required` nhưng đã **không được khuyến khích** và có thể bị loại bỏ ở bản mới hơn. Khi học **JDK 24**, dùng `on` là đúng tài liệu của bản đó; khi viết script vận hành **JDK 27**, dùng `required`. Không trộn hai cách rồi cho rằng mọi JDK hỗ trợ cùng một chữ ký mode.

### 6.2. Các chế độ theo mục đích

| Chế độ | JDK phù hợp | Hành vi | Khi nào dùng |
| --- | --- | --- | --- |
| `-XX:AOTMode=record` | 24–27 | Chạy workload training, ghi config. | Cần tách training khỏi assembly. |
| `-XX:AOTMode=create` | 24–27 | Tạo cache từ config, **không chạy ứng dụng**. | Assembly offline hoặc tách tài nguyên. |
| `-XX:AOTMode=auto` | 24–27 | Sử dụng cache nếu hợp lệ; có thể fallback. | Production ưu tiên availability. |
| `-XX:AOTMode=on` | JDK 24; trong JDK 27 chỉ là alias cũ | Fail-fast khi cache không dùng được. | Kiểm chứng **JDK 24**. |
| `-XX:AOTMode=required` | JDK 27 | Fail-fast khi cache không dùng được. | Kiểm chứng **JDK 27**. |
| `-XX:AOTMode=off` | 24–27 | Không dùng AOT cache. | Đối chiếu/chẩn đoán, không phải baseline “chỉ tắt AOT ứng dụng”. |
| `-XX:AOTCacheOutput=app.aot` | **25+** | Một lệnh training + assembly. | Workflow ngắn gọn cho JDK mới. |

**Lưu ý:** Bảng này nhấn mạnh cách sử dụng đáng tin cậy ở **JDK 24 và 27**. Không suy rằng tên `required` là cú pháp đúng trên mọi bản trung gian; với **JDK 25/26**, hãy đối chiếu `java` manpage của chính runtime đang dùng khi viết script fail-fast.

### 6.3. Chi phí của “một lệnh”

`AOTCacheOutput` không biến hai giai đoạn thành một phép tính không tốn tài nguyên: launcher điều phối thêm một **JVM assembly**. Quá trình tạo cache có thể cần **đáng kể CPU/bộ nhớ**, và khi hai heap cùng tồn tại có thể gây áp lực trên máy build nhỏ. Nếu bị giới hạn memory, chọn quy trình tách `record` rồi `create` hoặc phân bổ máy tạo cache đủ tài nguyên.

Với ứng dụng chạy lâu, đừng tự bật `AOTCacheOutput` tại **mỗi lần production start** vì training cần đi đến điểm kết thúc để tạo cache; quy trình chuẩn là **huấn luyện trước** và **triển khai cache đã tạo**.

### 6.4. Các cải tiến đến JDK 27

- **JDK 24 / JEP 483:** nạp/liên kết lớp và cache các tạo tác AOT nền tảng.
- **JDK 25 / JEP 514:** cách gọi gọn `AOTCacheOutput`.
- **JDK 25 / JEP 515:** method execution profiles từ training có thể giúp JIT warm-up nhanh hơn.
- **JDK 26 / JEP 516:** cách lưu cache các đối tượng thay đổi để tương thích nhiều GC hơn, gồm ZGC.
- **JDK 27:** workflow cache và cách kiểm tra `-Xlog:aot` / `required` tiếp tục hữu ích.

Đừng coi thông số hiệu năng của JDK 24 là mức cải thiện mặc định của JDK 25/27: chức năng tối ưu và workload có thể khác nhau. **Tạo lại cache trên JDK đích và đo lại**.

## 7. Cách nhận biết **cache hit**, **cache miss** và fallback

### 7.1. Bốn mức bằng chứng

| Quan sát | Kết luận hợp lệ | Không đủ để kết luận |
| --- | --- | --- |
| File `app.aot` có mặt, size > 0 | Đã có file cache. | Runtime đã mở/dùng file. |
| Ứng dụng chạy đúng với `-XX:AOTCache` | Logic nghiệp vụ vẫn hoạt động. | Chắc chắn có cache hit, vì `auto` có thể fallback. |
| Log JVM có thông tin **tải thành công cache app.aot** | Cache đã được nhận/ánh xạ. | Mọi lớp hoặc mọi thao tác đều lấy từ cache; AOT không bao phủ toàn bộ app. |
| Chế độ **`on` JDK 24** hoặc **`required` JDK 27** chạy thành công cùng cache, đồng thời log đúng đường dẫn | Kiểm chứng mạnh rằng cache được yêu cầu và được JVM chấp nhận. | Không bảo đảm startup giảm bao nhiêu ms; vẫn cần benchmark. |

Trong log, ưu tiên xác nhận **đúng đường dẫn archive**, không nhầm với default CDS archive. Nếu cần biết lớp ứng dụng có đến từ archive không, bật thêm `-Xlog:class+load=info` và xem nguồn tải của **lớp của ứng dụng**; một số dòng `shared objects file` của lớp JDK chuẩn tự nó không chứng minh cache ứng dụng đã có tác dụng.

### 7.2. Tình huống quan sát mẫu

Trong môi trường kiểm thử JDK 27:

```bash
# Cache hợp lệ: kiểm tra bắt buộc.
java -XX:AOTMode=required -XX:AOTCache=app.aot -Xlog:aot=info -jar app.jar

# Cache không tồn tại: phải dừng thay vì fallback.
java -XX:AOTMode=required -XX:AOTCache=not-present.aot -Xlog:aot=info -jar app.jar

# Cache không tồn tại, nhưng auto có thể tiếp tục chạy.
java -XX:AOTMode=auto -XX:AOTCache=not-present.aot -Xlog:aot=info -jar app.jar
```

Kỳ vọng theo nguyên tắc:

1. Trường hợp đầu **thành công** với file cache tương thích và in hóa đơn 3240.
2. Trường hợp thứ hai **thất bại khi khởi động JVM**, không coi đó là lỗi nghiệp vụ của chương trình.
3. Trường hợp thứ ba **có thể tiếp tục chạy**, in hóa đơn 3240, nhưng log chỉ ra cache không thể dùng hoặc JVM chuyển sang chế độ không AOT.

Đoạn trên không đưa ra **chuỗi thông báo log cố định**, vì thông điệp/level/tags có thể khác giữa các JDK cập nhật. Khi phân tích thực tế, lưu **log đầy đủ, exit code, JDK version, câu lệnh launcher và hash của JAR/cache**.

### 7.3. Vì sao `-XX:AOTMode=off` không phải baseline duy nhất?

```bash
java -XX:AOTMode=off -jar app.jar
```

Lệnh này tắt AOT cache và có thể ảnh hưởng cả hành vi sử dụng archive mặc định, nên thời gian chạy khác với “JVM bình thường không có cache ứng dụng”. Để đánh giá lợi ích **riêng của app.aot**, nên so sánh:

- **Baseline mặc định:** `java -jar app.jar` — JVM vẫn có thể dùng những tối ưu mặc định như CDS đi kèm JDK.
- **Có app cache:** `java -XX:AOTCache=app.aot -jar app.jar` — xác nhận cache được dùng bằng log/fail-fast.

`AOTMode=off` vẫn hữu ích cho chẩn đoán và kiểm thử âm, nhưng cần công bố rõ khác biệt chế độ khi báo cáo kết quả hiệu năng.

## 8. Vì sao cache không được sử dụng dù ứng dụng chạy được?

Tệp `.aot` được gắn với **bản ứng dụng, phiên bản JDK, hệ điều hành và kiến trúc CPU**. Khi thay đổi một trong các thành phần đó, cache cần được tạo lại. Ngoài ra còn những phụ thuộc vào classpath/module graph, metadata và các VM options tương thích.

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra/sửa |
| --- | --- | --- |
| `AOTCache=app.aot` được chỉ định nhưng không có lợi ích, `auto` vẫn chạy. | JVM đã fallback vì cache không hợp lệ. | Bật `-Xlog:cds` JDK 24 hoặc `-Xlog:aot` JDK 27; chạy fail-fast trong CI. |
| Không mở được file cache. | Sai working directory, đường dẫn, quyền đọc hoặc file bị hỏng. | Dùng đường dẫn tuyệt đối trong deploy, kiểm tra file/permissions. |
| Cache tạo bằng JDK 24, runtime JDK 25/27. | Cache **không tương thích phiên bản JDK**. | Tạo lại cache trên JDK đích; không chỉ đổi `--release` của `javac`. |
| Cache từ Linux x64 dùng trên Windows/AArch64. | OS/CPU khác. | Tạo cache theo từng OS/architecture/platform image. |
| Đã đổi/deploy lại `app.jar` hoặc dependency JAR. | Nội dung, timestamp hoặc đường dẫn lớp đã khác. | Tạo cache từ đúng artifact cuối cùng; cố định classpath và thứ tự. |
| Có class directory / wildcard `-cp "lib/*"`. | Cấu trúc classpath khó tái hiện hoặc không đáp ứng giới hạn archive. | Ưu tiên các **JAR cụ thể**, đường dẫn và thứ tự ổn định. |
| Khi training không nạp một số lớp quan trọng. | Workload training không đại diện; AOT chỉ bao phủ phần đã quan sát và đủ điều kiện. | Tập training qua các đường khởi động quan trọng; đo lớp thực sự được cache. |
| Có Java agent, JVMTI class-file load hook, `--patch-module` hay VM option đặc biệt. | Có thể thay đổi bytecode/module graph hoặc không tương thích AOT class linking. | Đọc log, kiểm tra option trong **cả training và production**; tạo cache lại nếu cần. |
| Cache tạo trong image A nhưng deploy trong image B. | Khác JDK build, runtime package, path hoặc hệ điều hành nền. | Pin image/tag/digest, tái tạo cache từ đúng môi trường mục tiêu. |
| Bật `-XX:AOTMode=required` mà ứng dụng không chạy. | JVM phát hiện cache không hợp lệ và dừng có chủ đích. | Đọc lỗi, tái tạo cache; chỉ dùng required cho quy trình bắt buộc/kiểm chứng. |
| Tệp cache tồn tại nhưng lớp ứng dụng vẫn load từ JAR. | Không phải mọi lớp được archive; có thể thiếu training coverage hoặc hạn chế loader. | Xem log `class+load` và so sánh coverage, không kỳ vọng 100%. |

**Không vô hiệu hóa an toàn classloader, kiểm tra bytecode hay sửa trực tiếp file cache** để “ép JVM nhận”. File `.aot` là tạo tác do JVM tạo, không phải định dạng nguồn để sửa thủ công.

### 8.1. AOT class linking và tùy chọn VM

`-XX:+AOTClassLinking` cho phép JVM thực hiện các bước liên kết trước sâu hơn (chẳng hạn một số `invokedynamic` resolutions) khi tạo cache. Tuy nhiên, cache tạo với liên kết trước có thể **không tương thích với một số tham số runtime** hoặc công cụ instrument bytecode.

Theo Oracle, khi `-XX:AOTMode` được chỉ định tường minh, AOT class linking được bật mặc định trong quy trình tương ứng; có thể vô hiệu hóa bằng `-XX:-AOTClassLinking` khi thật sự cần xử lý tương thích. **Không tùy tiện bật/tắt** khác nhau giữa các pha rồi cho rằng cache vẫn sử dụng như cũ. Dùng log JVM và chạy chính sách thử nghiệm của dự án.

Nếu một Java agent chủ động biến đổi lớp khi load, cần kiểm tra xem đường biến đổi đó có tương thích với AOT linking không. Việc có AOT cache không làm instrumentation, dynamic loading hay reflection tự động biến mất.

## 9. Training đại diện và xử lý side effects

Một training run tốt cần chạm đến những lớp/đường thực thi **thường xuất hiện khi startup sản phẩm**, nhưng không nên thực hiện hành vi nguy hiểm chỉ để “làm nóng” cache.

### 9.1. Chọn workload training

Với REST service, thường muốn đi qua:

1. Khởi tạo framework, DI container, configuration parser và route handlers.
2. Khởi tạo serialization/deserialization, HTTP client, logging và các module thiết yếu.
3. Một vài request **an toàn**, dùng dữ liệu thử để kích hoạt các đường khởi tạo quan trọng.
4. Các branch đáng kể của startup, nhưng không cần cố tải toàn bộ lớp hiếm khi sử dụng.
5. Dừng application một cách sạch sẽ để hoàn tất ghi nhận cấu hình và assembly.

**Training chạy code thật**. Nếu ví dụ của bạn ghi database, gửi email, phát lệnh thanh toán hoặc gọi API bên ngoài, các hành động ấy có thể **xảy ra trong lúc training**. Vì vậy:

- Sử dụng tài khoản và hạ tầng thử nghiệm, không cấp credential production.
- Dùng dữ liệu giả, không sao chép dữ liệu nhạy cảm vào cache/traces.
- Có môi trường cô lập cho các giao dịch có side effect.
- Nếu dùng framework hỗ trợ “exit after initialization” để training, chỉ bật khả năng đó **ở pha training** và bảo đảm ngữ nghĩa không khác xa production về nạp lớp.
- Không hy vọng cache hoàn tác những ghi dữ liệu đã xảy ra trong lúc training.

Cache có thể chứa một số đối tượng heap đã archive, nên **quản lý quyền truy cập và vòng đời file cache như một tạo tác build có giá trị**; không training với bí mật không cần thiết.

### 9.2. Tách training và deployment

```mermaid
flowchart TD
    A["Build app.jar bất biến"] --> B["Dùng JDK/OS/CPU mục tiêu"]
    B --> C["Training với workload thử nghiệm"]
    C --> D["Tạo app.aot"]
    D --> E["Kiểm tra file và log trong smoke test"]
    E --> F{"Fail-fast test pass?"}
    F -->|"Không"| G["Phân tích log; sửa cache rồi build lại"]
    F -->|"Có"| H["Đóng gói app.jar + app.aot"]
    H --> I["Triển khai production với auto"]
    I --> J["Giám sát cache-use & startup"]
```

Nếu deploy nhiều CPU architectures, lập nhánh build/cache **riêng cho từng kiến trúc**. Nếu dùng JDK vendor khác hoặc nâng bản vá JVM, kiểm tra mức tương thích theo nhà cung cấp và **tạo lại cache để tránh rủi ro**. Cache tạo trên máy lập trình cá nhân không đương nhiên hợp lệ trong container chạy production.

## 10. Đo hiệu quả: startup, warm-up và tính đúng

**Cache được nạp thành công** và **cache có lợi ích đo được** là hai mệnh đề khác nhau. Phải xác minh cả hai.

### 10.1. Thước đo

| Chỉ số | Cách hiểu |
| --- | --- |
| **Startup latency** | Từ lúc khởi chạy JVM đến khi ứng dụng sẵn sàng phục vụ, không chỉ đến dòng `main` đầu tiên. |
| **Warm-up latency** | Thời gian hệ thống đạt mức throughput/latency ổn định dưới tải đại diện. |
| **Time to first request** | Độ trễ request đầu tiên hoặc first successful response; có thể bao gồm tải thư viện và I/O. |
| **p50/p95/p99 latency** | Đánh giá độ trễ phân vị dưới tải, tránh chỉ ghi thời gian trung bình. |
| **CPU / RSS / memory footprint** | Cache có thể thay đổi các dạng chi phí bộ nhớ/CPU, tùy JDK và workload. |
| **Cache use evidence** | Log AOT/CDS, `required/on` smoke test, class loading source, ghi nhận đường dẫn cache thực tế. |

### 10.2. Thí nghiệm tối thiểu

Giữ **cùng JAR, JDK, OS/CPU, các VM options không liên quan đến AOT**, cùng input và điều kiện khởi động. Chạy nhiều vòng, tốt nhất đổi thứ tự baseline/cached để giảm ảnh hưởng từ page cache và tải CPU.

Baseline:

```bash
java -jar app.jar
```

Có cache:

```bash
java -XX:AOTCache=app.aot -jar app.jar
```

Trước khi đo, đã xác nhận cached run bằng log và fail-fast như mục 5/6. Chỉ thống kê **những lần thực sự nạp cache**. Ghi lại:

- Version cụ thể của `java -version` và thời điểm build cache.
- Hash/content của JAR, classpath, environment và cấu hình VM.
- Các vòng thử riêng biệt; median, p95 cùng sai số biến thiên.
- Dữ liệu startup/ready endpoint và các warm-up requests đại diện.
- Có hay không instrumentation agent, tracing exporter, remote service làm phát sinh nhiễu.

Nếu ứng dụng rất nhỏ như `AotStartupDemo`, chênh lệch có thể nằm trong nhiễu đo. Dùng JFR, profiler và telemetry của ứng dụng thật trước khi đưa AOT cache vào pipeline CI/CD.

### 10.3. Hiệu năng và tính đúng

Kiểm tra phản hồi nghiệp vụ giống nhau giữa cached và baseline: số tiền, JSON schema, security configuration, route mapping, các loại exception và xử lý lỗi. AOT cache là **tối ưu startup**, không được làm thay đổi tính đúng của chương trình.

Một request phụ thuộc cấu hình động vẫn phải đọc cấu hình runtime đúng. Không nên thiết kế ứng dụng kỳ vọng cache giữ lại giá trị config hay dữ liệu nghiệp vụ “từ ngày training” thay cho cơ chế quản lý cấu hình hiện hành.

## 11. Đưa cache vào môi trường container và CI/CD

Một AOT cache không tự đi theo file JAR. Build/deploy phải quản lý **cả hai artifact**:

```text
release/
  app.jar
  app.aot
```

Trong deployment container có thể chạy (minh họa cấu hình entrypoint):

```dockerfile
# Chỉ minh họa dòng chạy; không phải Dockerfile hoàn chỉnh.
ENTRYPOINT ["java", "-XX:AOTCache=/opt/app/app.aot", "-jar", "/opt/app/app.jar"]
```

Image phải có `/opt/app/app.jar` và `/opt/app/app.aot`, đúng quyền đọc, cùng JDK/kiến trúc phù hợp. **Không dùng một cache được build trên JDK khác rồi chép vào image mà không xác minh**, kể cả JAR giống hệt.

Một pipeline thực tế có thể gồm:

1. **Build** một bản JAR bất biến, gắn version/hash.
2. **Prepare training environment** bằng JDK/runtime image tương ứng production.
3. **Record/create** (JDK 24) hoặc **AOTCacheOutput** (JDK 25+) trên workload an toàn.
4. **Validate**: file tồn tại, chạy **required/on** ở smoke test, log xác nhận archive dùng đúng đường dẫn.
5. **Test nghiệp vụ**: cached và baseline cho cùng kết quả.
6. **Publish** JAR và AOT cache có version tương ứng, đóng gói theo từng OS/architecture.
7. **Monitor production** với `auto` và log phù hợp; nếu cache bị bỏ qua, có metric/cảnh báo từ health checks hoặc telemetry vận hành.
8. **Invalidate/rebuild** cache khi JAR, dependency, Java runtime, kiến trúc hoặc VM options liên quan thay đổi.

Không chạy `-XX:AOTCacheOutput` vô điều kiện trên mỗi container lúc startup: như vậy container lại làm training/assembly thay vì tận dụng cache đã tạo, làm tăng thời gian và tài nguyên.

### 11.1. Khi nào nên bắt buộc `required` ở production?

Mặc định, **`auto` thường an toàn hơn cho khả năng sẵn sàng**. `required` thích hợp nếu:

- Bạn **chấp nhận** ứng dụng không khởi động khi mất cache.
- Artifact cache được quản lý như một dependency bắt buộc.
- Có kiểm tra build/deploy và cơ chế rollback.
- SRE/operations theo dõi rõ các lý do fail-fast.

Nếu cache chỉ phục vụ tối ưu hiệu năng, ưu tiên **cache failure → fallback + cảnh báo**, thay vì biến sai đường dẫn `.aot` thành outage toàn dịch vụ. Nhưng fallback phải **được quan sát**, không để tình trạng thiếu tối ưu kéo dài mà không ai biết.

## 12. Các lỗi và câu hỏi kiểm tra thường gặp

| Câu hỏi hoặc sai lầm | Trả lời/hướng xử lý |
| --- | --- |
| “Có file `app.aot` là chắc chắn JVM dùng AOT?” | **Không**. Bật `-Xlog:cds` JDK 24 hoặc `-Xlog:aot` JDK 27; thử chế độ fail-fast trong smoke test. |
| “Ứng dụng vẫn chạy khi `app.aot` không tồn tại, sao không lỗi?” | `AOTMode=auto` có thể fallback. Đây là thiết kế để đảm bảo khởi động, không phải chứng cứ dùng cache. |
| “`-XX:AOTMode=on` là lựa chọn mới nhất trên mọi JDK?” | JDK 24 dùng `on`; JDK 27 ưu tiên `required`, `on` chỉ còn alias không khuyến khích. |
| “JDK 24 dùng được `-XX:AOTCacheOutput`?” | **Không**; đó là cải tiến **JDK 25/JEP 514**. JDK 24 cần `record` và `create`. |
| “Chỉ cần JAR giống nhau là cache JDK 24 dùng ở JDK 27?” | **Không**; cache phụ thuộc JDK release, OS/architecture và đặc điểm classpath/options. |
| “Có thể gửi `app.aot` để chạy trên máy chưa có Java?” | **Không**; vẫn cần JVM và ứng dụng phù hợp. Không phải native executable. |
| “Cache thay cho mọi class loading và JIT?” | **Không**; có lớp mới/dynamic và công việc runtime vẫn diễn ra. |
| “Có log `shared objects file` ở lớp `java.lang.String` là đủ?” | **Không**; JVM có default CDS archive. Kiểm tra **lớp ứng dụng** và archive `app.aot`. |
| “Tạo cache bằng training sẽ không gọi DB/remote API?” | **Sai**; training **chạy chương trình thật**. Dùng sandbox và credentials thử nghiệm. |
| “AOT tạo cache bằng một lệnh nên chi phí bằng 0?” | Không; `AOTCacheOutput` còn tổ chức pha assembly trong JVM bổ sung, tiêu tốn tài nguyên. |
| “Chỉ đo `System.currentTimeMillis()` một lần là đủ?” | Không; startup chịu ảnh hưởng của I/O, OS cache, tải CPU và remote dependencies. |
| “Ứng dụng Spring Boot fat JAR nào cũng dùng ngay?” | Không bảo đảm. Cấu trúc launcher/layered JAR và classpath có thể cần chế độ unpack/extract hỗ trợ AOT/CDS. |
| “Dùng `AOTMode=off` tương đương `java -jar` baseline?” | Không hoàn toàn, vì JVM bình thường có thể sử dụng default CDS archive. |
| “AOT archive khớp JDK mà không khớp Java agent?” | Một số JVMTI/class-file transformation options không tương thích AOT class linking; xem log và thử đúng cấu hình prod. |

### Bài tập thực hành

1. Biên dịch **`AotStartupDemo.java`**, tạo `app.jar`. Xác nhận lệnh `java -jar app.jar` in đúng `3240` trước khi dùng AOT.
2. Dùng **JDK 24**, thực hiện `record` → kiểm tra file `app.aotconfig` → `create` → kiểm tra file `app.aot` → chạy với cache.
3. Trên **JDK 24**, bật `-Xlog:cds`; tìm log xác nhận cache ứng dụng. Chạy `AOTMode=on` với cache hợp lệ và file thiếu, ghi nhận exit code.
4. Trên **JDK 25+**, thử lệnh một bước `-XX:AOTCacheOutput=app.aot`; giải thích những pha vẫn được thực hiện ở phía JVM.
5. Trên **JDK 27**, so sánh `-XX:AOTMode=auto` và `-XX:AOTMode=required` khi truyền `missing.aot`. Xác minh `-Xlog:aot` khác biệt về cache-use/fallback.
6. Cố tình xây **một bản JAR khác** rồi thử dùng cache cũ. Chỉ thực hiện trong test, quan sát log và tái tạo cache theo bản JAR mới.
7. Tạo benchmark baseline/cached nhiều lần, báo median/p95, JDK version, hình thức classpath và bằng chứng cache đã dùng.
8. Thiết kế pipeline build cho **Linux x64** và **Linux AArch64**, mô tả vì sao cần hai AOT artifacts khác nhau dù mã nguồn giống nhau.
9. Với một dịch vụ có thao tác ghi DB khi khởi động, thiết kế training run cô lập, cách dừng sạch sẽ và cách kiểm tra không phát sinh side effects production.

## 13. Tài liệu chính thức và checklist tóm tắt

### Tài liệu

- [OpenJDK JEP 483 — Ahead-of-Time Class Loading & Linking](https://openjdk.org/jeps/483): mục tiêu AOT cache và workflow JDK 24.
- [Oracle JDK 24 — `java` launcher: Ahead-of-Time Cache](https://docs.oracle.com/en/java/javase/24/docs/specs/man/java.html#ahead-of-time-cache): mô tả `-XX:AOTMode=record/create/auto/on`, `-XX:AOTConfiguration`, `-XX:AOTCache`, cách dùng `-Xlog:cds` để chẩn đoán.
- [OpenJDK JEP 514 — Ahead-of-Time Command-Line Ergonomics](https://openjdk.org/jeps/514): `-XX:AOTCacheOutput` từ JDK 25.
- [OpenJDK JEP 515 — Ahead-of-Time Method Profiling](https://openjdk.org/jeps/515): cải thiện warm-up ở JDK 25.
- [OpenJDK JEP 516 — Ahead-of-Time Object Caching with Any GC](https://openjdk.org/jeps/516): hỗ trợ lưu đối tượng AOT với nhiều GC trên JDK 26.
- [Oracle JDK 27 — `java` launcher: Ahead-of-Time Cache](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html#ahead-of-time-cache): cách dùng hiện hành, `AOTCacheOutput`, `AOTMode=required` và `-Xlog:aot`.
- [Oracle JDK 25 — `java` launcher: Ahead-of-Time Cache](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html#ahead-of-time-cache): cú pháp trung gian sau JEP 514.
- [Spring Framework — JVM AOT Cache](https://docs.spring.io/spring-framework/reference/integration/aot-cache.html): lưu ý thực tế về JAR/classpath, cách đọc `-Xlog:class+load` và môi trường triển khai.
- [Spring Boot — Class Data Sharing / AOT Cache](https://docs.spring.io/spring-boot/3.4/reference/packaging/class-data-sharing.html): ví dụ quy trình training/extract của ứng dụng Spring Boot; đối chiếu phiên bản framework trước khi dùng.

### Checklist quyết định cache có thực sự được dùng chưa

- [ ] `app.jar` và `app.aot` được tạo từ **cùng ứng dụng/JDK/OS/CPU**.
- [ ] Training chạy với workload đại diện, sạch sẽ và không có side effect production.
- [ ] Runtime thực sự nhận tham số `-XX:AOTCache=...` và trỏ đến đúng file.
- [ ] JVM log (JDK 24: **`-Xlog:cds`**; JDK 27: **`-Xlog:aot`**) xác nhận archive ứng dụng đã được nhận.
- [ ] Smoke test **`on` trên JDK 24** hoặc **`required` trên JDK 27** chạy được với cache hợp lệ và **thất bại** với cache thiếu.
- [ ] Kết quả nghiệp vụ giống nhau khi có và không có cache.
- [ ] Có benchmark với baseline phù hợp và không lấy file tồn tại hay application output làm bằng chứng tốc độ.
- [ ] Production chọn `auto` hoặc `required` theo SLA/khả năng chấp nhận lỗi cache và có kế hoạch tái tạo sau nâng cấp.

**Ghi nhớ:** JDK 24 (**JEP 483**) tạo AOT cache theo trình tự **`record → create → run`**; từ JDK 25 (**JEP 514**), có thể thay hai pha chuẩn bị bằng **`-XX:AOTCacheOutput=app.aot`**. Khi chạy thật, dùng **`-XX:AOTCache=app.aot`** nhưng **phải kiểm tra JVM đã dùng cache** bằng log và fail-fast test. `auto` có thể fallback âm thầm, nên “chạy thành công” không đủ làm bằng chứng; trên JDK 24 dùng `-Xlog:cds`/`AOTMode=on`, còn trên JDK 27 dùng `-Xlog:aot`/`AOTMode=required`. Luôn tạo lại cache khi thay JDK, ứng dụng hoặc nền tảng, và chỉ coi AOT là tối ưu có ích khi đo được trên workload thực tế.
