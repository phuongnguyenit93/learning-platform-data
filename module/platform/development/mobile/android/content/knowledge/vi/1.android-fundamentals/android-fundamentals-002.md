# Theo dõi đường đi từ mã Kotlin qua bytecode và DEX đến ART

## 1. Vì sao cần hiểu đường đi của mã Android?

Khi xây dựng ứng dụng Android bằng Kotlin, lập trình viên viết những biểu thức như điều kiện, vòng lặp, lời gọi hàm, thao tác trạng thái trong ViewModel hoặc giao diện Jetpack Compose. Thiết bị Android không chạy trực tiếp tệp nguồn **.kt**. Mã được biên dịch, chuyển đổi thành dạng thích hợp cho Android, đóng gói vào ứng dụng, rồi được **Android Runtime (ART)** nạp và thực thi.

Hiểu đường đi này giúp trả lời những câu hỏi thực tế:

- Vì sao một hàm viết rất ngắn trong Kotlin lại xuất hiện nhiều lệnh khi xem mã biên dịch?
- Vì sao APK có các tệp **classes.dex**, đôi khi có thêm **classes2.dex**, thay vì chỉ có các tệp **.class**?
- Vì sao mã xem được trong bản debug khác bản release sau khi tối ưu bằng R8?
- Vì sao lần chạy đầu và các lần chạy sau có thể có đặc điểm hiệu năng khác nhau?
- Làm thế nào lần ngược từ một hàm Kotlin sang bytecode, DEX và hoạt động quan sát được trên thiết bị?

Bài học thuộc chương **Nền tảng Android** của lộ trình **Xây dựng ứng dụng Android bằng Kotlin và Jetpack Compose**. Kiến thức này là nền để đọc mã do compiler sinh ra cho Compose, hiểu luồng xử lý của ViewModel, mã truy cập Room, cũng như tác vụ WorkManager. Việc dữ liệu có được đồng bộ khi mất mạng hay không phụ thuộc kiến trúc và mã ứng dụng; chuỗi biên dịch không tự tạo ra khả năng đồng bộ.

### Kết quả học tập

Sau bài này, bạn có thể:

1. Mô tả đúng chuỗi **Kotlin → JVM bytecode → DEX → ART** và phân biệt các công cụ tham gia.
2. Theo dõi một hàm cụ thể từ mã nguồn đến các biểu diễn trung gian.
3. Dùng Android Studio, công cụ xem bytecode và APK Analyzer để kiểm tra sản phẩm build.
4. Giải thích sự khác biệt giữa **interpreter**, **JIT** và **AOT** trong ART.
5. Tránh những kết luận sai thường gặp khi phân tích hiệu năng và mã sinh ra.

## 2. Bản đồ tổng thể: từ máy phát triển đến thiết bị

~~~mermaid
flowchart TD
    A["Mã Kotlin (.kt)"] --> B["Kotlin compiler cho JVM<br/>và compiler plugin nếu có"]
    J["Mã Java (.java), nếu có"] --> C["javac"]
    B --> D["JVM bytecode (.class)"]
    C --> D
    D --> E{"Cấu hình build"}
    E -->|"Thông thường, bản debug"| F["D8: chuyển sang DEX<br/>và desugaring"]
    E -->|"Bật thu gọn/tối ưu mã"| G["R8: thu gọn, tối ưu,<br/>đổi tên và tạo DEX"]
    F --> H["classes.dex, classes2.dex..."]
    G --> H
    H --> I["APK hoặc các APK sinh từ AAB"]
    I --> K["Cài đặt và nạp ứng dụng trên Android"]
    K --> L["ART: xác minh, nạp lớp,<br/>thực thi mã DEX"]
    L --> M["Thông dịch / JIT / AOT<br/>tùy thiết bị, cấu hình và profile"]
    M --> N["Lệnh máy chạy trên CPU"]
    R["Resources, Manifest, assets,<br/>thư viện native (.so)"] --> I
~~~

**Điểm mấu chốt:** có hai giai đoạn khác nhau.

