# Java 24 trong lộ trình Java SE và chu kỳ phát hành không LTS

> **Bối cảnh:** Java 24 là bản phát hành tính năng (*feature release*) của Java SE, ra mắt ngày **18/03/2025**. Đây là bản **không LTS**. Tính đến **29/11/2026**, Java 27 là bản phát hành tính năng mới nhất, còn Java 25 là bản LTS mới nhất theo lộ trình hỗ trợ của Oracle. Bài học dùng các sự kiện lịch sử của Java 24 để rút ra cách lựa chọn, kiểm thử và nâng cấp JDK phù hợp **ở thời điểm hiện tại**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **Java SE**, **JDK**, **bản phát hành tính năng**, **bản cập nhật bảo trì** và **LTS**.
2. Đặt Java 24 đúng vị trí trong nhịp phát hành Java sáu tháng một lần và hiểu vì sao Java 24 không phải lựa chọn mặc định cho hệ thống vận hành lâu dài hiện nay.
3. Nhận diện tính năng **chuẩn**, **preview**, **incubator**, **experimental** hoặc phụ thuộc vào cấu hình JVM khi đánh giá một khả năng xuất hiện trong Java 24.
4. Sử dụng thông tin về tương thích nguồn, bytecode và API để chọn phiên bản biên dịch, chạy ứng dụng và lập kế hoạch nâng cấp.

## 2. Java SE 24 và JDK 24 có giống nhau không?

| Khái niệm | Ý nghĩa | Điều cần nhớ khi sử dụng |
|---|---|---|
| **Java SE 24** | Phiên bản 24 của đặc tả nền tảng Java Standard Edition: ngôn ngữ, JVM, các thư viện/API tiêu chuẩn cùng các đặc tả liên quan. | Đặc tả quy định hành vi và hợp đồng tương thích của nền tảng; không phải một bộ cài cụ thể. |
| **JDK 24** | Bộ công cụ phát triển và môi trường chạy Java triển khai Java SE 24, gồm `java`, `javac`, các thư viện, công cụ chẩn đoán và những khả năng riêng của JDK. | Các nhà cung cấp có thể phân phối những bản dựng JDK khác nhau; cần kiểm tra bản dựng, nhà cung cấp và chính sách cập nhật. |
| **Feature release** | Bản Java có số phiên bản tính năng mới, chẳng hạn 24 rồi 25, theo nhịp khoảng sáu tháng. | Có thể bổ sung API, khả năng JVM, thay đổi hành vi và loại bỏ chức năng đã được thông báo trước. |
| **Update release** | Bản cập nhật trong cùng một nhánh, chẳng hạn `24.0.1` hoặc `25.0.x`, chủ yếu để sửa lỗi, bảo mật và hồi quy. | Số tính năng chính không đổi; việc còn nhận cập nhật hay không phụ thuộc nhánh và nhà cung cấp. |
| **LTS** (*Long-Term Support*) | Cam kết hỗ trợ dài hạn đối với **một bản phát hành cụ thể** theo chính sách nhà cung cấp. | Không có nghĩa là API của bản không LTS kém chất lượng; LTS chủ yếu ảnh hưởng vòng đời bảo trì và quyết định triển khai. |

Vì vậy, câu “ứng dụng dùng Java 24” còn thiếu thông tin thực tế: ứng dụng **biên dịch** bằng JDK nào, tạo bytecode cho phiên bản nào, **chạy** trên runtime nào, và nhận bản vá từ **nhà cung cấp** nào? Cùng một mã nguồn có thể hoạt động khác nhau khi thay cấu hình JVM, hệ điều hành, thư viện hoặc phiên bản runtime.

## 3. Java 24 nằm ở đâu trong lộ trình Java?

Từ Java 10, hệ sinh thái OpenJDK đi theo **lịch phát hành dựa trên thời gian**: hai feature release mỗi năm, thông thường vào **tháng 3** và **tháng 9**. Một khả năng chưa sẵn sàng vào kỳ phát hành có thể được hoàn thiện ở kỳ tiếp theo; không cần chờ nhiều năm để mọi tính năng ra mắt cùng một bản LTS.

