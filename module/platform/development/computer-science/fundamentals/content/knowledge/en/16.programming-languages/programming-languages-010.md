# Lựa chọn ngôn ngữ theo bài toán, môi trường và những đánh đổi

Một nhóm muốn xây nền tảng học lập trình. Giao diện chạy trong trình duyệt; máy chủ cung cấp API và chấm bài; một dịch vụ xử lý số lượng lớn dữ liệu học tập; thiết bị tại phòng thực hành lại có giới hạn RAM và CPU. Nếu hỏi “ngôn ngữ lập trình nào tốt nhất?”, có thể nhận được nhiều câu trả lời khác nhau, và mỗi câu trả lời đều chỉ đúng trong một số điều kiện.

Điểm quan trọng là: **không chọn ngôn ngữ chỉ theo mức độ nổi tiếng hay tốc độ của một ví dụ nhỏ**. Ngôn ngữ phù hợp phải cho phép hiện thực **đúng chức năng**, chạy được trên **môi trường đích**, đáp ứng **giới hạn tài nguyên** và để nhóm phát triển **xây dựng, kiểm thử, triển khai, bảo trì** với chi phí chấp nhận được.

Chẳng hạn, Python thuận tiện cho nhiều bài toán tự động hóa và phân tích dữ liệu nhờ hệ sinh thái thư viện; JavaScript hoặc TypeScript phù hợp khi cần tương tác với nền tảng web; Go thường được cân nhắc khi xây dịch vụ mạng; Java, Kotlin hay C# có thể phù hợp hệ thống doanh nghiệp; Rust được quan tâm khi cần kiểm soát tài nguyên và tính an toàn bộ nhớ; C/C++ vẫn quan trọng trong các hệ có yêu cầu đặc thù về thiết bị hoặc thư viện gốc. **Không ví dụ nào có nghĩa các ngôn ngữ kia không thể làm công việc tương tự.**

Bài học thuộc chương **Ngôn ngữ lập trình** của module **COMPUTER_SCIENCE_FUNDAMENTALS**. Nó vận dụng tư duy tính toán, biểu diễn thông tin, logic, thuật toán, cấu trúc dữ liệu và độ phức tạp để đưa ra quyết định kỹ thuật có căn cứ, đồng thời liên hệ cách chương trình hoạt động với hệ điều hành, mạng, cơ sở dữ liệu và bài toán thực tế.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Chuyển yêu cầu chung thành **điều kiện bắt buộc** và **tiêu chí đánh đổi** khi chọn ngôn ngữ.
2. Phân biệt **ngôn ngữ**, **trình biên dịch/thông dịch**, **runtime**, **framework** và **hệ sinh thái**.
3. Đánh giá độ phù hợp theo nền tảng: trình duyệt, di động, máy chủ, hệ điều hành, thiết bị nhúng, hệ thống dữ liệu và môi trường hạn chế.
4. Phân tích các tiêu chí **hiệu năng**, **bộ nhớ**, **độ trễ**, **khởi động**, **đồng thời**, **kiểu dữ liệu** và **độ an toàn** mà không dựa vào định kiến “biên dịch luôn nhanh”.
5. Giải thích đánh đổi giữa **tốc độ phát triển**, **năng lực nhóm**, **thư viện**, **triển khai** và **chi phí bảo trì**.
6. So sánh các ngôn ngữ qua những tình huống cụ thể, ghi rõ **giả định và giới hạn** của kết luận.
7. Thiết kế phép thử hoặc *proof of concept* để xác minh tiêu chí quan trọng trước khi chốt công nghệ.
8. Đề xuất phương án **kết hợp nhiều ngôn ngữ** khi một ngôn ngữ không phù hợp với mọi thành phần.

## 1. “Ngôn ngữ tốt nhất” là câu hỏi chưa đủ điều kiện

Hãy so sánh ba yêu cầu:

- **A:** Viết đoạn mã đọc tệp CSV, làm sạch dữ liệu và vẽ biểu đồ cho một nhóm nhỏ.
- **B:** Viết dịch vụ API phải xử lý lượng yêu cầu lớn, quan sát được độ trễ và dễ triển khai qua container.
- **C:** Viết firmware giao tiếp cảm biến, có bộ nhớ rất ít, yêu cầu làm việc gần phần cứng.

Ba bài toán đều là “lập trình”, nhưng cách đánh giá rất khác. Với A, thư viện sẵn có và tốc độ thử nghiệm có thể quan trọng nhất. Với B, khả năng quan sát, đồng thời, vận hành và hiệu năng thực tế nổi bật. Với C, công cụ cho vi điều khiển, kích thước chương trình, truy cập thiết bị và tính dự đoán được có thể là **điều kiện bắt buộc**.

### 1.1. Bài toán lựa chọn là bài toán nhiều tiêu chí

Ta có thể mô tả một phương án L bằng tập tiêu chí:

\[
\text{Fit}(L)=f(
\text{chức năng},
\text{môi trường},
\text{tài nguyên},
\text{an toàn},
\text{nhóm},
\text{vận hành}
).
\]

Đây là **mô hình khái niệm**, không phải công thức chuẩn có thể tính chính xác cho mọi dự án. Các tiêu chí có thể mâu thuẫn: một ngôn ngữ giúp xây bản thử nhanh nhưng có thể thiếu thư viện chuyên biệt cho phần cứng; một lựa chọn an toàn bộ nhớ có thể cần thêm thời gian để đào tạo nhóm.

### 1.2. Ưu tiên điều kiện bắt buộc trước khi chấm điểm

Ví dụ:

| Yêu cầu | Loại | Ý nghĩa |
| --- | --- | --- |
| Chương trình phải chạy trên vi điều khiển X với toolchain được hỗ trợ | **Bắt buộc** | Không đáp ứng thì loại, dù tiêu chí khác tốt |
| Hỗ trợ API hệ điều hành cần dùng | **Bắt buộc** | Cần SDK, runtime, quyền và khả năng triển khai |
| Giới hạn 64 MiB RAM | **Bắt buộc** nếu là ngưỡng cứng | Không thể “bù bằng điểm phổ biến” |
| Thời gian phát triển bản thử | **Đánh đổi** | Có thể ưu tiên cao nhưng không luôn quyết định |
| Độ dễ đọc và tuyển dụng | **Đánh đổi** | Ảnh hưởng bảo trì và đội ngũ |
| Tốc độ CPU trên một benchmark | **Bằng chứng phụ trợ** | Chỉ áp dụng cho workload và môi trường được đo |

**Quy tắc:** trước tiên kiểm tra tính khả thi, sau đó mới cân nhắc phương án “tốt hơn” trong những phương án **đủ điều kiện**.

## 2. Ngôn ngữ khác runtime, compiler và framework

Những khái niệm này thường bị trộn lẫn:

| Thành phần | Câu hỏi nó trả lời | Ví dụ |
| --- | --- | --- |
| **Ngôn ngữ** | Mã nguồn được viết và có ý nghĩa theo quy tắc nào? | Python, Rust, Java, JavaScript |
| **Compiler/transpiler** | Mã nguồn được chuyển sang biểu diễn nào? | Mã máy, bytecode, JavaScript |
| **Runtime/VM** | Chương trình được thực thi và quản lý tài nguyên thế nào? | CPython, JVM, .NET runtime, JavaScript engine |
| **Framework** | Có kiến trúc và tiện ích xây ứng dụng gì? | Web/API, UI, ORM, test framework |
| **Thư viện/SDK** | Có sẵn giao diện tới hệ thống/thuật toán nào? | HTTP, DB, xử lý số, thiết bị |
| **Toolchain** | Build, đóng gói, kiểm thử, debug và phát hành thế nào? | Compiler, package manager, debugger, CI |
| **Nền tảng đích** | Chương trình được phép chạy ở đâu? | Trình duyệt, điện thoại, Linux server, vi điều khiển |

### 2.1. Không chia thế giới thành “biên dịch nhanh” và “thông dịch chậm”

Một ngôn ngữ có thể có **nhiều cách hiện thực**. Một runtime có thể kết hợp thông dịch, bytecode, **JIT** và mã máy đã biên dịch trước (*ahead-of-time*). Một thư viện Python có thể thực hiện công việc nặng bằng mã native; một chương trình Java có thể được JIT tối ưu sau khi chạy; TypeScript thường được kiểm tra và chuyển thành JavaScript rồi thực thi trong môi trường JavaScript.

Vì vậy câu hỏi chính xác hơn là:

> “Với thuật toán, thư viện, runtime, phiên bản, phần cứng và cách triển khai đã chọn, phương án này có đáp ứng workload không?”

**Không suy hiệu năng chỉ từ nhãn “compiled” hoặc “interpreted”.** Cũng đừng nhầm một ngôn ngữ có type checker với việc mọi dữ liệu đến qua mạng đã được kiểm tra kiểu khi chạy.

### 2.2. Một ngôn ngữ có thể dùng trong nhiều môi trường

JavaScript là ngôn ngữ, không chỉ là “mã frontend”; nó còn chạy trên các runtime máy chủ. Rust có thể tạo chương trình native, thư viện hoặc mô-đun WebAssembly. Python có thể chạy ứng dụng web, script, tác vụ phân tích dữ liệu hoặc điều phối công cụ khác.

Điều cần kiểm tra là **bản triển khai cụ thể** có hỗ trợ môi trường và tính năng dự án cần không, chứ không chỉ hỏi “ngôn ngữ ấy có thể làm được không”.

## 3. Phát biểu rõ bài toán trước khi nhìn bảng so sánh

Một mô tả đầu vào cho quyết định công nghệ nên có:

1. **Kết quả cần tạo:** API, giao diện, firmware, chương trình nền, pipeline dữ liệu, thư viện.
2. **Môi trường thực thi:** browser, Android/iOS, Linux/Windows, cloud, edge, vi điều khiển.
3. **Dữ liệu và thao tác chủ đạo:** số bản ghi, độ dài khóa, tần suất truy vấn, số luồng I/O.
4. **Giới hạn chức năng:** độ chính xác số, định dạng thời gian, quyền truy cập, thiết bị cần điều khiển.
5. **Giới hạn phi chức năng:** độ trễ, thông lượng, RAM, thời gian khởi động, kích thước gói triển khai.
6. **Vận hành:** log, metric, tracing, debug, triển khai, rollback, hỗ trợ dài hạn.
7. **Nguồn lực:** kinh nghiệm nhóm, thời hạn, ngân sách, khả năng bảo trì và tuyển dụng.
8. **Tích hợp:** hệ thống kế thừa, API, DB, SDK phần cứng, định dạng dữ liệu.

### 3.1. Cùng một sản phẩm có nhiều workload

Một nền tảng học lập trình có thể có:

| Thành phần | Thao tác chủ đạo | Ràng buộc nổi bật |
| --- | --- | --- |
| Giao diện làm bài | Nhận thao tác, hiển thị, gọi API | Trình duyệt/thiết bị, trải nghiệm |
| API người học | Xác thực, tra bài, lưu kết quả | Độ trễ, an toàn, truy cập DB |
| Bộ chấm mã | Nhận mã, biên dịch/chạy trong môi trường cô lập | Cách ly, timeout, tài nguyên |
| Bộ tổng hợp báo cáo | Quét/nhóm dữ liệu lớn, vẽ chỉ số | Thư viện dữ liệu, I/O, batch |
| Agent thiết bị phòng lab | Đọc cảm biến/thiết bị ngoại vi | SDK thiết bị, RAM, quyền hệ điều hành |

Có thể dùng **nhiều ngôn ngữ** cho những thành phần này. Nhiều ngôn ngữ tạo thêm chi phí tích hợp, nhưng ép tất cả thành một ngôn ngữ cũng có thể làm một số thành phần khó triển khai hoặc vận hành hơn.

## 4. Môi trường chạy là bộ lọc đầu tiên

### 4.1. Trình duyệt web

Trình duyệt phổ biến thực thi **JavaScript** trực tiếp theo nền tảng web. **TypeScript** bổ sung lớp kiểu và công cụ kiểm tra ở giai đoạn phát triển, rồi thường được biên dịch/chuyển thành JavaScript để chạy.

**WebAssembly** cho phép triển khai các mô-đun được biên dịch từ những ngôn ngữ khác trong môi trường trình duyệt hỗ trợ. Tuy vậy tương tác DOM và API nền tảng vẫn cần cơ chế liên kết phù hợp; dùng WebAssembly không tự biến mọi ngôn ngữ thành lựa chọn thay thế hoàn toàn cho JavaScript trong mọi ứng dụng web.

Đánh giá thêm:

- Tính tương thích của browser cần hỗ trợ.
- Kích thước bundle, tốc độ tải và khởi tạo.
- Khả năng truy cập và hỗ trợ công cụ UI.
- Ranh giới bảo mật của trình duyệt.
- Cần chạy offline hay tích hợp thiết bị không.

### 4.2. Ứng dụng di động

Trên Android, Kotlin và Java là những lựa chọn quen thuộc với nền tảng và SDK. Trên iOS, Swift và Objective-C có hệ sinh thái native. Các giải pháp đa nền tảng như Dart/Flutter, Kotlin Multiplatform hoặc framework dựa trên JavaScript có thể giảm việc viết riêng từng giao diện, nhưng cần đánh giá:

- Tính năng native đặc biệt.
- Chi phí tích hợp SDK nhà cung cấp.
- Tính đồng nhất của UX, hiệu năng dựng hình.
- Khả năng debug và cập nhật hệ điều hành.
- Đội ngũ hiện có và kế hoạch bảo trì.

**“Một codebase” không có nghĩa mọi mã nền tảng đều biến mất.** Đôi khi vẫn phải viết plugin hoặc mô-đun native.

### 4.3. Máy chủ và dịch vụ backend

Nhiều ngôn ngữ có thể phục vụ HTTP/REST/gRPC, thao tác DB và xử lý công việc nền. Phần quyết định thường nằm ở:

- Framework có đáp ứng yêu cầu không?
- Mô hình đồng thời phù hợp I/O hay tính toán CPU?
- Runtime có yêu cầu RAM hoặc startup đáng kể không?
- Có thư viện kết nối DB, hàng đợi và hệ thống quan sát không?
- Build và deploy qua container hoặc môi trường tổ chức ra sao?

**Không có quy tắc “backend phải dùng ngôn ngữ X”.** Đánh giá phương án cụ thể trên dữ liệu và hạ tầng đích.

### 4.4. Hệ thống nhúng, driver và phần mềm gần phần cứng

Nếu chương trình chạy trên vi điều khiển không có hệ điều hành đầy đủ, phải kiểm tra trước:

- Kiến trúc CPU và toolchain hỗ trợ.
- Số byte flash/RAM cho phép.
- Cách truy cập thanh ghi, ngắt, DMA và thiết bị ngoại vi.
- Giới hạn thời gian đáp ứng, điện năng.
- Những đặc tính bộ nhớ và lỗi mà firmware có thể chịu được.

C/C++ thường có công cụ và SDK sâu rộng ở nhiều nền tảng nhúng; Rust có thể là lựa chọn trên những thiết bị với target, thư viện và toolchain phù hợp. **Không thể kết luận tất cả thiết bị đều hỗ trợ như nhau**, và ngôn ngữ an toàn bộ nhớ không tự bảo đảm chương trình đáp ứng thời hạn thực.

## 5. Chọn theo thao tác, dữ liệu và thuật toán trước khi chạy benchmark

Giả sử hệ thống cần tra một mã trong n phần tử. Nếu dùng danh sách và duyệt tuần tự, thời gian xấu nhất là **O(n)** phép so sánh. Nếu xây chỉ mục băm phù hợp, tra cứu có thể **O(1) trung bình/kỳ vọng**, đổi lại RAM và chi phí xây chỉ mục.

**Đổi ngôn ngữ mà không đổi thuật toán** thường không khắc phục được vấn đề bậc tăng trưởng. Ví dụ:

~~~python
def has_duplicate_quadratic(values: list[int]) -> bool:
    for i in range(len(values)):
        for j in range(i + 1, len(values)):
            if values[i] == values[j]:
                return True
    return False


def has_duplicate_hash(values: list[int]) -> bool:
    seen = set()
    for value in values:
        if value in seen:
            return True
        seen.add(value)
    return False
~~~

Với số nguyên có kích thước giới hạn và bảng băm hoạt động theo giả định thông thường:

- Hai vòng lặp: **O(n²)** thời gian xấu nhất, **O(1)** bộ nhớ phụ.
- `set`: **O(n)** thời gian kỳ vọng trong trường hợp phải xét cả n phần tử, **O(n)** bộ nhớ phụ khi các phần tử khác nhau.

Nếu chuyển hàm đầu từ Python sang một ngôn ngữ thực thi nhanh hơn mỗi phép so sánh, thuật toán vẫn có số cặp kiểm tra bậc hai. Trước khi tối ưu runtime, hãy **chọn thuật toán và cấu trúc dữ liệu phù hợp**.

### 5.1. Độ phức tạp không dự đoán chính xác mili giây

Cùng thuật toán O(n) có thể khác thời gian thật vì:

- Chi phí thao tác mỗi phần tử.
- JIT và tối ưu compiler.
- Đặc tính cache và cách bố trí bộ nhớ.
- Tính cục bộ dữ liệu.
- Chi phí cấp phát/thu gom.
- I/O, mạng, đồng thời và tải hệ thống.

**Phân tích độ phức tạp** cho biết xu hướng theo kích thước đầu vào; **benchmark** giúp đo triển khai cụ thể. Cần cả hai để tránh kết luận sai.

## 6. Hiệu năng: xác định mình cần tối ưu loại tốc độ nào

“Ngôn ngữ chạy nhanh” là nhận định quá chung. Nên hỏi:

| Chỉ tiêu | Ý nghĩa | Tình huống quan trọng |
| --- | --- | --- |
| **Throughput** | Công việc hoàn thành mỗi giây | Xử lý lô hoặc tải lớn |
| **Latency** | Thời gian một yêu cầu hoàn thành | API tương tác |
| **p95/p99 latency** | Độ trễ của phần đuôi phân phối | Cam kết trải nghiệm/độ ổn định |
| **Cold start** | Thời gian bắt đầu đáp ứng từ trạng thái chưa chạy | CLI, serverless, công cụ ngắn hạn |
| **CPU time** | Thời gian CPU thực sự làm việc | Tác vụ tính toán nặng |
| **Wall time** | Thời gian trôi qua người dùng quan sát | Ứng dụng có I/O, mạng |
| **Peak memory** | RAM cực đại đồng thời cần dùng | Thiết bị ít RAM, container |
| **Binary/deployment size** | Kích thước cần tải/lưu | Di động, edge, nhúng |

Một công việc batch có thể chấp nhận khởi động chậm nhưng cần thông lượng cao. Một API tương tác có thể ưu tiên p99. Một công cụ chạy mỗi lần vài mili giây có thể quan tâm thời gian khởi tạo runtime nhiều hơn hiệu suất vòng lặp dài.

### 6.1. Thuật toán và runtime ảnh hưởng nhau

Thao tác với vector số học có thể nhanh nhờ thư viện native/vectorized trong hệ sinh thái Python, dù vòng lặp Python thuần có chi phí cao hơn mã native trong một số trường hợp. Ngược lại, một dịch vụ viết ngôn ngữ có mã máy native vẫn có thể chậm vì đọc DB qua mạng quá nhiều lần.

