# Phân biệt dữ liệu thực thi, báo cáo XML và báo cáo HTML

## 1. Ba dạng dữ liệu phục vụ ba mục đích khác nhau

Trong continuous inspection, coverage (độ bao phủ kiểm thử) cho biết phần mã nào đã được thực thi trong các lần chạy test. Để tính và sử dụng chỉ số này, quy trình thường tạo ra nhiều loại tệp hoặc dữ liệu ở các giai đoạn khác nhau.

Cần phân biệt ba khái niệm:

- **Dữ liệu thực thi (execution data):** thông tin được thu thập trong lúc chương trình chạy test, cho biết các probe, dòng, nhánh hoặc đơn vị mã mà runtime đã đi qua theo cách đo của công cụ.
- **Báo cáo XML:** biểu diễn kết quả coverage dưới dạng có cấu trúc, phù hợp để máy đọc, tích hợp vào CI, quality platform hoặc hệ thống tổng hợp.
- **Báo cáo HTML:** bản trình bày trực quan để con người xem tỷ lệ coverage, package, class, file, dòng và nhánh được bao phủ.

Ba dạng này có liên hệ trong cùng một quy trình nhưng không đồng nghĩa. Dữ liệu thực thi là đầu vào hoặc bằng chứng runtime để công cụ phân tích. XML và HTML thường là hai dạng báo cáo được tạo từ kết quả phân tích đó, phục vụ hai nhóm người dùng khác nhau.

Một file execution data không nhất thiết có thể mở trực tiếp bằng trình soạn thảo văn bản. XML có cấu trúc để tích hợp tự động. HTML giúp reviewer điều hướng và xem chi tiết. Việc có HTML không bảo đảm CI đã nhận XML; việc có XML không chứng minh dữ liệu runtime được tạo từ đúng commit.

## 2. Vòng đời tạo dữ liệu coverage

Một quy trình phổ biến có các bước:

1. Công cụ coverage chuẩn bị hoặc instrument chương trình, hoặc gắn agent để quan sát quá trình thực thi.
2. Unit test, integration test hoặc các test khác chạy chương trình.
3. Công cụ ghi lại dữ liệu thực thi trong suốt các test session.
4. Công cụ phân tích dữ liệu thực thi cùng thông tin build, bytecode/binary và source tương ứng.
5. Công cụ tính line, branch, instruction, method hoặc các measure khác tùy khả năng.
6. Công cụ xuất báo cáo XML cho hệ thống tự động và HTML cho người đọc.
7. CI hoặc quality platform nhập XML, trong khi developer mở HTML để xem vị trí chi tiết.

Luồng tổng quát:

~~~mermaid
flowchart TD
    A[Source code và cấu hình build] --> B[Build / compile]
    B --> C[Instrument hoặc gắn coverage agent]
    C --> D[Chạy unit và integration tests]
    D --> E[Dữ liệu thực thi coverage]
    B --> F[Class / binary và source mapping]
    E --> G[Phân tích coverage]
    F --> G
    G --> H[Báo cáo XML]
    G --> I[Báo cáo HTML]
    H --> J[CI / quality platform]
    I --> K[Developer / reviewer]
~~~

Tùy công cụ, bước instrument có thể diễn ra khi compile, khi JVM/runtime khởi động hoặc qua cơ chế khác. Một số nền tảng lưu dữ liệu runtime trong file nhị phân; một số gửi dữ liệu đến collector hoặc server. Sơ đồ là mô hình khái niệm, không phải quy định chung về tên lệnh hay định dạng file.

## 3. Dữ liệu thực thi là gì?

Dữ liệu thực thi là bản ghi mà công cụ thu thập khi test chạy. Nó mô tả phần chương trình đã được chạm tới theo cơ chế đo của công cụ.

Ví dụ, với công cụ đo coverage dựa trên instrumentation, công cụ có thể chèn probe vào bytecode hoặc gắn agent để ghi nhận probe nào đã được kích hoạt. Sau khi test kết thúc, dữ liệu được ghi lại để công cụ phân tích.

Execution data có thể chứa hoặc tham chiếu đến:

- Định danh class, module hoặc đơn vị mã được đo.
- Probe hoặc vùng mã đã được thực thi.
- Thông tin session hoặc test run.
- Dấu vết cần thiết để liên kết dữ liệu runtime với class/binary tương ứng.
- Metadata phụ thuộc công cụ và phiên bản.