| Phiên bản | Thời điểm phát hành | Loại theo lộ trình Oracle | Vai trò trong lộ trình |
|---|---|---|---|
| Java 21 | 09/2023 | **LTS** | Mốc LTS trước chuỗi Java 22–24. |
| Java 22 | 03/2024 | Non-LTS | Bản tính năng tiếp nối Java 21. |
| Java 23 | 09/2024 | Non-LTS | Bản tính năng ngay trước Java 24. |
| **Java 24** | **18/03/2025** | **Non-LTS** | Mốc chuẩn hóa và cải tiến nhiều khả năng quan trọng, nhưng hỗ trợ thương mại thông thường của Oracle chỉ đến 09/2025. |
| **Java 25** | **16/09/2025** | **LTS** | Mốc LTS tiếp theo; lựa chọn có vòng đời bảo trì dài hơn cho các dự án mới. |
| Java 26 | 17/03/2026 | Non-LTS | Bản tính năng tiếp theo Java 25. |
| **Java 27** | **15/09/2026** | **Non-LTS** | Bản tính năng mới nhất tại thời điểm cập nhật bài. |
| Java 28 và 29 | Dự kiến 03/2027 và 09/2027 | Dự kiến non-LTS và **LTS** | Kế hoạch tương lai, có thể thay đổi theo thông báo chính thức. |

Hai điều quan trọng thường bị hiểu nhầm:

- **“Mới nhất” khác “LTS mới nhất”.** Vào ngày 29/11/2026, bản tính năng mới nhất là Java 27, trong khi bản LTS mới nhất là Java 25.
- **“Không LTS” khác “chưa ổn định”.** Java 24 có những API đã trở thành chính thức; tính ổn định của một API phải xét theo **trạng thái từng JEP/API**, không suy ra từ nhãn LTS của cả bản phát hành.

Lịch phát hành và nhãn LTS có thể thay đổi trong tương lai; khi áp dụng cho dự án mới, luôn tra lại [Oracle Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html) và trang phiên bản JDK của nhà cung cấp bạn sử dụng.

## 4. Vì sao Java 24 không LTS ảnh hưởng đến triển khai?

Theo **Oracle Java SE Support Roadmap, cập nhật 20/10/2026**, Java 24 thuộc nhóm **Java 22–24 non-LTS** và đã kết thúc **Premier Support vào tháng 09/2025**. Với chính sách của Oracle, một bản non-LTS sẽ được bản feature release kế tiếp thay thế trong lộ trình hỗ trợ thông thường; bản LTS tiếp tục nhận bảo trì theo thời hạn riêng, ngay cả khi các feature release mới ra đời.

Tác động khi lập kế hoạch kỹ thuật:

1. **Ứng dụng production cần chuỗi bản vá rõ ràng.** Không nên triển khai mới JDK 24 chỉ vì có API phù hợp khi nhánh JDK 24 của Oracle đã qua chu kỳ hỗ trợ thông thường. Ưu tiên một nhánh còn được nhà cung cấp cập nhật bảo mật, thường là **JDK 25 LTS** cho dự án mới nếu hệ sinh thái phụ thuộc đã hỗ trợ; **JDK 21 LTS** vẫn có thể là lựa chọn hợp lý cho hệ thống đã được chuẩn hóa trên nhánh này và đang nhận cập nhật.
2. **Thử nghiệm tính năng mới vẫn có giá trị.** Nhóm nghiên cứu hoặc thư viện có thể dùng các feature release gần nhất để kiểm chứng API/JVM mới, rồi triển khai trên phiên bản có chính sách hỗ trợ đáp ứng yêu cầu sản phẩm.
3. **Thời gian hỗ trợ không đồng nhất giữa các nhà cung cấp.** Mốc trên là **chính sách Oracle JDK**, không phải ngày ngừng hoạt động của mọi bản dựng OpenJDK hoặc một lời bảo đảm cho mọi nhà cung cấp khác. Kiểm tra riêng lịch vá, gói hỗ trợ và giấy phép của bản dựng thực tế.
4. **JDK 24 vẫn chạy được không đồng nghĩa còn an toàn để vận hành.** Một runtime cũ có thể khởi động ứng dụng bình thường nhưng thiếu những bản sửa lỗi, bảo mật hoặc tương thích có trong nhánh được bảo trì.