Không thể xếp hạng ngôn ngữ dựa trên một benchmark “đếm từ 1 đến N” rồi áp kết luận cho mã hóa video, truy vấn DB, xử lý JSON hoặc machine learning.

### 6.2. Thời gian thực không chỉ là thời gian trung bình

Với một hệ yêu cầu phản ứng trong giới hạn chặt, cần xem **thời hạn xấu nhất** và khả năng phân tích thời gian thực:

- Có GC pause hoặc hoạt động runtime khó dự báo không?
- Hệ điều hành có khả năng lập lịch phù hợp không?
- Có thể cấp phát bộ nhớ động trong đường xử lý quan trọng không?
- Có thao tác I/O hoặc khóa có thời gian chờ không giới hạn không?

Một runtime có GC **không mặc nhiên bị loại khỏi mọi bài toán thời gian thực**, nhưng phải có bằng chứng về cấu hình và mức bảo đảm cần thiết. Ngược lại, ngôn ngữ không có GC **không tự bảo đảm** deadline nếu thuật toán hoặc hệ điều hành không đáp ứng.

## 7. Bộ nhớ và cách quản lý vòng đời đối tượng

Những lựa chọn ngôn ngữ có cơ chế quản lý bộ nhớ khác nhau:

- Một số ngôn ngữ cho lập trình viên điều khiển cấp phát/giải phóng thủ công.
- Một số dùng **garbage collection** để thu hồi đối tượng không còn được tham chiếu.
- Một số dùng **ownership/borrowing**, thời gian sống hoặc các cơ chế khác để kiểm soát vùng nhớ.

| Mô hình | Lợi ích thường gặp | Chi phí/rủi ro cần đánh giá |
| --- | --- | --- |
| Quản lý bộ nhớ thủ công, vùng nhớ thấp tầng | Kiểm soát chặt bố trí, thời điểm giải phóng khi làm đúng | Memory leak, use-after-free, double-free và lỗi vùng nhớ |
| Garbage collection | Giảm một lớp lỗi giải phóng thủ công; tiện cho nhiều mô hình đối tượng | Overhead bộ nhớ/runtime, thời điểm thu gom ảnh hưởng độ trễ |
| Ownership/borrowing có kiểm tra tĩnh | Có thể ngăn nhiều lỗi an toàn bộ nhớ trong phần mã an toàn | Chi phí học mô hình, thiết kế vòng đời/tham chiếu |

**Đừng đồng nhất** “memory-safe” với “không thể có lỗi bảo mật”: vẫn có thể bị lỗi logic, phân quyền, tràn tải, SQL injection hoặc hành vi nguy hiểm ở những biên `unsafe`/FFI.

### 7.1. Bộ nhớ phụ và tổng bộ nhớ khác nhau

Một hàm chỉ giữ biến đếm có thể dùng **O(1) bộ nhớ phụ**, nhưng nếu đầu vào là danh sách n bản ghi trong RAM thì **tổng RAM** vẫn tăng theo n. Runtime, cache, đối tượng, stack, dữ liệu đầu ra và overhead cũng cần tính.

Ví dụ:

~~~python
def count_passed(scores) -> int:
    count = 0
    for score in scores:
        if score >= 60:
            count += 1
    return count
~~~

Nếu `scores` là một nguồn dữ liệu hữu hạn có thể duyệt theo luồng, hàm có thể chỉ giữ số đếm. Nếu chương trình nạp toàn bộ tệp vào `list` trước khi gọi hàm, lợi ích tiết kiệm RAM ở tầng hàm không có nghĩa toàn hệ thống tiết kiệm tương tự.

### 7.2. FFI và thư viện native

Một phần mềm viết bằng ngôn ngữ quản lý bộ nhớ có thể gọi thư viện native để tận dụng thuật toán tối ưu hoặc giao tiếp thiết bị. Đây là cách kết hợp hiệu quả, nhưng đường biên giữa hai môi trường có thể phát sinh:

- Sao chép dữ liệu hoặc chuyển đổi biểu diễn.
- Quy tắc sở hữu và giải phóng bộ nhớ.
- Khác biệt về ngoại lệ và mã lỗi.
- Rủi ro nếu thư viện gốc xử lý bộ nhớ không an toàn.

Thư viện native tốt là **một yếu tố lựa chọn**, không phải bằng chứng rằng toàn bộ ứng dụng có hiệu năng như mã native.

## 8. Hệ kiểu: phát hiện lỗi nào và bỏ sót lỗi nào?

Một hệ kiểu có thể giúp biểu đạt và kiểm tra các ràng buộc trước hoặc trong lúc chạy, nhưng **hệ kiểu không tự biết đặc tả nghiệp vụ**.

### 8.1. Phân biệt một số khái niệm

- **Kiểu tĩnh**: một số quan hệ kiểu được kiểm tra trước khi thực thi.
- **Kiểu động**: thao tác với giá trị được kiểm tra khi chạy theo cơ chế ngôn ngữ.
- **Kiểu tường minh / suy luận kiểu**: cách khai báo hoặc suy luận kiểu, không tự xác định tĩnh/động.
- **Strong/weak typing**: cách gọi không có một định nghĩa chuẩn duy nhất trong mọi tài liệu; nên mô tả **quy tắc chuyển kiểu thực tế** thay vì gắn nhãn cảm tính.

Python thường dùng kiểu động, đồng thời có type hints và công cụ kiểm tra tĩnh tùy chọn. TypeScript cung cấp phân tích kiểu cho mã nguồn nhưng **type annotations không còn tồn tại như bộ validator tự động của dữ liệu JSON khi chương trình JavaScript chạy**.

### 8.2. Cùng một quy tắc nghiệp vụ trong hai ngôn ngữ

Yêu cầu: điểm phải là số nguyên từ 0 đến 100; đạt nếu **từ 60 trở lên**.

~~~python
def passed_python(score: object) -> bool:
    if type(score) is not int:
        raise TypeError("score phải là số nguyên")
    if not 0 <= score <= 100:
        raise ValueError("score ngoài [0, 100]")
    return score >= 60


assert passed_python(60) is True
assert passed_python(59) is False
~~~

Ví dụ TypeScript:

~~~typescript
function passedTypeScript(raw: unknown): boolean {
  if (
    typeof raw !== "number" ||
    !Number.isInteger(raw) ||
    !Number.isFinite(raw) ||
    raw < 0 ||
    raw > 100
  ) {
    throw new Error("score phải là số nguyên trong [0, 100]");
  }
  return raw >= 60;
}

console.assert(passedTypeScript(60) === true);
console.assert(passedTypeScript(59) === false);
~~~

Hai hàm minh họa **cùng hợp đồng**, không chứng minh ngôn ngữ nào an toàn hay nhanh hơn. Việc kiểm tra `unknown` tại ranh giới TypeScript vẫn quan trọng vì dữ liệu JSON từ bên ngoài có thể vi phạm type declarations.

### 8.3. Well-typed vẫn có thể sai

~~~python
def passed_wrong(score: int) -> bool:
    return score > 60  # Sai tại đúng điểm 60.
~~~

Một compiler/type checker có thể xác nhận đây là phép so sánh hợp kiểu. Nhưng nếu không có biểu diễn đặc tả “`score >= 60`”, công cụ không thể tự suy ra dấu `>` là lỗi.

**Tiêu chí lựa chọn:** không hỏi “ngôn ngữ này có kiểu mạnh nhất không?” mà hỏi “hệ kiểu, công cụ kiểm tra, convention và runtime validation giúp nhóm giảm loại lỗi nào, với chi phí phát triển ra sao?”.

## 9. Đồng thời (*concurrency*) và song song (*parallelism*)

Hai khái niệm thường bị nhầm:

- **Concurrency**: hệ thống quản lý nhiều công việc đang tiến triển, có thể xen kẽ khi chờ I/O.
- **Parallelism**: các công việc thực sự được tính toán đồng thời trên nhiều lõi hoặc thiết bị xử lý.

Một máy chủ xử lý hàng nghìn kết nối chủ yếu **chờ mạng** khác với tác vụ nén video sử dụng nhiều lõi CPU.

### 9.1. Bài toán nhiều I/O

Cần xét:

- API async và thư viện database/network có hỗ trợ không?
- Chi phí tạo task/thread và dùng bộ nhớ.
- Mô hình backpressure khi client gửi quá nhanh.
- Cancel/timeout và truyền lỗi giữa tác vụ.

JavaScript thường dùng event loop/async trong một runtime; Go có goroutine và cơ chế truyền thông thích hợp; Java/Kotlin/C# có nhiều mô hình thread, coroutine, task tùy nền tảng; Python có `asyncio`, thread, process và thư viện tùy trường hợp.

**Không nên kết luận** “chỉ ngôn ngữ X xử lý đồng thời được”. Sự khác nhau là mô hình, mức tích hợp, chi phí và kỹ năng cần thiết.

### 9.2. Bài toán CPU-bound

Với công việc nặng CPU, phải kiểm tra khả năng dùng nhiều lõi thực sự. Ví dụ:

- JavaScript trong một execution context có event loop không tự phân phối một hàm CPU-bound qua nhiều lõi; có thể dùng worker threads, tiến trình hoặc dịch vụ khác.
- Python có nhiều lựa chọn runtime/phiên bản; với những bản CPython dùng GIL, CPU-bound thuần Python bằng thread trong cùng interpreter có giới hạn đặc thù. Process, extension native hoặc cấu hình/runtime khác có thể thay đổi kết luận.
- Go, Java, C#, Rust và các môi trường khác hỗ trợ những mô hình đa luồng/đa lõi với cơ chế đồng bộ riêng.

**Chọn theo mô hình cần dùng và triển khai cụ thể**, không suy từ khẩu hiệu “đa luồng” hoặc “single-threaded”.

### 9.3. Song song không tự bảo đảm đúng