Không có một định dạng execution data chung cho mọi ngôn ngữ và công cụ. Nó có thể là file nhị phân, dữ liệu trong bộ nhớ, tệp trung gian hoặc dữ liệu được gửi đến một dịch vụ thu thập.

### 3.1. Execution data thường không phải báo cáo dành cho người đọc

Dữ liệu thực thi thường không chứa cách trình bày đầy đủ như tên package dễ đọc, source code được tô màu hay bảng tổng hợp cho reviewer. Một file nhị phân có thể không mở được bằng text editor; nếu mở được, nội dung cũng không nhất thiết có ý nghĩa với con người.

Công cụ cần thêm thông tin build và source mapping để chuyển dữ liệu runtime thành số liệu coverage. Chỉ có execution data thường chưa đủ để tạo báo cáo đầy đủ nếu thiếu class/binary đúng phiên bản hoặc thiếu source tương ứng.

### 3.2. Vì sao phải giữ đúng class/binary của lần chạy?

Dữ liệu thực thi thường được liên kết với class hoặc binary đã chạy. Nếu lấy execution data từ một build rồi phân tích bằng class file được biên dịch từ commit khác, công cụ có thể:

- Không khớp định danh class hoặc checksum.
- Không ánh xạ probe với dòng source đúng.
- Báo cáo thiếu class hoặc thiếu dữ liệu.
- Tính sai hoặc bỏ qua một phần coverage.
- Hiển thị cảnh báo về dữ liệu không tương thích.

Vì vậy, nên tạo execution data và báo cáo từ cùng một commit, build và tập class tương ứng. Khi test chạy trên artifact đã biên dịch, không nên thay class file giữa lúc chạy test và lúc tạo báo cáo.

## 4. Instrumentation và thu thập dữ liệu khi test chạy

Instrumentation là một cách để công cụ quan sát việc thực thi chương trình. Tùy công cụ, có thể có các phương pháp:

- **Compile-time instrumentation:** mã hoặc bytecode được biến đổi trong quá trình build để ghi nhận hoạt động.
- **Runtime agent:** agent được nạp khi chương trình chạy và thu thập dữ liệu.
- **Source instrumentation:** mã nguồn được biến đổi hoặc bọc thêm lệnh đo trước khi chạy.
- **Runtime/API integration:** framework hoặc runtime cung cấp hook để thu thập thông tin thực thi.

Một số công cụ kết hợp nhiều phương pháp. Không phải mọi loại coverage đều cần cùng cơ chế.

Khi thiết lập test, cần xác nhận agent hoặc instrumentation thực sự được bật cho tiến trình cần đo. Nếu test chạy ở process con, container khác hoặc dịch vụ tách biệt, dữ liệu có thể không được thu thập nếu cấu hình không truyền sang môi trường đó.

### 4.1. Unit test và integration test

Unit test thường chạy các đơn vị nhỏ trong cùng process hoặc môi trường kiểm soát. Integration test có thể khởi động ứng dụng, worker hoặc nhiều dịch vụ. Do đó, dữ liệu có thể được ghi ở nhiều session hoặc nhiều process.

Nếu nhóm muốn tổng hợp coverage của cả unit và integration test, cần kiểm tra:

- Mỗi test task có tạo execution data không?
- Các file dữ liệu có được lưu ở đường dẫn riêng để tránh ghi đè không?
- Công cụ có hỗ trợ merge/aggregate nhiều session không?
- Các module được đo có cùng build và cùng phiên bản source không?
- Dữ liệu từ process con hoặc container có được chuyển về nơi tổng hợp không?

Chỉ merge các execution data tương thích. Việc gộp dữ liệu từ nhiều commit hoặc nhiều phiên bản class khác nhau có thể tạo báo cáo sai lệch.

### 4.2. Test không chạy không tạo bằng chứng coverage

Nếu một test bị skip, không được discovery hoặc dừng trước khi thực thi, nó không đóng góp các probe được kích hoạt. Nếu toàn bộ test task không chạy, có thể không có execution data hoặc dữ liệu rỗng.