- **Build trên máy phát triển:** compiler Kotlin tạo JVM bytecode; D8 hoặc R8 tạo DEX; Android Gradle Plugin (AGP) điều phối các bước để đóng gói ứng dụng.
- **Chạy trên thiết bị:** ART dùng mã DEX của ứng dụng, cùng những kết quả biên dịch đã có hoặc được tạo ra trên thiết bị, để thực thi. ART có thể thông dịch DEX, JIT-compile hoặc sử dụng mã đã AOT-compile.

Sơ đồ là mô hình khái niệm. Số lượng task Gradle, thư mục trung gian, thứ tự tối ưu và hình thức đóng gói thực tế thay đổi theo phiên bản công cụ cũng như cấu hình dự án.

### Phân biệt các dạng mã

| Dạng | Nằm ở đâu | Ai tạo ra hoặc xử lý | Cần ghi nhớ |
| --- | --- | --- | --- |
| Mã nguồn Kotlin | Tệp **.kt** trong dự án | Lập trình viên, Kotlin compiler | Dễ đọc và sửa, không phải biểu diễn mà ART trực tiếp thực thi. |
| JVM bytecode | Tệp **.class** hoặc JAR chứa class | Kotlin/JVM compiler; **javac** với mã Java | Dùng bộ lệnh và mô hình ngăn xếp (stack) của JVM. |
| DEX bytecode | **classes.dex**, có thể gồm nhiều tệp | D8/R8 | Dùng bộ lệnh dựa trên thanh ghi (register), phù hợp Android Runtime. |
| Mã máy đã biên dịch | Bộ nhớ hoặc artifact tối ưu của ART | JIT/AOT compiler của ART | Phụ thuộc CPU, phiên bản Android, profile và cấu hình biên dịch. |

**DEX không đồng nghĩa với mã máy của CPU.** DEX là định dạng bytecode do Android Runtime hiểu; ART có thể dịch những phần thích hợp thành mã máy khi chạy hoặc trước lúc chạy.

## 3. Theo dõi một hàm Kotlin có thể kiểm chứng

Xét một phép tính đơn giản, có thể xuất hiện trong ViewModel của ứng dụng học tập: hiển thị tỷ lệ hoàn thành bài học.

~~~kotlin
package com.example.learning

class LessonProgress {
    fun percent(completed: Int, total: Int): Int {
        if (total <= 0) return 0
        return completed * 100 / total
    }
}
~~~

Với **completed = 3**, **total = 5**, kết quả là **60**. Với **total = 0**, nhánh điều kiện trả về **0** để tránh chia cho 0. Phép toán chia số nguyên bỏ phần thập phân: **1 × 100 / 3 = 33**.

Ví dụ ưu tiên sự dễ quan sát: trong sản phẩm thực tế, cần xác định thêm quy tắc chặn tỷ lệ ngoài 0–100 và cân nhắc tràn số khi nhân các số nguyên rất lớn.

### Bước A — Kotlin compiler tạo JVM bytecode

Kotlin compiler ở đích JVM biên dịch lớp **LessonProgress** thành class JVM. Dạng lệnh có thể quan sát bằng **javap** hoặc tính năng hiển thị Kotlin bytecode của IDE.

Sau đây là **minh họa rút gọn**, mô tả ý nghĩa bytecode của phương thức, không cam kết trùng từng dòng với đầu ra của một phiên bản compiler cụ thể:

~~~text
public final int percent(int, int);
  iload_2
  ifgt L_valid
  iconst_0
  ireturn
L_valid:
  iload_1
  bipush 100
  imul
  iload_2
  idiv
  ireturn
~~~

Giải thích:

- **iload_2** đọc tham số **total**; **ifgt** phân nhánh nếu **total > 0**.
- **iconst_0** và **ireturn** trả về 0 khi tổng số bài không hợp lệ.
- **iload_1**, **bipush 100**, **imul**, **idiv** thực hiện phép nhân rồi chia số nguyên.
- Với phương thức instance kiểu này, vị trí local 0 thường giữ **this**, local 1 là **completed**, local 2 là **total**.
- Các lệnh trên vận hành theo mô hình stack của JVM; thứ tự chi tiết có thể thay đổi do compiler hoặc tối ưu.

Đối với Kotlin có lambda, suspend function, default argument, property hoặc lời gọi cần kiểm tra null, đầu ra có thể chứa lớp/phương thức trợ giúp, state machine, các phép kiểm tra và annotation metadata. **Một dòng Kotlin không nhất thiết tương đương một lệnh bytecode.**