Hai worker cùng đọc bộ đếm 10, cùng cộng 1 rồi ghi 11 có thể làm mất một lần tăng. Vấn đề là **race condition**, cần thao tác nguyên tử, khóa, giao dịch hoặc thuật toán đồng bộ phù hợp.

Ngôn ngữ hỗ trợ concurrency tốt không tự giải quyết bài toán nhất quán DB, idempotency, thứ tự sự kiện hoặc retry trên mạng.

## 10. Hệ sinh thái có thể quan trọng hơn vài phần trăm tốc độ

Một ngôn ngữ phù hợp về cú pháp và hiệu năng chưa chắc thuận lợi nếu **thiếu thư viện và SDK đáng tin cậy** cho nhiệm vụ cần làm.

Những câu hỏi nên kiểm tra:

- Có thư viện xử lý dữ liệu hoặc thuật toán chuyên biệt chưa?
- Có driver chính thức hoặc được bảo trì cho cơ sở dữ liệu/message broker không?
- SDK phần cứng/cloud có hỗ trợ phiên bản runtime đang dùng không?
- Có công cụ kiểm thử, profiling, tracing, lint, formatter và build không?
- Thư viện có chính sách phiên bản, cập nhật bảo mật và giấy phép phù hợp không?
- Việc nâng cấp dependency có làm đứt tương thích không?

### 10.1. Hệ sinh thái theo miền sử dụng

| Miền ứng dụng | Lựa chọn thường được xem xét | Lý do cần thử |
| --- | --- | --- |
| Phân tích dữ liệu/ML | Python, R, SQL và hệ sinh thái liên quan | Thư viện mô hình, bảng dữ liệu, trực quan hóa |
| Web frontend | JavaScript/TypeScript | Nền tảng browser, framework UI và tooling |
| Dịch vụ backend | Go, Java/Kotlin, C#, TypeScript/JavaScript, Python, Rust và các lựa chọn khác | HTTP, DB, deployment, concurrency |
| Mobile native | Swift, Kotlin, Java hoặc giải pháp đa nền tảng | SDK hệ điều hành, UX và tính năng thiết bị |
| Công cụ hệ thống | C/C++, Rust, Go và các môi trường tương ứng | Runtime, binary, ABI, quyền hệ điều hành |
| HPC/tính toán số | C/C++, Fortran, Rust, Python kết hợp native, Julia và công cụ chuyên dụng | Vectorization, accelerator, thư viện số |
| Nhúng | C/C++, Rust hoặc ngôn ngữ/toolchain theo chip | Độ phủ target, flash/RAM, interrupt |
| Query và xử lý dữ liệu trong DB | SQL kết hợp ngôn ngữ ứng dụng | Thực thi gần nơi dữ liệu lưu |

Danh sách là **gợi ý khám phá**, không phải thứ hạng hay lời bảo đảm mọi công cụ đều hỗ trợ mọi nền tảng trong bảng.

### 10.2. Thư viện có thể dịch chuyển nút thắt

Một tác vụ tính toán tuyến tính có thể được chạy trong thư viện đã tối ưu bằng mã native, trên GPU hoặc trong engine cơ sở dữ liệu. Khi đó **ngôn ngữ điều phối** chưa chắc là nơi tiêu tốn phần lớn CPU.

Trước khi viết lại toàn bộ ứng dụng bằng ngôn ngữ khác, hãy **profile** để biết thời gian thực sự nằm ở lớp nào.

## 11. Trải nghiệm phát triển và năng lực nhóm

Một ngôn ngữ rất phù hợp về kỹ thuật vẫn có thể gây rủi ro nếu:

- Nhóm chưa có kinh nghiệm debug, kiểm thử hoặc tối ưu.
- Dự án cần phát hành sớm, trong khi toolchain cần thiết chưa sẵn sàng.
- Chỉ có một người hiểu toàn bộ mã quan trọng.
- Khó tuyển hoặc đào tạo người bảo trì.
- Phần mềm phụ thuộc một runtime hoặc thư viện không được hỗ trợ dài hạn.

### 11.1. Thời gian xây dựng không chỉ là số dòng mã

Một lựa chọn ngôn ngữ ảnh hưởng:

\[
\text{Thời gian hoàn thành}
=\text{thiết kế}
+\text{lập trình}
+\text{kiểm thử}
+\text{debug}
+\text{triển khai}
+\text{sửa lỗi sau phát hành}.
\]

Đây là mô hình phân rã công việc, không phải công thức định lượng độc lập. Một ngôn ngữ viết ít dòng hơn có thể giúp bản thử ban đầu nhanh hơn, nhưng không mặc nhiên giảm thời gian sửa lỗi, vận hành hoặc kiểm toán.

### 11.2. Quy ước và công cụ giúp giảm chi phí dài hạn

Nên đánh giá mức sẵn sàng của:

- Formatter và linter được dùng chung.
- Type checker, unit test, integration test.
- Quản lý dependency và khóa phiên bản.
- CI/CD và chính sách review.
- Debugger và profiler.
- Tài liệu và tiêu chuẩn viết mã.

Một lựa chọn “không tối ưu nhất” về mặt lý thuyết nhưng có **nhóm thành thạo và bộ công cụ ổn định** có thể là phương án rủi ro thấp nhất cho sản phẩm hiện tại.

## 12. Triển khai và vận hành là một phần của lựa chọn ngôn ngữ

Một dịch vụ cần được **build, đóng gói, cấu hình, khởi động, giám sát và cập nhật**, không chỉ chạy trên máy phát triển.

### 12.1. Những câu hỏi triển khai cần hỏi

- Máy đích có runtime phù hợp chưa? Ai cập nhật phiên bản?
- Có phải đóng gói nhiều thư viện native hoặc gói hệ điều hành không?
- Build có thể tái lập không?
- Binary có tương thích kiến trúc CPU và hệ điều hành đích không?
- Container image lớn tới mức ảnh hưởng tải và phát hành không?
- Có thể chạy với quyền hạn tối thiểu không?
- Có cơ chế health check, graceful shutdown, log, metrics và tracing không?
- Mỗi khi thay phiên bản, có thể rollback nhanh không?

### 12.2. Native binary không phải lúc nào cũng “không phụ thuộc”

Một chương trình native có thể vẫn phụ thuộc:

- Kiến trúc CPU và ABI.
- Thư viện hệ thống hoặc cách liên kết tĩnh/động.
- Tùy chọn build và những syscall cần thiết.
- Chứng chỉ, múi giờ, dữ liệu cấu hình.

Ngược lại, chương trình chạy trên VM/runtime có thể thuận lợi khi đã có cơ sở hạ tầng đồng nhất để quản lý runtime. Không có cách đóng gói tối ưu cho mọi tổ chức.

### 12.3. Serverless, edge và tác vụ ngắn hạn

Ở những môi trường giới hạn, phải quan sát:

- Cold start và kích thước gói tải.
- Giới hạn CPU/RAM/time limit.
- Runtime nào được nhà cung cấp hỗ trợ.
- Khả năng mở kết nối, truy cập file, dùng thư viện native.

Đừng chọn một ngôn ngữ chỉ vì “chạy được trên cloud”: điều kiện thật nằm ở **dịch vụ cloud, runtime và phiên bản cụ thể**.

## 13. An toàn, kiểm thử và vòng đời bảo mật

Có hai lớp quan trọng:

1. **Khả năng phòng tránh lỗi ở mức ngôn ngữ/runtime**: memory safety, kiểm tra kiểu, ngoại lệ, ràng buộc ownership.
2. **Thiết kế ứng dụng**: xác thực, phân quyền, xử lý dữ liệu không tin cậy, chống injection, rate limit, bảo vệ bí mật.

### 13.1. Không có “ngôn ngữ an toàn tuyệt đối”

Rust trong phần mã an toàn có thể ngăn nhiều lỗi memory safety tại thời điểm biên dịch; nhưng ứng dụng Rust vẫn có thể **đưa ra quyết định phân quyền sai**. Python hoặc Java không cho người dùng thao tác con trỏ tùy ý theo cách C thường dùng, nhưng vẫn có thể bị SQL injection nếu ghép chuỗi truy vấn từ đầu vào.

**Ngôn ngữ hỗ trợ giảm lớp lỗi nào?** Đó mới là câu hỏi có thể kiểm tra.

### 13.2. Bảo mật chuỗi cung ứng

Khi đánh giá ecosystem, cần xét:

- Gói thư viện có nguồn gốc rõ ràng không?
- Có cập nhật lỗ hổng và chính sách hỗ trợ không?
- Có khóa phiên bản và cơ chế kiểm tra dependency không?
- Quy trình build có thể xác minh/tái lập không?
- License của thư viện có phù hợp phân phối sản phẩm không?

Một lựa chọn thư viện nhanh nhưng không được bảo trì có thể tạo chi phí rủi ro cao hơn lợi ích hiệu năng.

### 13.3. Ngôn ngữ không tự cách ly mã không tin cậy

Ví dụ hệ thống chấm bài chạy mã do học viên nộp. **Dùng Python, Java, Go, Rust hay C++ cho service chấm bài không làm mã học viên trở nên an toàn**. Cần thiết kế sandbox/cách ly thực thi, giới hạn CPU/RAM/thời gian, quyền truy cập file/mạng, quota và chính sách kiểm toán.

Nếu cần độ tin cậy cao, còn phải xử lý tiến trình bị treo, output quá lớn, filesystem tạm và hành vi tấn công trong sandbox.

## 14. Tương tác với dữ liệu, API và hệ thống có sẵn

Một lựa chọn ngôn ngữ không tách rời môi trường:

- Dịch vụ phải gọi API theo giao thức đã có.
- Cần đọc/ghi DB với kiểu dữ liệu cụ thể.
- Hệ thống cũ xuất file CSV/JSON hoặc thông điệp nhị phân.
- Các thư viện native hay SDK thiết bị có ABI cố định.