Một báo cáo coverage 0% có thể phản ánh không có mã nào được thực thi, nhưng cũng có thể là dấu hiệu test report không được tạo, agent không hoạt động hoặc dữ liệu không được tìm thấy. Cần kiểm tra log và cấu hình trước khi kết luận mã hoàn toàn không được test.

## 5. Các measure được tính từ dữ liệu thực thi

Coverage không chỉ có một định nghĩa. Công cụ có thể đo nhiều loại đơn vị khác nhau:

- **Line coverage:** tỷ lệ dòng executable được thực thi ít nhất một lần.
- **Statement coverage:** tỷ lệ câu lệnh được thực thi, nếu ngôn ngữ và công cụ hỗ trợ.
- **Branch coverage:** tỷ lệ nhánh điều khiển được thực thi, ví dụ nhánh true/false của điều kiện.
- **Instruction coverage:** tỷ lệ instruction hoặc đơn vị bytecode được thực thi.
- **Method/function coverage:** tỷ lệ method hoặc function được gọi.
- **Condition coverage:** tỷ lệ điều kiện con nhận các giá trị cần đo, tùy công cụ.

Cách định nghĩa và mẫu số có thể khác nhau. Hai công cụ có thể báo coverage khác nhau trên cùng test suite do cách instrument, loại mã được tính và quy tắc loại trừ khác nhau.

Ví dụ minh họa:

~~~text
if (amount > 0) {
    charge(amount);
} else {
    reject();
}
~~~

Nếu test chỉ chạy trường hợp amount lớn hơn 0, dòng gọi charge có thể được thực thi nhưng nhánh else chưa chạy. Line coverage và branch coverage vì vậy có thể cho kết quả khác nhau.

Coverage cho biết test đã đi qua phần mã nào. Nó không tự chứng minh test đã xác minh kết quả đúng. Một test có thể gọi hàm nhưng không có assertion kiểm tra kết quả trả về.

## 6. Báo cáo XML là gì?

XML là định dạng dữ liệu có cấu trúc, thường được dùng để trao đổi kết quả giữa các công cụ. Coverage XML có thể biểu diễn thông tin ở cấp project, package, class, file, method, line và branch tùy schema.

CI hoặc quality platform có thể đọc XML để:

- Nhập line/branch coverage.
- Liên kết coverage với file source.
- Hiển thị coverage trên PR hoặc dashboard.
- Tính new-code coverage hoặc overall coverage.
- Áp dụng điều kiện quality gate.
- Lưu lịch sử và tổng hợp theo project/module.

### 6.1. XML dành cho máy đọc và tích hợp

Khác với HTML, XML có cấu trúc dữ liệu rõ ràng. Một parser có thể đọc thuộc tính, phần tử và quan hệ giữa các cấp để lấy số liệu mà không cần phân tích cách trình bày giao diện.

Tuy nhiên, không có một schema XML coverage phổ quát cho mọi công cụ. Một số hệ sinh thái dùng định dạng Cobertura; một số dùng định dạng JaCoCo; các nền tảng khác có schema riêng hoặc chuyển đổi qua định dạng trung gian. CI phải được cấu hình để nhận đúng loại XML.

### 6.2. Ví dụ XML minh họa

Đoạn sau chỉ minh họa cách biểu diễn coverage có cấu trúc; tên phần tử và thuộc tính không phải schema chuẩn của mọi công cụ:

~~~xml
<coverage line-rate="0.82" branch-rate="0.75">
  <file path="src/PaymentService.java">
    <line number="18" hits="4"/>
    <line number="19" hits="0"/>
    <line number="20" hits="2"/>
  </file>
</coverage>
~~~

Trong ví dụ, thuộc tính hits minh họa số lần dòng được thực thi. Một schema thực tế có thể dùng tên trường, cấp cấu trúc và cách biểu diễn khác.

### 6.3. XML cần đường dẫn source có thể ánh xạ

Một báo cáo XML có thể chứa đường dẫn tương đối, tuyệt đối hoặc tên file theo quy tắc của công cụ. Nếu CI chạy trong container, workspace khác hoặc agent khác, đường dẫn trong XML có thể không khớp với source hiện tại.

Cần xác nhận:

- Đường dẫn trong XML có thể được quality platform ánh xạ đến source không?
- File được tham chiếu có tồn tại trong checkout của commit đang phân tích không?
- Phân biệt đúng source root, module root và thư mục generated code không?
- Tên file có phân biệt chữ hoa/chữ thường trong môi trường chạy không?
- XML có chứa đủ thông tin line/branch mà nền tảng cần không?

XML hợp lệ về cú pháp vẫn có thể không được nhập nếu schema hoặc đường dẫn không phù hợp.

## 7. Báo cáo HTML là gì?

HTML coverage là báo cáo trực quan được tạo để developer, reviewer và người phụ trách chất lượng đọc. Nó thường có trang tổng quan và các trang chi tiết có thể điều hướng.

Một báo cáo HTML có thể hiển thị:

- Tỷ lệ coverage tổng thể.
- Coverage theo project, package, module hoặc class.
- Bảng xếp hạng file có coverage thấp.
- Dòng source đã được thực thi hoặc chưa được thực thi.
- Nhánh điều khiển đã chạy và nhánh còn thiếu.
- Màu sắc hoặc ký hiệu để nhận biết phần covered, missed hoặc partially covered.
- Liên kết từ tổng quan đến class, method và dòng cụ thể.

HTML giúp người đọc hiểu nơi nào chưa có test và chọn phần cần bổ sung. Nó không phải định dạng trao đổi dữ liệu ổn định như XML.

### 7.1. HTML phục vụ điều tra và review

Ví dụ, dashboard tổng quan cho thấy package billing có coverage thấp. Người review có thể mở package, chọn class PaymentService, rồi xem những dòng và nhánh chưa được thực thi.

Từ đó, nhóm có thể xác định:

- Logic nào chưa có test.
- Nhánh lỗi hoặc giá trị biên nào chưa được chạy.
- File nào có nhiều dòng chưa được bao phủ.
- Khu vực nào cần bổ sung test hoặc xem lại cách thiết kế.

HTML giúp điều hướng và hiểu kết quả, nhưng người đọc vẫn cần kiểm tra test assertion và yêu cầu nghiệp vụ. Một dòng được đánh dấu covered không chứng minh hành vi của dòng đó đã được xác minh.

### 7.2. HTML không phải nguồn dữ liệu tích hợp mặc định

Một số hệ thống CI có thể lưu hoặc xuất bản HTML như artifact để người dùng mở. Tuy nhiên, quality platform thường cần XML hoặc định dạng machine-readable được hỗ trợ để nhập số liệu.

Không nên cấu hình một bước import XML bằng cách trỏ đến index.html. HTML có thể chứa số liệu được render cho người đọc nhưng không tuân theo schema import mà API yêu cầu.

Ngược lại, có XML không đồng nghĩa đã có HTML. Muốn xem chi tiết trực quan, pipeline cần tạo HTML hoặc dùng giao diện của quality platform nếu nền tảng có chức năng tương đương.

## 8. So sánh ba loại dữ liệu

| Tiêu chí | Dữ liệu thực thi | Báo cáo XML | Báo cáo HTML |
|---|---|---|---|
| Được tạo khi nào? | Trong hoặc ngay sau khi test chạy | Sau khi phân tích execution data | Sau khi phân tích coverage |
| Mục đích | Ghi nhận bằng chứng runtime | Trao đổi và nhập dữ liệu tự động | Xem và điều tra bằng mắt |
| Đối tượng sử dụng chính | Coverage tool/collector | CI, quality platform, parser | Developer, reviewer, QA |
| Cấu trúc | Thường phụ thuộc công cụ; có thể nhị phân | XML có schema | HTML, CSS, JavaScript và tài nguyên liên quan |
| Có thể đọc trực tiếp? | Thường không thuận tiện | Có thể đọc, nhưng thường cần parser để xử lý | Có thể mở bằng trình duyệt |
| Chứa source được tô màu? | Thường không | Thường không | Thường có nếu công cụ hỗ trợ |
| Dùng làm đầu vào import coverage? | Thường cần công cụ phân tích chuyển đổi trước | Thường có, nếu đúng schema | Thường không |
| Dùng để xem dòng chưa được test? | Không thuận tiện | Có thể suy ra từ dữ liệu nhưng khó xem trực quan | Phù hợp nhất |
| Phụ thuộc build/source tương ứng? | Có | Có | Có |