Trong bối cảnh dịch vụ API xử lý giao dịch, lựa chọn JDK cần đặt câu hỏi: “Ai cung cấp bản vá cho runtime này trong thời gian hệ thống vận hành?” trước khi hỏi “Nó có chạy được tính năng mình muốn không?”.

## 5. Tính năng Java 24: xét trạng thái từng khả năng

Java 24 là một mốc đáng học vì nhiều tính năng của nó **tiếp tục có giá trị khi dùng JDK đời sau**. Tuy nhiên, cần phân biệt API ổn định với cơ chế thử nghiệm. Bảng dưới đây ghi **trạng thái tại thời điểm Java 24 phát hành**, không khẳng định mọi tính năng preview vẫn giữ nguyên trạng thái hoặc cú pháp trên Java 25–27.

| Khả năng xuất hiện ở Java 24 | JEP | Trạng thái trong JDK 24 | Ý nghĩa khi áp dụng hiện nay |
|---|---|---|---|
| **Stream Gatherers** | [JEP 485](https://openjdk.org/jeps/485) | API chính thức | Tự định nghĩa phép biến đổi trung gian của `Stream`; có thể tiếp tục sử dụng trên nhánh JDK mới có API này. |
| **Class-File API** | [JEP 484](https://openjdk.org/jeps/484) | API chính thức | Phân tích, tạo và biến đổi class file bằng API chuẩn thay vì dựa hoàn toàn vào API nội bộ JDK. |
| **Synchronize Virtual Threads without Pinning** | [JEP 491](https://openjdk.org/jeps/491) | Cải tiến JVM chính thức | Giảm tình huống virtual thread bị ghim (*pinning*) vào platform thread khi chặn trong `synchronized`; cần đo lại hiệu năng với tải thực tế. |
| **Ahead-of-Time Class Loading & Linking** | [JEP 483](https://openjdk.org/jeps/483) | Khả năng JVM chính thức | Dùng bộ nhớ đệm lớp đã nạp/liên kết để cải thiện khởi động; hiệu quả phụ thuộc cấu hình, giai đoạn tạo cache và loại ứng dụng. |
| **ML-KEM và ML-DSA hậu lượng tử** | [JEP 496](https://openjdk.org/jeps/496), [JEP 497](https://openjdk.org/jeps/497) | Triển khai thuật toán mật mã chính thức | Có thêm nền tảng xây dựng giải pháp mật mã chống lại một số mối đe dọa từ máy tính lượng tử; phải thiết kế giao thức, quản lý khóa và kiểm thử tương tác. |
| **Scoped Values; Structured Concurrency** | [JEP 487](https://openjdk.org/jeps/487), [JEP 499](https://openjdk.org/jeps/499) | Lần preview thứ tư ở JDK 24 | Không mặc định coi API/cú pháp preview của Java 24 là hợp đồng ổn định; tra trạng thái và tài liệu ở JDK đích. |
| **Key Derivation Function API** | [JEP 478](https://openjdk.org/jeps/478) | Preview | Tính năng mật mã ở giai đoạn đánh giá; kiểm tra trạng thái tại bản JDK dùng trong thực tế. |
| **Vector API** | [JEP 489](https://openjdk.org/jeps/489) | Lần incubator thứ chín | API còn có thể thay đổi; cần kiểm chứng module, cấu hình và tính tương thích. |
| **Compact Object Headers** | [JEP 450](https://openjdk.org/jeps/450) | Experimental | Khả năng tối ưu JVM thử nghiệm, thường cần tùy chọn cụ thể; không nên mặc định suy ra cải thiện trên mọi workload. |

### Phân biệt trạng thái để không chọn sai công nghệ

- **API/tính năng chính thức (*final*)**: đã được đưa vào nền tảng/bản JDK tương ứng ở trạng thái chính thức; vẫn phải kiểm tra phiên bản tối thiểu, tính tương thích và điều kiện sử dụng.
- **Preview**: cho phép trải nghiệm, phản hồi và phát triển trước khi chốt thiết kế; có thể thay đổi giữa các bản phát hành. Việc biên dịch/chạy dùng preview phải tuân theo quy tắc `--enable-preview` của **chính phiên bản JDK tương ứng**.
- **Incubator**: API được đưa vào module ươm tạo để lấy phản hồi; tên API, module và sự hiện diện của nó có thể thay đổi.
- **Experimental/tùy chọn JVM**: thường phục vụ đánh giá hiệu năng hoặc tính khả thi; phải kiểm tra cờ bật, phạm vi hỗ trợ và kết quả đo.

**Ví dụ quan trọng:** JEP 496 và 497 bổ sung thuật toán ML-KEM/ML-DSA, **không** có nghĩa mọi kết nối TLS của ứng dụng Java 24 tự động trở thành “hậu lượng tử”. Lựa chọn bộ thuật toán, hỗ trợ của bên đối tác, giao thức và cấu hình bảo mật vẫn cần được kiểm chứng riêng.

Ngoài các tính năng mới, bản phát hành cũng có thể **loại bỏ hoặc cảnh báo** những cơ chế cũ. Ví dụ, [JEP 486](https://openjdk.org/jeps/486) đã vô hiệu hóa vĩnh viễn khả năng bật Security Manager trong JDK 24. Vì vậy, đọc release notes và thử nghiệm các thư viện phụ thuộc cũng quan trọng như học API mới; không nên xây giải pháp mới dựa trên Security Manager.

## 6. Ví dụ thực hành: dùng tính năng xuất hiện ở Java 24 trên JDK LTS mới hơn

`Stream.gather(...)` và `Gatherers` trở thành API chính thức ở Java 24. Ta có thể học và sử dụng API này bằng **JDK 25 LTS hoặc JDK mới hơn có hỗ trợ**, thay vì buộc runtime production phải dừng ở Java 24.

```java
import java.util.stream.Gatherers;
import java.util.stream.Stream;

public class WindowDemo {
    public static void main(String[] args) {
        var groups = Stream.of(10, 20, 30, 40, 50)
                .gather(Gatherers.windowFixed(2))
                .toList();

        System.out.println(groups); // [[10, 20], [30, 40], [50]]
    }
}
```

Lưu thành `WindowDemo.java`. Trên môi trường đã cài **JDK 25 hoặc JDK 27**, kiểm tra phiên bản và biên dịch hướng tới Java 25:

```bash
java -version
javac -version
javac --release 25 WindowDemo.java
java WindowDemo
javap -verbose WindowDemo
```

Kết quả chính của chương trình là `[[10, 20], [30, 40], [50]]`. Trong thông tin `javap -verbose`, class biên dịch với `--release 25` có **major version 69**. Nếu mã sử dụng `Gatherers` mà bạn thay bằng `javac --release 21 WindowDemo.java`, việc biên dịch sẽ **không thành công** vì API này chưa tồn tại trong Java 21. Từ đó thấy rằng:

1. **JDK biên dịch**, **phiên bản API/bytecode đích** (`--release`) và **JDK chạy** là ba lựa chọn liên quan nhưng không đồng nhất.
2. `--release N` kiểm tra cả mức ngôn ngữ, API nền tảng khả dụng và định dạng bytecode mục tiêu; nó không thể “mang” API mới của Java 24 về Java 21.
3. Bytecode tạo cho Java 25 (major 69) không chạy được trực tiếp trên JVM Java 21. Ngược lại, các JVM mới thường có khả năng tải bytecode phiên bản cũ trong phạm vi được đặc tả hỗ trợ, nhưng vẫn cần kiểm thử thư viện và hành vi thực tế.

> **Lưu ý với preview:** Không dùng `--enable-preview` trên JDK 27 để kỳ vọng biên dịch nguyên trạng tính năng preview của JDK 24. Preview là cơ chế theo **phiên bản phát hành đang biên dịch/chạy**; khi nâng JDK, phải đối chiếu lại API, cú pháp và JEP của bản đích.

## 7. Chọn phiên bản JDK cho các tình huống thực tế

| Tình huống | Cách ra quyết định phù hợp | Cần xác minh |
|---|---|---|
| Dự án web/backend mới cần Stream Gatherers và chạy lâu dài | Đánh giá **JDK 25 LTS đã cập nhật bản vá** thay cho triển khai mới JDK 24. | Framework, build plugin, container base image, driver, thư viện và chính sách nhà cung cấp. |
| Dịch vụ đang ở JDK 21 LTS và chưa cần API mới | Có thể tiếp tục **JDK 21 còn được hỗ trợ**, cài bản cập nhật thích hợp và lên kế hoạch kiểm thử JDK 25. | Bản vá bảo mật, tương thích vận hành và chi phí nâng cấp. |
| Thư viện phải hỗ trợ người dùng Java 21 | Biên dịch và kiểm tra tương thích ở `--release 21`; không sử dụng trực tiếp API chỉ có từ 24 trong phần mã dùng chung. | CI trên runtime tối thiểu và runtime cao hơn, phụ thuộc chuyển tiếp, bytecode phát hành. |
| Hệ thống virtual threads bị nghẽn quanh `synchronized` | Kiểm tra cải tiến từ JEP 491 trên nhánh JDK đang được hỗ trợ, đo throughput, latency và profile khóa. | Các nguồn pinning khác (nếu có), thư viện native, profile tải thực tế. |
| Prototype dùng Scoped Values hoặc Structured Concurrency preview trong JDK 24 | Rà soát lại thiết kế và API trên JDK đích trước khi chuyển production. | Trạng thái JEP tại phiên bản mới, thay đổi chữ ký API và chế độ bật preview. |
| Công cụ thao tác bytecode hoặc ứng dụng mật mã | Xem xét Class-File API hay ML-KEM/ML-DSA theo yêu cầu thực tế thay vì mặc định sử dụng thư viện/cơ chế nội bộ cũ. | Tính tương thích class file, provider mật mã, chuẩn giao thức và kiểm thử tích hợp. |

### Quy trình nâng cấp gọn, có thể lặp lại

1. **Xác định hiện trạng:** ghi lại JDK của build, test và runtime; phiên bản các dependency, hệ điều hành, container, cờ JVM và chính sách cập nhật.
2. **Chọn JDK đích còn được bảo trì:** với nhu cầu LTS, cân nhắc Java 25 và thời hạn hỗ trợ của nhà cung cấp. Giữ phiên bản tối thiểu mà sản phẩm thật sự cần, tránh nâng chỉ để tăng số phiên bản.
3. **Kiểm tra tương thích:** chạy CI, test đơn vị/tích hợp/hồi quy, phân tích dependency bằng `jdeps`, kiểm tra API deprecated bằng `jdeprscan`; đọc các thay đổi *removed/deprecated/behavioral* trong release notes của các phiên bản đi qua.
4. **Kiểm chứng tính năng theo trạng thái:** API chuẩn có trên phiên bản đích chưa, preview/incubator đã thay đổi ra sao, cờ JVM còn hiệu lực không; đối với AOT, virtual threads và GC phải đo trên workload thật.
5. **Triển khai theo giai đoạn:** chạy thử môi trường staging, có thể canary, quan sát bộ nhớ, độ trễ, CPU, lỗi ứng dụng và chuẩn bị khả năng quay lại runtime đã được kiểm thử.

### Những nhận định cần tránh

- “Java 24 không LTS nên **mọi API** trong Java 24 đều là thử nghiệm” → **Sai**: `Stream Gatherers`, `Class-File API` là chính thức từ Java 24.
- “Java 24 hết Premier Support nghĩa là **mọi bản dựng** Java 24 đều dừng chạy hoặc mọi nhà cung cấp ngừng hỗ trợ cùng ngày” → **Sai**: cần phân biệt thực thi kỹ thuật với vòng đời và điều khoản hỗ trợ của từng bản dựng.
- “JDK 27 mới nhất nên luôn tốt nhất cho mọi production” → **Không đủ cơ sở**: yêu cầu ổn định, tương thích, tuân thủ và vòng đời bảo trì quyết định lựa chọn.
- “`--release 21` cho phép dùng API Java 24 nhưng vẫn chạy trên Java 21” → **Sai**: trình biên dịch giới hạn API theo phiên bản đích.

## 8. Tự kiểm tra kiến thức

1. **Vì sao Java 24 là mốc kỹ thuật đáng học dù không còn trong chu kỳ Premier Support thông thường của Oracle?** Gợi ý: phân biệt thời điểm API chính thức xuất hiện với tuổi thọ của bản runtime cụ thể.
2. **Đội ngũ cần `Gatherers` nhưng khách hàng chỉ chạy JDK 21 thì có những phương án nào?** Gợi ý: thay đổi baseline runtime, viết giải pháp thay thế tương thích Java 21 hoặc tách phần mã theo các phiên bản hỗ trợ.
3. **Tại sao không được suy ra “kết nối mạng tự an toàn trước máy tính lượng tử” chỉ từ việc JDK có ML-KEM/ML-DSA?** Gợi ý: phân biệt thuật toán có sẵn với giao thức và cấu hình sử dụng thuật toán.
4. **Nếu một ví dụ Structured Concurrency viết cho Java 24 không biên dịch trên JDK 27, hướng xử lý đúng là gì?** Gợi ý: tra trạng thái JEP/API ở bản đích, sửa theo API hiện hành và kiểm thử lại.

## 9. Nguồn tham khảo chính thức và thời điểm hiệu lực

- [Oracle — JDK 24 Release Notes](https://www.oracle.com/java/technologies/javase/24-relnote-issues.html), phát hành **18/03/2025**: xác nhận ngày phát hành, các JEP trong JDK 24, trạng thái preview/incubator/experimental và thay đổi tương thích.
- [Oracle — Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html), **cập nhật 20/10/2026**, đối chiếu ngày **29/11/2026**: phân loại non-LTS/LTS, hỗ trợ Java 24 đến 09/2025, Java 25 LTS và lộ trình phát hành tiếp theo. **Thời hạn này áp dụng cho sản phẩm Oracle theo các điều kiện nêu tại trang nguồn.**
- [Oracle — Java JDK License FAQ](https://www.oracle.com/java/technologies/javase/jdk-faqs.html): phân biệt giấy phép Oracle JDK/OpenJDK và không suy ra quyền sử dụng hay quyền nhận bản vá chỉ từ tên phiên bản.
- [OpenJDK — JEP 322: Time-Based Release Versioning](https://openjdk.org/jeps/322): nền tảng mô hình đánh số phiên bản và phát hành dựa trên thời gian.
- [Oracle — Java SE 24 API Documentation](https://docs.oracle.com/en/java/javase/24/docs/api/): tra chính xác API đã có trong Java 24; đối chiếu thêm tài liệu API của JDK **thực tế đang dùng** khi nâng cấp.

**Kết luận thực hành:** Hãy xem Java 24 như một mốc quan trọng trong quá trình tiến hóa của Java SE, học các cải tiến đã trở thành chính thức ở mốc này, và chọn **JDK còn được hỗ trợ, được cập nhật bảo mật và tương thích với ứng dụng** để triển khai hiện nay.