**Chi phí tích hợp** có thể chi phối quyết định hơn hiệu năng của một hàm riêng lẻ.

### 14.1. Cùng JSON không bảo đảm cùng kiểu dữ liệu

Ví dụ API trả:

~~~json
{
  "submission_id": "S01",
  "score": 60,
  "created_at": "2026-11-29T08:30:00Z"
}
~~~

Các bên cần thống nhất:

| Trường | Điều phải quy định |
| --- | --- |
| `submission_id` | Chuỗi, không tự chuyển thành số; mã có thể có số 0 đầu |
| `score` | Số nguyên hay số thực? Miền 0..100? |
| `created_at` | Format, offset/múi giờ, ngữ nghĩa thời điểm |
| Giá trị thiếu | Vắng mặt, `null` hay default? |

Nếu truyền số nguyên lớn qua những runtime dùng số dấu chấm động theo chuẩn IEEE-754 cho dạng Number, phải kiểm tra giới hạn chính xác. **JavaScript Number không biểu diễn chính xác mọi số nguyên lớn hơn \(2^{53}-1\)**; có thể cần giao thức khác hoặc biểu diễn chuỗi có hợp đồng.

### 14.2. Giao tiếp bằng hợp đồng chứ không bằng giả định ngầm

Khi nhiều ngôn ngữ cùng hoạt động, nên định nghĩa:

- OpenAPI/JSON Schema, Protobuf hoặc một schema phù hợp.
- Quy tắc tương thích phiên bản.
- Các mã lỗi ổn định.
- Quy tắc về idempotency và retry.
- Hạn mức kích thước và timeout.
- Kiểm thử hợp đồng producer–consumer.

Hợp đồng và cách triển khai quan trọng hơn việc hai dịch vụ có được viết cùng một ngôn ngữ hay không.

## 15. So sánh các lựa chọn ngôn ngữ phổ biến theo thế mạnh và giới hạn

Bảng dưới đây **không phải xếp hạng**. Đặc điểm mang tính định hướng, phụ thuộc runtime/toolchain, thư viện và nhóm triển khai.

| Nhóm lựa chọn | Tình huống thường cân nhắc | Điểm cần kiểm chứng |
| --- | --- | --- |
| **Python** | Tự động hóa, phân tích dữ liệu, ML, API, script | Chi phí vòng lặp thuần, dependency, đóng gói, mô hình CPU-bound |
| **JavaScript/TypeScript** | Browser UI, ứng dụng web, API/ứng dụng Node-compatible | TypeScript không validate runtime; event loop, worker, bundle |
| **Go** | Dịch vụ mạng, CLI, công cụ hạ tầng | Thư viện miền chuyên biệt, GC, mô hình lỗi, nhu cầu đội ngũ |
| **Java/Kotlin (JVM)** | Dịch vụ doanh nghiệp, Android, hệ sinh thái JVM | Runtime/VM, warm-up, startup/memory, framework |
| **C#/.NET** | Backend, desktop, dịch vụ doanh nghiệp và ứng dụng đa nền tảng | Độ phù hợp runtime/SDK với môi trường đích |
| **Rust** | Phần mềm hệ thống, công cụ native, thành phần cần memory safety và kiểm soát tài nguyên | Thời gian học ownership, thư viện/target, FFI |
| **C/C++** | Embedded, hệ điều hành, hiệu năng native, thư viện phần cứng | Rủi ro memory safety, undefined behavior, build/ABI |
| **Swift** | Ứng dụng trong hệ sinh thái Apple và những miền được toolchain hỗ trợ | SDK/target, liên kết với codebase hiện có |
| **Dart/Flutter** | Giao diện đa nền tảng | Plugin native, kích thước và trải nghiệm trên từng thiết bị |
| **SQL và ngôn ngữ truy vấn** | Lọc, kết nối, tổng hợp trên DB | Không thay thế toàn bộ logic ứng dụng; phụ thuộc hệ quản trị |

**Không suy luận:** “Python chỉ làm script”, “Go không làm frontend nên yếu”, “C++ luôn nhanh hơn Rust”, “JavaScript không chạy backend” hoặc “cứ dùng Rust là không thể có bug”. Đó đều là những giản lược không đủ căn cứ.

### 15.1. Cùng một bài toán có thể có nhiều kiến trúc hợp lý

Một API đơn giản có thể được xây bằng Python, TypeScript, Go, Java/Kotlin, C# hoặc Rust. Chọn lựa thực tế có thể chịu ảnh hưởng mạnh bởi:

- Thư viện xác thực và ORM.
- Quy định công nghệ của tổ chức.
- Số lượng request và đặc tính truy vấn.
- Mô hình deployment.
- Khả năng bảo trì và SLA.

Chỉ khi đo trên **cùng hợp đồng chức năng và workload** mới nên so chênh lệch hiệu năng cụ thể.

## 16. Tình huống A: API cho nền tảng học tập

Giả sử nhóm xây API để:

1. Nhận bài nộp.
2. Xác thực danh tính và kiểm tra quyền.
3. Ghi bản ghi vào cơ sở dữ liệu.
4. Đưa yêu cầu chấm vào hàng đợi.
5. Trả mã nộp bài cho client.

**Ràng buộc giả định:** đa số thời gian dành cho DB và mạng; đội có kinh nghiệm Python/TypeScript; cần triển khai sớm và bảo trì lâu dài.

### 16.1. Các phương án có thể cân nhắc

| Phương án | Lý do khả thi | Điều cần kiểm chứng |
| --- | --- | --- |
| Python + framework API | Nhóm quen, thư viện validation/DB | Cách chạy async/workers, CPU-bound, package |
| TypeScript + runtime backend | Chia sẻ một phần kiểu/hợp đồng với frontend | Runtime validation, event loop, cấu hình build |
| Go + HTTP framework/thư viện chuẩn | Dịch vụ mạng, toolchain/deployment | Thư viện nghiệp vụ, năng lực nhóm, chi phí chuyển đổi |
| Java/Kotlin hoặc C# | Framework và tooling backend lâu đời | Runtime, thời gian phát triển, vận hành theo hạ tầng tổ chức |

Không thể kết luận ngôn ngữ nào **thắng tuyệt đối** khi chưa biết tần suất, các truy vấn nặng, điểm nghẽn và nhân lực.

### 16.2. Những việc quan trọng hơn tên ngôn ngữ

- Đầu vào JSON phải được kiểm tra schema, kích thước và kiểu.
- Không nhận `learner_id` do client tự khai làm danh tính đã xác thực.
- Ghi DB cần giao dịch và ràng buộc khóa duy nhất phù hợp.
- Thao tác phát hàng đợi cần kế hoạch tránh trạng thái DB ghi thành công nhưng sự kiện thất bại (ví dụ outbox).
- Nếu chạy mã học viên, phải cách ly tiến trình chấm.
- Có khả năng theo dõi request, timeout, lỗi và dữ liệu không đúng.

**Ngôn ngữ là một phần của thiết kế hệ thống**, không giải quyết tự động tính đúng hoặc bảo mật.

## 17. Tình huống B: pipeline xử lý và phân tích dữ liệu

Giả sử cần đọc 50 triệu lượt học tập, chuẩn hóa, tính tỷ lệ hoàn thành và xuất bảng phân tích.

### 17.1. Phân chia công việc

| Giai đoạn | Cần quan tâm |
| --- | --- |
| Đọc dữ liệu | File/DB/object storage, số byte, I/O |
| Làm sạch | Kiểu dữ liệu, thiếu trường, chuẩn hóa |
| Nhóm/tổng hợp | Thuật toán, cấu trúc dữ liệu, bộ nhớ |
| Tính toán số | Vectorization, native libraries, accelerator |
| Xuất kết quả | Định dạng, schema, chi phí ghi |

Python kết hợp thư viện phân tích, SQL xử lý gần DB, hoặc các công cụ xử lý phân tán đều có thể thích hợp. Nếu một phép toán đã được tối ưu trong DB, tải toàn bộ dữ liệu về ứng dụng chỉ để lọc/tổng hợp có thể **tăng chi phí mạng và RAM**.

### 17.2. Tránh tối ưu sai lớp

Một vòng lặp Python thuần duyệt từng bản ghi có thể không phải phương án tốt nhất khi thư viện vectorized đã có. Nhưng thay Python bằng một ngôn ngữ khác mà vẫn đọc từng bản ghi từ mạng theo **50 triệu yêu cầu riêng lẻ** chưa chắc giải quyết điểm nghẽn.

**Cách làm:** xem số byte chuyển, số lần I/O, thuật toán, cấu trúc lưu trữ và phần được thư viện native xử lý **trước khi** kết luận cần đổi ngôn ngữ.

### 17.3. Kiểm tra tính đúng dữ liệu

Hai pipeline chạy nhanh như nhau nhưng khác cách xử lý `null`, số thực, thời gian UTC và bản ghi trùng có thể tạo số liệu khác. Lựa chọn ngôn ngữ phải đi cùng hợp đồng dữ liệu và kiểm thử đối chiếu, không chỉ benchmark.

## 18. Tình huống C: thiết bị nhúng và công cụ gần hệ điều hành

Giả sử thiết bị đo nhiệt độ có:

- RAM vài chục KiB.
- Flash hữu hạn.
- Yêu cầu đọc cảm biến theo chu kỳ.
- Kết nối mạng không ổn định.
- Nhu cầu cập nhật firmware an toàn.

### 18.1. Điều kiện bắt buộc

Trước khi chọn:

1. CPU/chip có compiler, linker và SDK được hỗ trợ không?
2. Ngôn ngữ/runtime có chạy trong RAM/flash hiện có không?
3. Có truy cập ngắt và phần cứng theo cách được phép không?
4. Thời gian đáp ứng quan trọng có dự đoán/đo được không?
5. Có công cụ debug qua thiết bị không?
6. Có hỗ trợ cập nhật và khôi phục sau mất điện không?