Điểm cốt lõi: execution data ghi nhận việc chạy; XML trao đổi kết quả có cấu trúc; HTML trình bày kết quả để con người điều tra.

## 9. Ví dụ cấu trúc artifact trong một pipeline

Tên file phụ thuộc công cụ và cấu hình. Một cấu trúc minh họa có thể là:

~~~text
build/
  coverage/
    runtime-data/
      coverage.exec
    reports/
      coverage.xml
      html/
        index.html
        package-summary.html
        source/
          PaymentService.html
~~~

Trong ví dụ này:

- coverage.exec đại diện cho execution data theo một công cụ cụ thể.
- coverage.xml là báo cáo machine-readable.
- html/index.html là trang tổng quan của báo cáo HTML.
- Các trang bên dưới hiển thị package, class hoặc source chi tiết.

Đây chỉ là tên ví dụ. Công cụ khác có thể tạo .dat, .profdata, .info, cobertura.xml, jacoco.xml hoặc cấu trúc thư mục khác. Không nên chỉ dựa vào phần mở rộng để kết luận file có thể được import; cần kiểm tra định dạng và schema thực tế.

## 10. Cấu hình CI để tạo và sử dụng đúng báo cáo

Một pipeline thường cần tách các bước sau:

### Bước 1: Build và chạy test với coverage enabled

Cấu hình agent hoặc instrumentation cho đúng tiến trình. Đảm bảo test chạy trên đúng commit và không vô tình dùng lại dữ liệu từ build trước.

### Bước 2: Lưu execution data

Chọn đường dẫn ổn định và bảo đảm các test task không ghi đè dữ liệu của nhau. Nếu có nhiều module hoặc nhiều process, dùng cách đặt tên hoặc thư mục riêng.

### Bước 3: Tổng hợp và tạo báo cáo

Dùng class/binary và source đúng với lần chạy để phân tích execution data. Nếu cần gộp unit test và integration test, xác minh các file dữ liệu tương thích rồi merge theo hướng dẫn công cụ.

### Bước 4: Xuất XML và HTML

Cấu hình rõ cả hai đầu ra nếu nhóm cần cả tích hợp tự động lẫn xem chi tiết. Kiểm tra file được tạo tại đúng đường dẫn và không rỗng.

### Bước 5: Import XML vào quality platform

Cấu hình đúng đường dẫn, định dạng và module mapping. Đảm bảo bước import chạy sau khi XML đã được tạo và trước khi máy chủ đánh giá coverage hoặc quality gate.

### Bước 6: Lưu HTML làm artifact

Đính kèm thư mục HTML hoặc publish theo cơ chế artifact nội bộ để reviewer có thể mở báo cáo. Nếu HTML gồm nhiều file liên kết, phải lưu toàn bộ thư mục thay vì chỉ lưu index.html.

### Bước 7: Xác minh kết quả

Kiểm tra CI log, trạng thái import, coverage trên dashboard và chi tiết HTML. Nếu các con số không khớp, điều tra commit, phạm vi, exclusions và cách tính trước khi thay đổi ngưỡng gate.

## 11. Những lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Không có execution data | Agent chưa được nạp, test không chạy, process khác không được instrument | Kiểm tra cấu hình runtime, test log và file output |
| Execution data rỗng | Test bị skip, test dừng sớm hoặc không chạy mã thuộc phạm vi | Kiểm tra số test thực thi và log session |
| Có execution data nhưng không tạo được report | Thiếu class/binary, sai phiên bản hoặc lỗi phân tích | Xác nhận build output và execution data cùng commit |
| XML không được import | Sai schema, sai đường dẫn hoặc parser không hỗ trợ định dạng | Đọc lỗi import và tài liệu định dạng được hỗ trợ |
| HTML mở được nhưng dashboard không có coverage | Chưa tạo XML hoặc bước import chưa chạy | Kiểm tra artifact XML và log quality scanner |
| XML có dữ liệu nhưng HTML thiếu trang/source | Thiếu source, class hoặc report task chưa tạo đầy đủ | Kiểm tra cấu hình report và source root |
| Coverage bằng 0% bất thường | Test không chạy, report sai commit, mapping lỗi hoặc phạm vi loại trừ | Kiểm tra execution data, source mapping và commit |
| Coverage thay đổi mạnh giữa các lần chạy | Test không ổn định, khác phạm vi, khác build hoặc merge dữ liệu sai | So sánh commit, test suite, exclusions và tool version |
| Báo cáo có class không còn trong source | Dùng class file cũ hoặc report artifact tồn dư | Xóa output build theo quy trình sạch và tạo lại từ cùng commit |
| Link trong HTML bị hỏng | Chỉ lưu index hoặc thiếu tài nguyên đi kèm | Publish toàn bộ thư mục report giữ nguyên cấu trúc |