### Bước B — D8 hoặc R8 chuyển JVM bytecode thành DEX

Trên Android, **D8** nhận các class JVM và chuyển thành bytecode DEX. Nó cũng tham gia **desugaring**: chuyển đổi một số cấu trúc ngôn ngữ thành hình thức phù hợp với các phiên bản Android cần hỗ trợ. Nếu ứng dụng bật thu gọn và tối ưu mã, **R8** có thể thực hiện thêm loại bỏ mã không dùng, tối ưu hóa và đổi tên, rồi sinh DEX.

Đoạn dưới là **mã smali minh họa tương đương về hành vi** với hàm Kotlin ở trên, không phải cam kết về đầu ra chính xác của D8/R8:

~~~smali
.method public final percent(II)I
    .registers 4

    if-gtz p2, :valid
    const/4 v0, 0x0
    return v0

:valid
    mul-int/lit8 v0, p1, 0x64
    div-int/2addr v0, p2
    return v0
.end method
~~~

Cách đọc:

- **p0** là đối tượng nhận phương thức; **p1** là **completed**, **p2** là **total**.
- **v0** là thanh ghi tạm giữ kết quả.
- **if-gtz** chuyển sang nhánh tính toán nếu **total > 0**.
- **mul-int/lit8**, **div-int/2addr**, **return** lần lượt nhân, chia và trả kết quả.
- **.registers 4** là khai báo tổng số thanh ghi trong đoạn minh họa này.

Khác với cách mô tả bằng các lệnh **iload**, **imul**, **idiv** trên JVM stack, các lệnh DEX thường nêu trực tiếp các thanh ghi nguồn và đích. Thực tế, tên thanh ghi, số thanh ghi, nhãn, cấu trúc nhánh hoặc toàn bộ phương thức đều có thể thay đổi sau tối ưu.

### Bước C — DEX nằm trong gói ứng dụng

Khi build APK, các tệp DEX được đóng gói cùng AndroidManifest, resources và những thành phần cần thiết khác. Một ứng dụng có nhiều class có thể sinh **classes.dex**, **classes2.dex** và các tệp DEX bổ sung (multidex).

Nếu phát hành bằng **Android App Bundle (.aab)**, thiết bị không cài trực tiếp AAB như một APK thông thường. Google Play hoặc công cụ triển khai tạo các APK cần thiết từ bundle; mã DEX nằm trong những APK phù hợp được cài.

Không nhầm các thành phần sau với DEX:

- **res/** và **resources.arsc** chứa tài nguyên Android đã được xử lý, không phải tập lệnh của hàm Kotlin.
- **assets/** chứa dữ liệu tùy ứng dụng.
- **lib/*.so** là thư viện native, thường do C/C++ hoặc công cụ khác tạo ra; chúng không phải DEX.
- Metadata, manifest, chữ ký và các cấu phần đóng gói không thay thế vai trò của ART.

### Bước D — ART nạp và thực thi trên thiết bị

Khi ứng dụng được khởi động, hệ thống tạo hoặc sử dụng tiến trình ứng dụng, nạp các thành phần cần thiết, rồi thực thi mã qua ART. ART xử lý lớp và phương thức trong DEX, thực hiện xác minh và có thể sử dụng mã đã tối ưu, tùy trạng thái biên dịch của ứng dụng.

Dù bạn chạy hàm **percent(3, 5)** từ một ViewModel, một button trong Compose hoặc một lớp xử lý dữ liệu, phép tính cuối cùng vẫn cho kết quả **60**. Đường đi để thực thi có thể là mã DEX được thông dịch hoặc mã máy được biên dịch từ trước hay trong lúc chạy. **Không thể chỉ nhìn kết quả UI mà kết luận ART đã chọn JIT hay AOT.**

## 4. ART thực thi DEX bằng cách nào?

**Android Runtime (ART)** là môi trường thực thi được quản lý cho ứng dụng Android. ART quản lý nhiều phần quan trọng như nạp lớp, cấp phát bộ nhớ, thu gom rác và thực thi phương thức. Với một phương thức, ba cơ chế thực thi chính cần phân biệt là:

| Cơ chế | Khi nào và cách hoạt động | Đặc trưng |
| --- | --- | --- |
| **Interpreter** (thông dịch) | Đọc và thực hiện lệnh DEX qua bộ thông dịch. | Có thể chạy mà chưa cần biên dịch phương thức đó sang mã máy từ trước. |
| **JIT — Just-in-Time** | Biên dịch một số phương thức hoặc đoạn mã khi ứng dụng đang chạy, dựa trên hoạt động quan sát được. | Có thể cải thiện tốc độ cho đường chạy được dùng nhiều; tốn tài nguyên biên dịch trong lúc chạy. |
| **AOT — Ahead-of-Time** | Biên dịch mã trước khi nó được thực thi trong một lần chạy, thường nhờ dữ liệu profile hoặc chính sách của hệ thống. | Giảm phần việc biên dịch ở thời điểm cần chạy; cần dung lượng và thời gian biên dịch. |

Kể từ Android 7, ART sử dụng phối hợp **thông dịch, JIT và AOT** theo cấu hình và tình trạng ứng dụng. Vì thế, phát biểu “ART luôn dịch toàn bộ ứng dụng sang mã máy lúc cài đặt” là sai với Android hiện đại.

Một chuỗi thường gặp có thể được hiểu như sau:

1. Ứng dụng được cài, ART có thể nhận **profile** được phân phối kèm ứng dụng hoặc từ hệ thống phát hành, và AOT-compile một số phương thức nếu có cơ chế hỗ trợ thích hợp.
2. Khi ứng dụng chạy, mã chưa được AOT-compile có thể được thông dịch. Đường chạy được sử dụng nhiều có thể được JIT-compile.
3. ART thu thập dữ liệu sử dụng thành **profile**.
4. Trong những điều kiện nền phù hợp, ART có thể AOT-compile thêm mã theo profile để hỗ trợ những lần chạy sau.

Đây là vòng đời điển hình, **không phải lời hứa mọi thiết bị đều chạy đúng thứ tự hoặc mọi phương thức đều trải qua cả ba cơ chế**. Kể từ Android 14, dịch vụ **ART Service** phụ trách hoạt động dexopt trên thiết bị cho ứng dụng; cách triển khai và chính sách có thể khác giữa các phiên bản.

### Baseline Profiles liên quan thế nào?

**Baseline Profile** liệt kê các đường chạy quan trọng, chẳng hạn khởi động, hiển thị màn hình đầu tiên, điều hướng hoặc cuộn danh sách. Khi được đóng gói và phân phối đúng cách, profile giúp ART nhận diện những phương thức nên biên dịch AOT sớm, giảm chi phí thông dịch/JIT trên đường tương tác quan trọng.

Đối với ứng dụng Jetpack Compose, đây là chủ đề liên quan trực tiếp đến độ mượt của màn hình. Tuy nhiên, **Baseline Profile không thay thế việc đo bằng công cụ profiling**: một ứng dụng vẫn có thể chậm do truy vấn Room sai chỗ, xử lý trên main thread, I/O, tái tổ hợp Compose quá mức hoặc công việc nền được điều phối không phù hợp.

## 5. Thực hành quan sát từ dự án Android Studio

Mục tiêu thực hành là **đưa ra bằng chứng quan sát được ở từng tầng**, thay vì dựa vào suy đoán từ tên một công cụ.

### Chuẩn bị

Tạo dự án Android dùng Kotlin (có thể là ứng dụng Jetpack Compose). Thêm lớp **LessonProgress** như ví dụ ở mục 3 vào package phù hợp; tùy chọn gọi phương thức từ một ViewModel hoặc từ sự kiện UI để quan sát đầu ra.

Dùng cấu hình **debug** ở lượt đầu để tránh việc R8 tối ưu mất phương thức cần tìm. Tên package, đường dẫn đầu ra và vị trí menu Android Studio có thể khác theo phiên bản dự án.

### Thao tác 1 — Xem Kotlin bytecode

1. Mở **LessonProgress.kt** trong Android Studio.
2. Tìm lệnh **Tools → Kotlin → Show Kotlin Bytecode** (tên hoặc vị trí menu có thể thay đổi theo phiên bản IDE), rồi chọn hiển thị bytecode. Nếu có chức năng decompile, xem đó là cách **ước lượng mã Java** từ bytecode, không phải mã Java gốc.
3. Tìm phương thức **percent** và các lệnh dùng cho điều kiện, phép nhân, phép chia.
4. Đối chiếu với mã Kotlin: nhánh **total <= 0**, phép tính **completed * 100 / total** và kết quả trả về.

Cách khác, sau khi build, tìm thư mục chứa **LessonProgress.class** và chạy **javap** từ JDK:

~~~text
javap -c -p -classpath <thu_muc_goc_chua_class> com.example.learning.LessonProgress
~~~

Tùy phiên bản Gradle/Kotlin/AGP, class có thể ở những thư mục trung gian khác nhau dưới **app/build/**. Tham số classpath phải trỏ tới **thư mục gốc của package**, không phải chính tệp .class. Trên Windows, dùng **.\gradlew.bat :app:assembleDebug** từ thư mục dự án nếu cần build bằng terminal.

**Bằng chứng cần lưu:** tên class, chữ ký phương thức và đoạn lệnh thể hiện điều kiện/phép toán.

### Thao tác 2 — Xem DEX trong APK

1. Build bản debug, chẳng hạn bằng **Build → Build APK(s)** hoặc task **:app:assembleDebug**.
2. Chọn **Build → Analyze APK** hoặc mở **APK Analyzer** trong Android Studio; chọn APK vừa build (thường ở **app/build/outputs/apk/debug/**).
3. Mở cây **classes.dex** (và các tệp DEX khác nếu có); tìm package, class và phương thức tương ứng.
4. Dùng tính năng **Show bytecode** của APK Analyzer để quan sát biểu diễn **smali** của phương thức.
5. Đối chiếu phép rẽ nhánh, phép nhân/chia và lời trả về với mã nguồn.

**Bằng chứng cần lưu:** tên tệp DEX, class/method tìm được và các lệnh DEX tương ứng. Nếu APK Analyzer không hiển thị đúng một phương thức như dự đoán, hãy kiểm tra build variant, package và tối ưu compiler trước khi kết luận rằng “mã đã biến mất”.

### Thao tác 3 — Chạy ứng dụng, xác nhận hành vi

Chạy ứng dụng trên emulator hoặc thiết bị Android, gọi hàm với các bộ dữ liệu sau:

| completed | total | Kết quả mong đợi | Lý do |
| ---: | ---: | ---: | --- |
| 3 | 5 | 60 | Tính 3 × 100 / 5. |
| 1 | 3 | 33 | Phép chia số nguyên lấy phần nguyên. |
| 4 | 0 | 0 | Trả về trước phép chia để tránh chia cho 0. |
| 0 | 8 | 0 | Không có bài nào hoàn thành. |

Quan sát bằng debugger, log hoặc test đơn vị đều được. **Debugger cho biết giá trị và đường gọi của mã**, chứ không tự chứng minh phương thức đã chạy bằng interpreter, JIT hay AOT.

Nếu cần đánh giá tốc độ, sử dụng **Android Studio Profiler**, trace hoặc công cụ benchmark phù hợp, cố định thiết bị, loại build và tình trạng warm-up. So sánh có kiểm soát nhiều lần chạy; tránh kết luận từ một lần đo.

### Thao tác 4 — So sánh debug và release

Sau khi đã tìm được hàm ở bản debug, có thể tạo **bản release đã bật minification/optimization bằng R8** để quan sát khác biệt. R8 có thể đổi tên, inline, gộp hoặc loại bỏ phương thức nếu phân tích cho thấy điều đó an toàn. Việc không thấy đúng tên **percent** trong DEX **không có nghĩa nghiệp vụ đã ngừng hoạt động**.

Nếu cần đối chiếu stack trace hoặc tên sau obfuscation, xem bản ánh xạ R8 (thường là **mapping.txt** khi công cụ được cấu hình tạo tệp này). Tránh so sánh máy móc số lệnh của bản debug với bản release rồi suy ra tốc độ thực tế.

### Bảng ghi nhận thực hành

| Tầng cần theo dõi | Câu hỏi cần trả lời | Công cụ/bằng chứng |
| --- | --- | --- |
| Kotlin source | Hàm nhận gì, trả gì, có nhánh nào? | Tệp **LessonProgress.kt**. |
| JVM bytecode | Có các lệnh phân nhánh và tính toán nào? | Kotlin Bytecode Viewer hoặc **javap -c**. |
| DEX | Class nằm trong tệp DEX nào, phép toán biểu diễn ra sao? | APK Analyzer / smali. |
| Thiết bị | Hàm chạy đúng với các bộ dữ liệu không? | Debugger, log, test. |
| ART/hiệu năng | Đường chạy quan trọng có thể tối ưu ở đâu? | Profiler, benchmark và dữ liệu profile; không suy đoán từ UI. |

## 6. Liên hệ với Compose, ViewModel, Room và WorkManager

Quy trình biên dịch cốt lõi vẫn áp dụng cho nhiều tầng kiến trúc Android, nhưng mỗi thư viện còn có cơ chế riêng:

- **Jetpack Compose:** compiler plugin xử lý các hàm **@Composable** và có thể tạo thêm tham số/lời gọi nội bộ phục vụ cơ chế composition. Vì vậy, chữ ký hoặc mã sinh ra có thể khác xa hình thức hàm Kotlin ban đầu. Đừng hiểu các cấu trúc do compiler sinh ra là lời gọi thủ công do lập trình viên viết.
- **ViewModel và luồng dữ liệu:** logic Kotlin trong ViewModel vẫn được biên dịch theo quy trình trên. **StateFlow**, coroutine và suspend function có thể sinh state machine cùng các lớp/lệnh hỗ trợ. ART thực thi mã đã biên dịch; nó không thay thế vòng đời ViewModel hay cơ chế phát trạng thái.
- **Room:** bộ xử lý mã của Room có thể sinh thêm lớp triển khai để truy vấn cơ sở dữ liệu. Mã Kotlin/Java được sinh ra cũng đi vào chuỗi biên dịch, nhưng tệp cơ sở dữ liệu SQLite và dữ liệu lưu trữ không phải DEX.
- **WorkManager:** code của Worker cũng được biên dịch thành DEX và ART thực thi khi hệ thống điều phối tác vụ. Việc trì hoãn/chạy lại công việc theo điều kiện thuộc cơ chế điều phối WorkManager và hệ thống Android, không phải tác dụng trực tiếp của D8, R8 hay JIT.

Ví dụ, với luồng **người học nhấn “Hoàn thành” → ViewModel cập nhật StateFlow → Compose vẽ lại → Room lưu tiến độ → WorkManager có thể đồng bộ sau khi có mạng**, mỗi đoạn logic là mã ứng dụng được biên dịch như trên. Tuy nhiên, **thời điểm công việc được chạy**, **luồng/thread thực thi**, **truy vấn dữ liệu** và **điều kiện đồng bộ** là những vấn đề runtime/kiến trúc riêng cần phân tích ngoài bytecode.

## 7. Những nhầm lẫn thường gặp

| Nhận định sai | Cách hiểu đúng |
| --- | --- |
| “Kotlin được dịch trực tiếp thành mã máy ARM ngay khi build APK.” | Đường chuẩn của mã Kotlin/JVM trên Android đi qua **.class** rồi **DEX**; ART có thể dùng thông dịch/JIT/AOT để thực thi trên CPU thiết bị. |
| “DEX chính là JVM bytecode.” | Cả hai là bytecode, nhưng là hai định dạng/bộ lệnh khác nhau: JVM thiên về stack, DEX thiên về register. |
| “AAB chứa đúng một APK được cài nguyên vẹn lên mọi thiết bị.” | AAB là định dạng phát hành; các APK thích hợp được tạo từ bundle để cài lên thiết bị. |
| “Mọi dòng Kotlin đều còn nguyên tên và cấu trúc trong DEX.” | Compiler và R8 có thể sinh, biến đổi, inline, gộp hoặc loại bỏ mã. |
| “D8 và ART là cùng một compiler.” | D8 tạo **DEX trong giai đoạn build**; ART nạp/thực thi DEX và có cơ chế biên dịch mã khi chạy hoặc trước khi chạy. |
| “ART luôn AOT-compile toàn bộ app lúc cài đặt.” | ART hiện đại phối hợp **interpreter, JIT, AOT**, chịu ảnh hưởng của profile và cấu hình. |
| “Nhìn hình thức bytecode là biết ngay chỗ gây chậm.” | Bytecode giúp hiểu biến đổi mã; kết luận hiệu năng cần đo trên thiết bị với workload và công cụ phù hợp. |
| “WorkManager chạy là do bytecode tự lên lịch.” | WorkManager/hệ thống quyết định lịch thực thi; DEX/ART chỉ là một phần của cơ chế chạy mã. |

## 8. Bài tập tự kiểm tra

### Đề bài

Cho hàm Kotlin sau trong một module Android:

~~~kotlin
fun nextPage(current: Int, last: Int): Int {
    return if (current < last) current + 1 else last
}
~~~

Không cần biết chính xác từng lệnh do compiler sinh ra, hãy trả lời:

1. Ở bước nào hàm được chuyển thành **.class**, và ở bước nào tạo ra **classes.dex**?
2. Nhánh **current < last** có thể được thể hiện bằng dạng thao tác nào trong JVM bytecode và DEX?
3. Nếu R8 inline **nextPage** vào hàm gọi, việc tìm không thấy tên hàm trong APK có chứng minh chức năng bị mất không?
4. Khi gọi **nextPage(4, 9)**, kết quả là gì? Khi gọi **nextPage(9, 9)**, kết quả là gì?
5. Nếu lần chạy sau nhanh hơn lần đầu, có đủ bằng chứng để quy mọi thay đổi cho JIT không?

### Tự đối chiếu

1. **Kotlin compiler/JVM backend** tạo mã **.class**; **D8/R8** chuyển các class thành mã **DEX** trong quá trình build ứng dụng.
2. Ở mức JVM, thường có thao tác nạp toán hạng rồi **so sánh/phân nhánh**; ở mức DEX, thao tác tương ứng sử dụng **lệnh so sánh/nhảy có điều kiện và thanh ghi**. Số lệnh cụ thể phụ thuộc compiler.
3. **Không.** Inline là một dạng tối ưu hóa có thể giữ nguyên hành vi mà không giữ nguyên hình thức phương thức trong DEX.
4. **nextPage(4, 9) = 5**; **nextPage(9, 9) = 9**.
5. **Không.** Cần xem thêm AOT/profile, warm-up, caching, I/O, GC, lịch hệ thống và điều kiện đo. JIT chỉ là một giả thuyết có thể kiểm chứng.

## 9. Tổng kết và tài liệu đọc thêm

Có thể ghi nhớ hành trình bằng một câu:

> **Kotlin source** được Kotlin compiler chuyển thành **JVM bytecode**; **D8/R8** chuyển sang **DEX** và đóng gói vào ứng dụng; **ART** nạp DEX và thực thi bằng thông dịch hoặc mã máy được JIT/AOT biên dịch tùy điều kiện.

Khi phân tích một lỗi, bắt đầu ở **source và runtime behavior**. Khi cần hiểu compiler đã biến đổi gì, quan sát **.class và DEX**. Khi cần kết luận về hiệu năng, đo trên thiết bị và xét tới **ART, profile, kiến trúc ứng dụng, I/O và trạng thái hệ thống**.

Nguồn tham khảo chính thức:

- [Android Developers — d8](https://developer.android.com/tools/d8): công cụ chuyển JVM bytecode thành DEX.
- [Android Developers — Analyze your build with the APK Analyzer](https://developer.android.com/studio/debug/apk-analyzer): xem cấu trúc APK và biểu diễn DEX/smali.
- [Android Open Source Project — Android runtime and Dalvik](https://source.android.com/docs/core/runtime): vai trò của ART và định dạng DEX.
- [Android Open Source Project — Configure ART](https://source.android.com/docs/core/runtime/configure): các chế độ biên dịch và cơ chế profile của ART.
- [Android Open Source Project — Implement ART JIT compiler](https://source.android.com/docs/core/runtime/jit-compiler): cách JIT phối hợp với bộ thông dịch và AOT.
- [Android Developers — Baseline Profiles overview](https://developer.android.com/topic/performance/baselineprofiles/overview): tối ưu các đường chạy quan trọng của ứng dụng.
- [Android Developers — Java 8+ API desugaring](https://developer.android.com/studio/write/java8-support): phân biệt desugaring tính năng ngôn ngữ và API.