C/C++ có thể có hệ sinh thái SDK/driver sâu rộng; Rust có thể đáp ứng trên thiết bị có target và ecosystem tương ứng. Một runtime đầy đủ với GC có thể vượt giới hạn một số vi điều khiển, nhưng **một số môi trường nhúng khác vẫn hỗ trợ ngôn ngữ bậc cao**, nên không thể khẳng định toàn bộ embedded chỉ có C/C++.

### 18.2. Ngôn ngữ an toàn chưa đủ

Ngay cả khi chương trình tránh được use-after-free, nó vẫn có thể:

- Đọc sai cảm biến do quy đổi đơn vị.
- Xử lý sai byte order.
- Không phản ứng kịp ngắt.
- Ghi flash quá nhiều lần.
- Không phục hồi sau mất điện.

Phải kiểm tra **ngữ nghĩa phần cứng, điều kiện thời gian và độ bền dữ liệu**.

## 19. Tình huống D: giao diện web và ứng dụng di động

### 19.1. Giao diện web

Một ứng dụng làm bài trực tuyến cần:

- Hiển thị câu hỏi và trạng thái bài.
- Nhận thao tác bàn phím, chuột, màn hình cảm ứng.
- Gửi yêu cầu API, xử lý retry.
- Chạy trong browser theo chính sách bảo mật.
- Hỗ trợ truy cập và thiết bị di động.

JavaScript/TypeScript thường là lựa chọn thực tế vì nằm gần nền tảng browser. Cần đánh giá framework UI, kích thước bundle, khả năng render, accessibility và tính tương thích, không chỉ số mili giây của một hàm xử lý dữ liệu.

### 19.2. Ứng dụng di động native hay đa nền tảng?

Nếu ứng dụng sử dụng nhiều tính năng đặc thù camera, Bluetooth, cảm biến, phần cứng hoặc SDK chuyên dụng, giải pháp native có thể giảm một số chi phí tích hợp. Nếu ưu tiên ra mắt hai nền tảng với giao diện tương đồng và SDK hỗ trợ tốt, giải pháp đa nền tảng có thể có lợi.

**Kiểm chứng bằng POC:** thử tính năng khó nhất trước, chẳng hạn xử lý camera trên thiết bị thật, notification nền hoặc tích hợp SDK định danh. Đừng chỉ thử màn hình “Hello World” rồi kết luận nền tảng đáp ứng đầy đủ.

## 20. Dùng nhiều ngôn ngữ trong một hệ thống có hợp lý không?

Có thể rất hợp lý nếu mỗi thành phần có ranh giới trách nhiệm rõ ràng:

~~~mermaid
flowchart LR
    A["Web UI: TypeScript"] -->|"HTTPS + JSON"| B["API: ngôn ngữ backend được chọn"]
    B -->|"Thông điệp có schema"| C["Worker chấm bài / xử lý nền"]
    B -->|"SQL"| D[("Database")]
    C -->|"Kết quả có hợp đồng"| B
    D -->|"Batch/Query"| E["Pipeline phân tích"]
~~~

Tên ngôn ngữ trong sơ đồ chỉ là **ví dụ cấu hình**, không phải kiến trúc bắt buộc.

### 20.1. Lợi ích

- Từng phần dùng công cụ thích hợp.
- Không phải viết lại hệ thống đang ổn định chỉ vì một bộ phận cần công nghệ khác.
- Có thể tối ưu riêng những chỗ thật sự tốn CPU hoặc RAM.
- Nhóm chuyên môn khác nhau có thể dùng hệ sinh thái phù hợp.

### 20.2. Chi phí

- Nhiều toolchain, runtime và dependency.
- Phải quản lý hợp đồng API và phiên bản schema.
- Debug và tracing qua ranh giới khó hơn.
- Dữ liệu có thể bị sao chép/serialize nhiều lần.
- Nhu cầu CI, bảo mật, đào tạo và hỗ trợ vận hành tăng.

**Quy tắc thực dụng:** mỗi ngôn ngữ bổ sung phải giải quyết một nhu cầu thực, không chỉ vì muốn thử công nghệ mới. Nhưng cũng không nên coi một codebase một ngôn ngữ là mục tiêu bất di bất dịch khi các ràng buộc chức năng khác nhau.

### 20.3. Hợp đồng dữ liệu có vai trò trung tâm

Nếu dịch vụ A viết bằng Go và dịch vụ B viết bằng Python, chúng vẫn có thể giao tiếp tốt nhờ HTTP/gRPC, JSON/Protobuf và schema được quản lý. Một dự án dùng cùng ngôn ngữ ở mọi nơi nhưng không có hợp đồng rõ vẫn có thể phát sinh lỗi tương thích khi thay đổi dữ liệu.

## 21. Khung quyết định: lọc điều kiện cứng rồi đánh giá trade-off

Một quy trình hữu ích:

~~~mermaid
flowchart TD
    A["Đặc tả chức năng và giới hạn"] --> B["Điều kiện bắt buộc: target, SDK, RAM, quyền"]
    B --> C["Loại phương án không khả thi"]
    C --> D["Chọn 2–4 ứng viên còn lại"]
    D --> E["Phân tích thuật toán, runtime, toolchain"]
    E --> F["Đánh giá nhóm, hệ sinh thái, bảo trì"]
    F --> G["POC trên workload và nền tảng thật"]
    G --> H{"Đáp ứng ràng buộc?"}
    H -- "Chưa" --> I["Điều chỉnh kiến trúc / thử phương án khác"]
    I --> D
    H -- "Có" --> J["Ghi quyết định và giới hạn"]
    J --> K["Theo dõi sau phát hành"]
~~~

### 21.1. Bước 1 — Ghi ràng buộc

Ví dụ yêu cầu giả định của một dịch vụ:

- Chạy Linux trong container.
- Tích hợp PostgreSQL và message broker.
- Không dùng quá 512 MiB RAM ở workload mục tiêu.
- Xử lý 5.000 request/giây trong cấu hình test xác định.
- Có tracing, metrics và quy trình rollback.
- Đội ngũ thành thạo ít nhất một ứng viên.

Những con số này là **ràng buộc giả định để thực hành**, không phải mức năng lực được bảo đảm của ngôn ngữ nào. Nếu phương án không đạt 512 MiB theo thử nghiệm đáng tin, nó có thể bị loại dù code dễ đọc.

### 21.2. Bước 2 — Chọn tiêu chí đánh đổi

Một hệ tiêu chí ví dụ:

| Tiêu chí | Câu hỏi |
| --- | --- |
| Phù hợp thư viện/SDK | Có sẵn thứ cần dùng và được hỗ trợ không? |
| Đội ngũ và thời gian phát triển | Nhóm có thể bàn giao, review, debug không? |
| Đáp ứng tài nguyên | Qua benchmark mục tiêu và worst-case quan trọng không? |
| Vận hành | Dễ đóng gói, quan sát, nâng cấp và rollback không? |
| Bảo trì | Có khả năng cập nhật, tuyển dụng và hỗ trợ dài hạn không? |
| Rủi ro bảo mật | Có biện pháp kiểm soát lỗi phù hợp không? |

### 21.3. Bước 3 — Chấm điểm có trọng số, nhưng đừng tạo độ chính xác giả

Giả sử **sau khi đã lọc điều kiện bắt buộc**, nhóm đánh giá ba ứng viên A/B/C bằng thang điểm 1–5. Ví dụ **hoàn toàn giả định**:

| Tiêu chí | Trọng số | A | B | C |
| --- | ---: | ---: | ---: | ---: |
| Hệ sinh thái cho bài toán | 0,25 | 5 | 4 | 4 |
| Năng lực nhóm | 0,25 | 5 | 3 | 4 |
| Hiệu năng tại workload mục tiêu | 0,20 | 3 | 5 | 4 |
| Vận hành và triển khai | 0,15 | 4 | 5 | 4 |
| Bảo trì dài hạn | 0,15 | 4 | 4 | 5 |

Điểm trọng số minh họa:

\[
\text{Score}(L)=\sum_i w_i s_i(L),
\quad \sum_i w_i=1.
\]

| Phương án | Điểm minh họa |
| --- | ---: |
| A | 4,30 |
| B | 4,10 |
| C | 4,15 |

Đây **không phải số liệu đo của Python, Go, Java hay ngôn ngữ cụ thể nào**. A/B/C là các phương án giả định. Thang điểm chủ quan không thể biến thành chứng minh kỹ thuật; thay đổi trọng số hoặc tiêu chí có thể đảo kết quả.

### 21.4. Tự tính điểm bằng Python

~~~python
weights = {
    "ecosystem": 0.25,
    "team": 0.25,
    "performance": 0.20,
    "operations": 0.15,
    "maintenance": 0.15,
}

scores = {
    "A": [5, 5, 3, 4, 4],
    "B": [4, 3, 5, 5, 4],
    "C": [4, 4, 4, 4, 5],
}

criteria = list(weights)

def weighted_score(values):
    if len(values) != len(criteria):
        raise ValueError("Thiếu tiêu chí chấm điểm")
    return sum(
        weights[key] * value
        for key, value in zip(criteria, values)
    )

assert abs(sum(weights.values()) - 1.0) < 1e-9
ranked = sorted(
    (
        (name, weighted_score(values))
        for name, values in scores.items()
    ),
    key=lambda item: item[1],
    reverse=True,
)
for name, score in ranked:
    print(name, round(score, 2))
~~~

Mã này minh họa **quy trình ra quyết định**, không phải thuật toán khách quan tìm “ngôn ngữ tốt nhất”. Các điểm phải được giải thích bằng tài liệu, POC, phép đo và kinh nghiệm vận hành.

### 21.5. Kiểm tra độ nhạy của kết luận