Khi điều tra, nên lần theo thứ tự: test có chạy không, execution data có được tạo không, report có được tạo không, XML có được import không và HTML có đầy đủ tài nguyên không. Cách này giúp xác định lỗi nằm ở thu thập, phân tích, tích hợp hay trình bày.

## 12. Bảo đảm tính nhất quán giữa execution data, XML và HTML

Ba dạng dữ liệu chỉ có thể so sánh khi chúng xuất phát từ cùng một lần phân tích hoặc từ các dữ liệu được tổng hợp có chủ đích.

Nên kiểm tra:

- Cùng commit SHA và branch.
- Cùng build output hoặc class/binary.
- Cùng tập source và exclusions.
- Cùng test suite hoặc tập execution data đã được merge.
- Cùng phiên bản công cụ và cấu hình coverage.
- Cùng quy tắc lọc generated code, test code và thư viện bên thứ ba.
- Cùng định nghĩa line/branch coverage khi đối chiếu số liệu.

Nếu XML báo 82% nhưng HTML báo 76%, không nên lập tức kết luận một trong hai file sai. Có thể chúng được tạo từ hai report task khác nhau, dùng khác source set, exclusions hoặc dữ liệu test. Kiểm tra metadata và lệnh tạo report trước khi so sánh.

### 12.1. Tránh tái sử dụng file cũ

Một nguyên nhân phổ biến là CI giữ lại artifact từ lần build trước. Nếu test lần này không tạo execution data nhưng report task vẫn đọc file cũ, pipeline có thể xuất báo cáo trông hợp lệ nhưng không phản ánh commit hiện tại.

Nên dùng thư mục output riêng theo build hoặc xóa output được tạo bởi pipeline theo cách an toàn trước khi chạy. Tránh xóa thư mục dùng chung nếu các job song song đang ghi dữ liệu vào đó.

### 12.2. Gộp dữ liệu có kiểm soát

Nếu cần tổng hợp unit và integration coverage, hãy:

1. Tạo execution data riêng cho từng test task.
2. Xác nhận tất cả task dùng cùng class/binary tương ứng.
3. Merge bằng chức năng của coverage tool.
4. Tạo XML và HTML từ bộ dữ liệu đã tổng hợp.
5. Ghi lại các test suite được đưa vào báo cáo.

Không gộp dữ liệu từ các phiên bản source hoặc build khác nhau chỉ để tăng coverage. Điều đó làm mất ý nghĩa của phép đo.

## 13. Dùng XML và HTML trong quality inspection

### 13.1. XML là đầu vào cho tự động hóa

Quality scanner hoặc CI có thể đọc XML để nhập coverage và tính điều kiện gate. Cần kiểm tra:

- Đúng loại report mà nền tảng hỗ trợ.
- Đường dẫn XML tồn tại tại thời điểm scanner chạy.
- XML không rỗng và đúng schema.
- Source path được ánh xạ đến checkout hiện tại.
- Báo cáo thuộc đúng module và commit.
- Bước import diễn ra trước khi quality gate được đánh giá.

Một scanner có thể hoàn tất thành công nhưng không nhập được coverage nếu cấu hình đường dẫn sai hoặc định dạng không được hỗ trợ. Vì vậy, phải đọc log import thay vì chỉ dựa vào exit code của test.

### 13.2. HTML hỗ trợ review và điều tra

Reviewer có thể dùng HTML để xác định vùng chưa được thực thi và yêu cầu test bổ sung. HTML đặc biệt hữu ích khi cần xem line/branch cụ thể, nhưng nên lưu nó như artifact của đúng build để tránh mở nhầm báo cáo cũ.

### 13.3. Không đồng nhất coverage với chất lượng test

Cả XML và HTML đều có thể cho thấy tỷ lệ coverage, nhưng không thể tự trả lời:

- Assertion có kiểm tra đúng kết quả không?
- Test có bao phủ giá trị biên và trường hợp lỗi không?
- Test có xác minh quyền, dữ liệu và hành vi bảo mật không?
- Test có ổn định hay thường xuyên flaky?
- Những luồng nghiệp vụ quan trọng đã được kiểm thử ở cấp phù hợp chưa?

Coverage là một tín hiệu. Cần kết hợp với review test, mutation testing nếu phù hợp, kiểm thử tích hợp và bằng chứng vận hành.

## 14. Ví dụ thực tế: từ test đến quality gate

Giả sử một dịch vụ Java chạy unit test và integration test trong CI. Nhóm dùng coverage tool để thu thập dữ liệu và tạo báo cáo.

1. Build tạo class file cho commit hiện tại.
2. Test task chạy với coverage agent và ghi execution data cho từng loại test.
3. Pipeline tổng hợp execution data tương thích.
4. Report task tạo coverage.xml và thư mục HTML từ dữ liệu đã thu thập cùng class/source tương ứng.
5. Quality scanner đọc XML theo đường dẫn cấu hình và gửi dữ liệu lên máy chủ.
6. Máy chủ xử lý kết quả và tính new-code coverage.
7. Developer mở HTML artifact để xem class hoặc nhánh chưa được test.
8. CI đọc quality gate của đúng lần phân tích; nếu coverage dưới ngưỡng, PR cần bổ sung test hoặc điều tra dữ liệu trước khi được chấp nhận.

Giả sử XML cho biết new-code line coverage đạt 84% và gate yêu cầu ít nhất 80%. Gate có thể đạt điều kiện coverage. Tuy nhiên, reviewer vẫn xem HTML và test code để xác minh các nhánh quan trọng có assertion phù hợp. Nếu một nhánh xử lý lỗi chưa được chạy, tỷ lệ line coverage tổng thể vẫn có thể cao; nhóm cần quyết định có cần bổ sung branch test hay không.

## 15. Checklist khi tạo và sử dụng coverage report

### Thu thập execution data

- [ ] Coverage agent hoặc instrumentation được bật cho đúng process.
- [ ] Test task thực sự chạy và không bị skip ngoài dự kiến.
- [ ] Execution data được ghi ra đúng đường dẫn.
- [ ] Các process/module khác nhau không ghi đè dữ liệu của nhau.
- [ ] Dữ liệu thuộc đúng commit và build.

### Tạo XML và HTML

- [ ] Có class/binary và source tương ứng với execution data.
- [ ] Các execution data được merge chỉ khi tương thích.
- [ ] XML được tạo đúng schema mà hệ thống tích hợp hỗ trợ.
- [ ] HTML được tạo đầy đủ với các trang và tài nguyên đi kèm.
- [ ] Không sử dụng nhầm report từ lần build trước.

### Tích hợp CI và review

- [ ] Quality scanner trỏ đúng đường dẫn XML.
- [ ] Log xác nhận XML đã được import.
- [ ] Coverage trên dashboard thuộc đúng analysis và commit.
- [ ] HTML artifact có thể mở và điều hướng đầy đủ.
- [ ] Reviewer kiểm tra các dòng/nhánh chưa được thực thi.
- [ ] Coverage được xem cùng assertion, test design và yêu cầu nghiệp vụ.

## 16. Nguyên tắc cần nhớ

Dữ liệu thực thi, báo cáo XML và báo cáo HTML là ba dạng đầu ra có vai trò khác nhau trong quy trình coverage. Execution data ghi nhận bằng chứng runtime; XML cung cấp cấu trúc machine-readable để CI và quality platform tích hợp; HTML trình bày kết quả để developer điều tra và review.

Để các con số đáng tin cậy, cần tạo dữ liệu từ đúng commit, dùng class/binary và source tương ứng, xuất đúng định dạng, cấu hình đường dẫn import chính xác và lưu đầy đủ artifact HTML. Coverage chỉ phản ánh phần mã được thực thi theo cách đo của công cụ; chất lượng test vẫn cần được đánh giá qua assertion, trường hợp biên, kiểm thử bảo mật và yêu cầu nghiệp vụ.