Nếu A chỉ hơn C 0,15 điểm, đó là chênh lệch khá nhỏ so với độ thô và tính chủ quan của thang 1–5. Nên hỏi:

- Nếu trọng số hiệu năng tăng từ 20% lên 35%, phương án nào thắng?
- Nếu yêu cầu deadline trở thành điều kiện cứng, ai đáp ứng?
- Nếu mất một thành viên chủ chốt, chi phí bảo trì thay đổi thế nào?
- Nếu DB mới không có driver ổn định, ứng viên nào bị loại?

**Không chốt công nghệ chỉ vì bảng điểm tạo cảm giác chính xác.**

## 22. Proof of concept: thử điều khó nhất chứ không thử điều dễ nhất

Một *proof of concept* (**POC**) nên xác minh giả định có rủi ro cao nhất của từng phương án.

Ví dụ đối với API:

1. Định nghĩa một endpoint với validation và phản hồi lỗi như nhau.
2. Dùng cùng schema DB, connection pool và workload hợp lý.
3. Triển khai cả tác vụ **nặng I/O** và một tác vụ **nặng CPU** nếu dự án cần.
4. Thu thập latency p50/p95/p99, throughput, CPU, RAM và số lỗi.
5. Thử khởi động lại, mất DB, timeout và triển khai phiên bản mới.
6. Ghi thời gian phát triển và khó khăn khi debug, không chỉ tốc độ runtime.

### 22.1. Benchmark công bằng

Một benchmark cần:

- **Cùng đặc tả đầu vào–đầu ra** cho tất cả phương án.
- Thuật toán và cấu trúc dữ liệu tương đương hoặc ghi rõ khác biệt.
- Dữ liệu đại diện và dữ liệu bất lợi, nhiều quy mô n.
- Cấu hình máy, runtime, phiên bản và dependency được ghi lại.
- Warm-up khi cần đối với JIT/cache.
- Lặp đo và báo độ phân tán, không chỉ lần chạy nhanh nhất.
- Đo **đầu-cuối** nếu sản phẩm cần độ trễ đầu-cuối.
- Tách I/O mạng/DB nếu muốn suy luận về tốc độ tính toán riêng.

### 22.2. Mẫu ghi một kết quả thử nghiệm

~~~text
MỤC TIÊU: API xử lý bài nộp, kiểm tra và ghi DB.
ỨNG VIÊN: A và B (cùng hợp đồng endpoint).
MÔI TRƯỜNG: hệ điều hành, CPU, RAM, phiên bản runtime cụ thể.
DỮ LIỆU: số byte/request, phân bố khóa, mức trùng lặp.
TẢI: concurrency, request/giây, thời gian chạy thử.
SỐ ĐO: p50/p95/p99, throughput, peak RSS, CPU, lỗi.
PHẠM VI: có/không tính TLS, xác thực, DB, queue.
KẾT LUẬN: chỉ đúng trong những điều kiện đã ghi.
~~~

Đây là **mẫu báo cáo**, không phải bằng chứng rằng đã chạy thử ứng viên nào.

### 22.3. Đừng nhầm benchmark với độ phức tạp

Một hàm O(n²) có thể nhanh hơn O(n log n) trên n nhỏ. Một vài số đo không chứng minh được Big-O của chương trình trên mọi n. Phải phân tích **cấu trúc thuật toán**, đồng thời đo thực tế để hiểu hằng số và nút thắt của hệ thống.

## 23. Đổi ngôn ngữ giữa dự án: tính tổng chi phí di chuyển

Một quyết định “viết lại bằng ngôn ngữ mới” không chỉ là thay cú pháp. Cần tính:

- Thời gian chuyển mã và kiểm thử tương đương.
- Tương thích dữ liệu và API.
- Hệ sinh thái thư viện thay thế.
- Công cụ build, CI, monitoring, deployment.
- Đào tạo đội ngũ và chuyển giao vận hành.
- Rủi ro lỗi mới trong giai đoạn thay đổi.
- Khả năng rollback và tiếp tục xử lý dữ liệu cũ.

### 23.1. Khi nào không cần viết lại toàn bộ?

Nếu 90% độ trễ đến từ DB hoặc mạng, việc chuyển toàn bộ service sang ngôn ngữ có vòng lặp CPU nhanh hơn có thể chỉ tạo lợi ích nhỏ. Có thể:

- Tạo chỉ mục DB phù hợp.
- Gom các lời gọi API theo lô.
- Chuyển thuật toán O(n²) thành O(n log n) hoặc O(n) khi phù hợp.
- Chỉ tối ưu một module CPU-bound.
- Sử dụng thư viện native hoặc dịch vụ chuyên biệt cho điểm nghẽn.

**Đo và profile trước khi quyết định viết lại.**

### 23.2. Di chuyển tăng dần

Một phương án thường ít rủi ro hơn là:

1. Giữ hệ thống cũ hoạt động.
2. Chọn chức năng có ranh giới API rõ.
3. Tạo bản mới, kiểm thử kết quả tương đương.
4. Chạy shadow traffic hoặc phân phối một phần tải nếu hạ tầng cho phép.
5. Đo hiệu năng và tác động dữ liệu.
6. Có kế hoạch rollback trước khi tăng lưu lượng.

Không nên phát hành bản mới chỉ vì mã biên dịch thành công hoặc một bộ unit test nhỏ đã PASS.

## 24. Những ngộ nhận thường gặp khi chọn ngôn ngữ

| Ngộ nhận | Vì sao không đủ căn cứ? | Cách đánh giá đúng |
| --- | --- | --- |
| “Ngôn ngữ biên dịch luôn nhanh hơn ngôn ngữ thông dịch” | Runtime/JIT/thư viện native và workload khác nhau | Benchmark triển khai cụ thể |
| “Một ngôn ngữ xử lý được tất cả thì nên dùng cho tất cả” | Mỗi thành phần có ràng buộc khác | Chọn theo môi trường và chi phí tích hợp |
| “Ngôn ngữ nhiều người dùng nhất luôn tốt nhất” | Độ phổ biến không chứng minh phù hợp target/SDK | Kiểm tra điều kiện bắt buộc |
| “Chạy nhanh nhất là quan trọng nhất” | Có thể vượt RAM, khó vận hành, thiếu bảo mật | Xét nhiều tiêu chí và ưu tiên ràng buộc |
| “Ngôn ngữ có kiểu tĩnh thì không còn lỗi logic” | Type checker không hiểu toàn bộ nghiệp vụ | Test, bất biến, contract và review |
| “Ngôn ngữ memory-safe thì ứng dụng an toàn tuyệt đối” | Vẫn có lỗi phân quyền, injection, DoS | Thiết kế bảo mật nhiều lớp |
| “Tất cả tác vụ backend đều giống nhau” | I/O-bound khác CPU-bound | Phân loại workload và đo |
| “Đổi ngôn ngữ sẽ sửa thuật toán chậm” | O(n²) vẫn là O(n²) nếu thuật toán không đổi | Phân tích thuật toán trước |
| “Dùng JSON thì hai ngôn ngữ hiểu dữ liệu giống nhau” | Khác kiểu số, thời gian, null, Unicode | Schema và kiểm thử hợp đồng |
| “Nhiều thread nghĩa là chắc chắn song song nhanh hơn” | Race, contention, GIL/runtime, I/O | Đo concurrency và correctness |
| “Bản thử Hello World chạy được là đủ” | Chưa thử SDK và yêu cầu khó nhất | POC trên trường hợp rủi ro cao |
| “Một bản viết lại sẽ không gây lỗi nếu test cũ PASS” | Tác dụng phụ, dữ liệu và môi trường có thể khác | Test tích hợp, shadow, rollback |
| “Ít dòng mã là chi phí thấp nhất” | Bảo trì, kiểm thử, dependency, vận hành | Tính tổng vòng đời |
| “Nên chọn công nghệ mới nhất” | Mức trưởng thành và hỗ trợ chưa chắc phù hợp | Đánh giá tài liệu, hỗ trợ, tính ổn định |

## 25. Bài tập vận dụng

### Bài 1 — Ràng buộc hay sở thích?

Một thiết bị chỉ có 64 KiB RAM, sử dụng SDK hỗ trợ một số toolchain; nhóm lại thích ngôn ngữ X vì cú pháp đẹp. Hãy phân loại từng yếu tố thành **điều kiện bắt buộc**, **tiêu chí đánh đổi** hoặc **sở thích cá nhân**. Phương án bị loại khi nào?

### Bài 2 — Web frontend

Bạn làm ứng dụng câu hỏi trắc nghiệm chạy trong trình duyệt, cần bàn phím, lưu tạm trạng thái và gọi REST API. Hãy nêu lý do JavaScript/TypeScript thường được xem xét, khi nào dùng WebAssembly, và vì sao WebAssembly không tự thay toàn bộ API trình duyệt.

### Bài 3 — Dữ liệu lớn

Một pipeline xử lý hàng triệu bản ghi bằng cách gọi API mạng cho từng bản ghi. Trước khi chuyển ngôn ngữ Python sang Go/Rust/C++, bạn cần đo gì? Đề xuất một cách giảm số lượt khứ hồi mà không phải đổi ngôn ngữ.

### Bài 4 — Thư viện native

Một nhóm dùng Python gọi thư viện tính toán số đã vectorized. Vì sao không thể kết luận mọi phép tính trong dự án chạy ở tốc độ của vòng lặp Python thuần? Hãy đề xuất cách profile để xác định lớp tốn CPU.

### Bài 5 — Kiểu và runtime validation

Một API TypeScript khai báo `score: number`, nhưng nhận JSON `{"score":"60"}`. Type annotation có tự từ chối giá trị lúc runtime không? Viết điều kiện kiểm tra số nguyên trong [0, 100].

### Bài 6 — Bộ nhớ

Một ứng dụng chạy trong container 128 MiB, xử lý tệp 1 GiB. Vì sao không nên nạp toàn bộ tệp vào RAM? Hãy mô tả chiến lược xử lý theo luồng và những yếu tố cần đo ngoài O(1) bộ nhớ phụ của vòng đếm.

### Bài 7 — Đồng thời và song song

Một API có 1.000 kết nối đang chờ I/O, trong khi một chương trình khác tính toán ma trận lớn. Hãy phân biệt yêu cầu concurrency và parallelism của hai bài toán; nêu loại kiểm thử cần thực hiện.

### Bài 8 — Chọn ngôn ngữ cho API

Đội ngũ biết Python và TypeScript, hạ tầng triển khai Linux, phần lớn tác vụ là DB I/O. Hãy đề xuất ít nhất hai ứng viên, ba tiêu chí phải kiểm chứng, và nêu vì sao không thể chọn chỉ bằng benchmark vòng lặp CPU.

### Bài 9 — Hệ thống nhúng

Một chip chỉ hỗ trợ một tập toolchain và có giới hạn thời gian phản ứng. Nếu một ngôn ngữ có mô hình memory safety tốt nhưng chưa có thư viện driver cho chip, bạn đánh đổi ra sao? Khi nào không nên chọn?

### Bài 10 — Chi phí chuyển đổi

Một dịch vụ Java ổn định có p99 chậm. Nhóm muốn viết lại bằng Rust. Hãy liệt kê tối thiểu sáu thông tin cần thu thập **trước khi viết lại**, bao gồm profile, DB, RAM, đội ngũ và rollback.

### Bài 11 — Hệ thống nhiều ngôn ngữ

Thiết kế một nền tảng học tập có frontend, API, worker chấm bài và pipeline dữ liệu. Hãy đề xuất các ngôn ngữ **có thể** dùng theo từng thành phần, hợp đồng giao tiếp, rủi ro và những điều kiện cần đo. Không cần chọn một ngôn ngữ cho tất cả.

### Bài 12 — Bảng trọng số

Từ bảng A/B/C ở phần 21, hãy tự tính điểm. Nếu hiệu năng tăng trọng số, tiêu chí nào khác phải giảm để tổng trọng số vẫn bằng 1? Khi phương án vượt giới hạn RAM cứng, có được giữ lại chỉ vì điểm cao không?

*Đáp án đối chiếu:* Điểm minh họa A = 4,30; B = 4,10; C = 4,15. Khi vi phạm một ràng buộc cứng, phương án cần bị loại hoặc thiết kế lại, không được “bù điểm”.

### Bài 13 — Benchmark công bằng

Hai API giải cùng một bài toán, một dùng truy vấn DB từng bản ghi, một dùng truy vấn batch. Chúng có thể được so theo “độ nhanh của ngôn ngữ” không? Hãy nêu cách tách **khác biệt kiến trúc** khỏi **khác biệt runtime**.

### Bài 14 — Ngữ nghĩa xuyên ngôn ngữ

Một dịch vụ gửi định danh `"000123"` và timestamp dạng số. Dịch vụ khác chuyển ID thành số 123, rồi hiểu timestamp theo mili giây thay vì giây. Đây là vấn đề ngôn ngữ, schema hay nghiệp vụ? Hãy viết lại hợp đồng dữ liệu.

### Bài 15 — Bảo mật

Một dịch vụ chạy mã do người dùng nộp trong tiến trình chính vì “ngôn ngữ đã memory-safe”. Giải thích vì sao lựa chọn đó chưa đảm bảo an toàn; nêu những loại cách ly và giới hạn tài nguyên cần xem.

### Bài 16 — Điểm giao về hiệu năng

Cho hai phương án giả định có chi phí:

\[
T_A(n)=50n,\quad T_B(n)=n^2.
\]

Hỏi khi n = 10 và n = 1.000, phương án nào làm ít thao tác hơn? Chúng bằng nhau ở n dương nào? Vì sao bậc tăng trưởng không đủ để quyết định cho mọi n?

*Đáp án đối chiếu:* B thắng tại n = 10; A thắng tại n = 1.000; bằng nhau tại n = 50. Các hằng số và miền n ảnh hưởng lựa chọn.

### Bài 17 — Thiết kế POC

Giả sử chọn ngôn ngữ cho worker chấm bài cần xử lý 10.000 yêu cầu/ngày và một số bài có thể chạy vô hạn. Hãy đề xuất POC kiểm tra **timeout, giới hạn RAM, đầu ra quá lớn, restart, retry và cô lập mã**, ngoài benchmark đơn thuần.

### Bài 18 — Ra quyết định có trách nhiệm

Một nhóm đã quen một ngôn ngữ, nhưng sản phẩm mới có SDK chỉ hỗ trợ ngôn ngữ khác. Hãy lập bản quyết định một trang gồm: điều kiện cứng, ứng viên, bằng chứng SDK, chi phí học, rủi ro bảo trì, POC và phương án dự phòng.

## 26. Checklist trước khi chọn hoặc đổi ngôn ngữ

1. **Bài toán có đặc tả rõ chưa?** Đầu vào, đầu ra, tính đúng, trường hợp lỗi, độ chính xác.
2. **Môi trường đích là gì?** Browser, Android/iOS, server, hệ điều hành, chip, cloud, edge.
3. **Điều kiện nào là bắt buộc?** SDK, target, RAM, thời hạn, quyền, yêu cầu hỗ trợ.
4. **Đầu vào lớn thế nào?** n, m, byte, số yêu cầu, mức đồng thời, phân bố dữ liệu.
5. **Đã chọn đúng thuật toán và cấu trúc dữ liệu chưa?** Có đang đổ lỗi cho ngôn ngữ vì thuật toán O(n²)?
6. **Mục tiêu hiệu năng cụ thể là gì?** p99, throughput, CPU, cold start, peak RAM, binary size.
7. **Cơ chế thực thi nào được dùng?** Compiler, runtime, JIT/AOT, GC, FFI, native library.
8. **Mô hình kiểu và lỗi có phù hợp không?** Runtime validation, exception/result, kiểm thử.
9. **Concurrency và parallelism được yêu cầu theo nghĩa nào?** I/O, CPU, nhiều worker, race, đồng bộ.
10. **Hệ sinh thái có thư viện/SDK cần thiết không?** Có được bảo trì và hỗ trợ nền tảng đích?
11. **Nhóm có khả năng làm và bảo trì không?** Kỹ năng, tài liệu, tuyển dụng, tốc độ review.
12. **Build và deploy có khả thi không?** Kiến trúc, ABI, package, CI, observability, rollback.
13. **Rủi ro bảo mật đã được đánh giá chưa?** Memory safety, injection, phân quyền, sandbox, dependency.
14. **Tích hợp với hệ thống cũ thế nào?** JSON/schema, số lớn, thời gian, protocol, FFI.
15. **Đã chạy POC có điều kiện đại diện chưa?** Thao tác khó nhất, dữ liệu xấu, tải, lỗi.
16. **Phép đo có công bằng và tái lập được không?** Cùng chức năng, môi trường, phần xử lý, phiên bản.
17. **Có ghi lý do và giả định lựa chọn không?** Biết khi nào cần xem xét lại quyết định.
18. **Có đang thêm ngôn ngữ chỉ vì sở thích không?** Lợi ích có bù chi phí đa toolchain và tích hợp không?
19. **Nếu đổi ngôn ngữ, có cần viết lại tất cả?** Có thể tối ưu một thành phần hoặc dùng native library?
20. **Có phương án dự phòng không?** Rollback, giới hạn tài nguyên, đào tạo, điều chỉnh kiến trúc.

## Ghi nhớ

- **Ngôn ngữ phù hợp phụ thuộc bài toán và bối cảnh**; không có bảng xếp hạng chung đúng với mọi sản phẩm.
- Phải phân biệt **ngôn ngữ, runtime, compiler, framework, thư viện, toolchain và nền tảng đích**. Cùng một ngôn ngữ có thể có nhiều triển khai với đặc tính khác nhau.
- **Điều kiện bắt buộc** như hỗ trợ thiết bị và giới hạn RAM phải được xét trước khi đánh đổi những tiêu chí có thể chấm điểm.
- Tối ưu **thuật toán và cấu trúc dữ liệu** thường quan trọng không kém, đôi khi quan trọng hơn, việc đổi runtime hoặc ngôn ngữ. Big-O nói về tăng trưởng, benchmark nói về phép đo thực tế.
- **Hiệu năng** gồm latency, thông lượng, cold start, CPU, RAM và độ ổn định; các chỉ tiêu có thể xung đột nhau.
- **Hệ kiểu, memory safety, concurrency và GC** có những ưu điểm và giới hạn riêng; chúng không tự chứng minh tính đúng nghiệp vụ, bảo mật hay deadline.
- **Thư viện, SDK, đội ngũ, quy trình build, triển khai và vận hành** là phần thiết yếu trong tổng chi phí vòng đời phần mềm.
- **Nhiều ngôn ngữ trong một hệ thống** có thể hợp lý khi các thành phần cần những khả năng khác nhau, nếu hợp đồng dữ liệu và cách vận hành được quản lý tốt.
- Một quyết định tốt có **giả định rõ, bằng chứng POC/benchmark có kiểm soát, phương án rollback và điều kiện xem xét lại**.

**Câu hỏi tự kiểm tra:** Nếu một ngôn ngữ tạo bản thử nhanh nhất, ngôn ngữ khác có benchmark CPU tốt hơn, và ngôn ngữ thứ ba có SDK phù hợp thiết bị đích, bạn sẽ xác định những **điều kiện loại trừ**, **tiêu chí đánh đổi**, **rủi ro nhóm** và **phép đo** nào để chọn phương án đáp ứng yêu cầu thực tế thay vì chọn theo cảm tính?
