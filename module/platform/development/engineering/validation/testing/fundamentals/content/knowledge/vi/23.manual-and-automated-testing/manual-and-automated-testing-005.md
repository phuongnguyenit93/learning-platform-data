# Chi phí xây dựng, vận hành và bảo trì phép kiểm thử tự động

> **Mục tiêu học tập:** Sau bài này, người học có thể (1) phân biệt chi phí ban đầu, chi phí chạy và chi phí bảo trì của kiểm thử tự động; (2) lập mô hình tổng chi phí sở hữu (TCO) cho một bộ test trong một khoảng thời gian; (3) so sánh chi phí kiểm thử thủ công với tự động theo số lần chạy và mức độ tham gia của con người; (4) tính điểm hòa vốn và nhận diện những giả định có thể làm kết quả sai lệch; (5) nhận diện chi phí ẩn như dữ liệu, môi trường, CI, flaky test, điều tra cảnh báo và thời gian chờ; (6) chọn test phù hợp để tự động hóa theo tần suất, độ ổn định, rủi ro và khả năng quan sát; (7) đánh giá lợi ích về phản hồi, khả năng lặp lại và giảm rủi ro bên cạnh tiết kiệm giờ công; và (8) xây dựng kế hoạch thử nghiệm, đo lường, bảo trì và xem lại hiệu quả đầu tư.

Bài thuộc chương **Thủ công và tự động** của mô-đun **VALIDATION_TESTING_FUNDAMENTALS**. Mô-đun xây dựng nền tảng kiểm thử phần mềm từ phân biệt *error – defect – failure*, *verification – validation*, cấp độ và loại kiểm thử đến thiết kế test case, chuẩn bị dữ liệu/môi trường, lựa chọn kiểm thử thủ công hoặc tự động, ghi nhận lỗi và đánh giá mức bao phủ theo rủi ro. Bài này tập trung vào quyết định kinh tế và vận hành: **một phép kiểm thử tự động tiêu tốn nguồn lực trong suốt vòng đời, vì vậy cần đánh giá cả chi phí xây dựng, chạy, bảo trì và chất lượng tín hiệu mà nó tạo ra**.

## 1. Tự động hóa không miễn phí

Một test thủ công cần người chuẩn bị dữ liệu, thực hiện thao tác, quan sát kết quả, ghi bằng chứng và báo lỗi. Một test tự động chuyển một phần công việc đó thành mã và pipeline. Việc chuyển đổi làm giảm công thực thi lặp lại, nhưng tạo thêm công việc xây dựng và duy trì hệ thống kiểm thử.

Ví dụ, một test giao diện có thể tự đăng nhập, tạo đơn, áp coupon và xác minh tổng tiền. Để test đó chạy ổn định, nhóm cần:
- hiểu yêu cầu và chọn kịch bản;
- viết script và assertion;
- chuẩn bị tài khoản, dữ liệu và trạng thái ban đầu;
- thiết lập browser, driver, môi trường và secret;
- tích hợp vào CI;
- thu log, screenshot, trace và báo cáo;
- sửa test khi giao diện, API hoặc luồng nghiệp vụ thay đổi;
- điều tra khi test fail để phân biệt lỗi sản phẩm với lỗi test hoặc môi trường.

Vì vậy, câu hỏi đúng không chỉ là “viết script mất bao lâu?” mà là:

**Tổng chi phí để có được một kết quả kiểm thử đáng tin cậy trong suốt thời gian sử dụng là bao nhiêu?**

### 1.1. Tự động hóa tạo ra giá trị khi có công việc lặp lại

Tự động hóa thường có lợi khi:
- test được chạy thường xuyên;
- kịch bản có đầu vào và expected result rõ;
- hành vi tương đối ổn định;
- thao tác lặp lại tốn nhiều thời gian;
- lỗi có thể được phát hiện sớm và có ý nghĩa;
- dữ liệu, môi trường và kết quả có thể kiểm soát;
- test chạy đủ nhanh để cung cấp phản hồi đúng lúc.

Tự động hóa thường kém hấp dẫn khi:
- test chỉ chạy một lần hoặc rất hiếm;
- giao diện thay đổi liên tục;
- kết quả cần đánh giá cảm quan hoặc khám phá;
- dữ liệu khó chuẩn bị và expected mơ hồ;
- chi phí duy trì cao hơn công thực hiện thủ công;
- test dễ flaky và không có cách xác định nguyên nhân.

Đây là các tín hiệu để phân tích, không phải quy tắc cứng. Một kiểm tra bảo mật ít chạy nhưng hậu quả lỗi rất cao vẫn có thể đáng tự động hóa.

### 1.2. Phân biệt “có thể tự động hóa” và “nên tự động hóa”

Một thao tác có thể được script hóa không đồng nghĩa tự động hóa là quyết định tốt. Có thể tự động click qua 20 màn hình, nhưng nếu màn hình thường xuyên thay đổi và test chỉ chạy trước một đợt phát hành, chi phí sửa script có thể lớn hơn lợi ích.

Ngược lại, một API kiểm tra giới hạn số dư có thể không có giao diện hấp dẫn, nhưng chạy hàng trăm lần mỗi ngày, có contract rõ và dễ tạo dữ liệu. Đây thường là ứng viên tốt hơn cho tự động hóa.

## 2. Mô hình tổng chi phí sở hữu (TCO)

**Total Cost of Ownership (TCO)** là tổng chi phí để xây dựng, vận hành và duy trì một tài sản trong khoảng thời gian xác định. Với kiểm thử tự động, TCO cần tính toàn bộ chi phí trực tiếp và gián tiếp liên quan đến việc tạo ra, chạy, đánh giá và bảo trì test.

Một mô hình tổng quát:

\[
TCO_{auto} =
C_{build} + C_{run} + C_{maintenance} +
C_{triage} + C_{platform} + C_{opportunity}
\]

Trong đó:
- \(C_{build}\): phân tích, thiết kế, viết script và tích hợp ban đầu;
- \(C_{run}\): tài nguyên cho mỗi lần chạy;
- \(C_{maintenance}\): sửa test và cập nhật khi sản phẩm thay đổi;
- \(C_{triage}\): phân loại và điều tra test fail;
- \(C_{platform}\): CI, runner, license, browser grid, lưu trữ và công cụ;
- \(C_{opportunity}\): chi phí cơ hội do pipeline chậm, false alarm hoặc nguồn lực bị chiếm dụng.

Không phải tổ chức nào cũng hạch toán từng mục thành tiền. Có thể quy đổi giờ công và chi phí hạ tầng về cùng đơn vị, hoặc báo cáo riêng các khoản không dễ quy đổi. Điều quan trọng là không bỏ sót chúng khi so sánh.

### 2.1. Chi phí xây dựng ban đầu

Chi phí ban đầu thường gồm:

| Hạng mục | Công việc phát sinh | Ví dụ |
|---|---|---|
| Phân tích test basis | Hiểu yêu cầu, chọn ca, xác định oracle | Xác định rule coupon và điểm biên |
| Thiết kế test | Chọn layer, dữ liệu, tiền điều kiện và expected | Thiết kế API test cho hạn mức |
| Framework | Cấu trúc project, helper, fixture, assertion | Thiết lập test runner và report |
| Script | Viết thao tác, kiểm tra và xử lý lỗi | Tạo đơn, áp coupon, xác minh tổng |
| Test data | Tạo dữ liệu, seed, factory, cleanup | Account, order, payment fixture |
| Môi trường | Container, sandbox, credential, network | Database test và payment sandbox |
| CI/CD | Trigger, runner, artifact, parallelism | Chạy suite khi mở pull request |
| Quan sát | Log, trace, screenshot, báo cáo | Lưu request ID và browser trace |
| Tài liệu | Hướng dẫn chạy, debug và sở hữu | README cho test suite |
| Review và đào tạo | Review code, hướng dẫn người dùng | Onboarding cho nhóm phát triển |

Không nên chỉ ước lượng thời gian viết script. Một test có thể viết trong một giờ nhưng mất thêm nhiều giờ để làm dữ liệu, cấu hình CI và xử lý quyền truy cập.

### 2.2. Chi phí vận hành mỗi lần chạy

Mỗi lần chạy có thể phát sinh:
- CPU, memory, disk và network;
- thời gian CI runner;
- license theo phút hoặc số worker;
- khởi tạo container/browser;
- seed và reset dữ liệu;
- lưu log, screenshot, video và trace;
- thời gian con người xem kết quả;
- thời gian rerun và phân loại failure;
- quota hoặc chi phí sandbox provider.

Một test chạy 10 giây không nhất thiết rẻ nếu mỗi lần phải khởi động cả môi trường lớn hoặc chờ dependency ngoài nhiều phút.

### 2.3. Chi phí bảo trì

Bảo trì là chi phí thường bị đánh giá thấp vì phát sinh dần theo thay đổi sản phẩm.

Ví dụ:
- locator giao diện đổi;
- API schema thay đổi;
- contract của provider thay đổi;
- business rule thay đổi;
- test data factory không còn hợp lệ;
- framework hoặc browser version nâng cấp;
- CI image thay đổi;
- credential hết hạn;
- dữ liệu seed quá cũ;
- test không còn phản ánh hành vi thực tế.

Một suite có nhiều test nhưng không được bảo trì có thể trở thành gánh nặng: fail liên tục, bị bỏ qua hoặc không còn bảo vệ hành vi quan trọng.

### 2.4. Chi phí điều tra và xử lý kết quả

Khi test fail, nhóm cần xác định nguyên nhân:
- defect sản phẩm;
- defect trong test;
- dữ liệu sai;
- môi trường không sẵn sàng;
- dependency ngoài lỗi;
- timeout hoặc tài nguyên thiếu;
- test flaky do race hoặc timing.

Nếu báo cáo không đủ thông tin, chi phí điều tra tăng. Một test tự động có thể chạy không cần người nhưng vẫn cần người hiểu và xử lý kết quả.

## 3. Chi phí ẩn thường bị bỏ qua

### 3.1. Dữ liệu và trạng thái

Một test đáng tin cậy cần dữ liệu có thể tái tạo:
- tài khoản và quyền;
- tenant;
- đơn hàng;
- trạng thái thanh toán;
- dữ liệu tham chiếu;
- file và message;
- clock và feature flag.

Chi phí phát sinh khi tạo dữ liệu, reset trạng thái, xóa dữ liệu mồ côi và tránh xung đột giữa worker. Nếu dữ liệu được chuẩn bị thủ công trước mỗi lần chạy, phần việc đó vẫn là chi phí vận hành của automation.

### 3.2. Môi trường và dependency

Test có thể phụ thuộc:
- database;
- cache;
- queue;
- identity provider;
- payment sandbox;
- browser;
- service ngoài;
- mạng;
- secret và certificate.

Mỗi dependency có chi phí cấu hình, theo dõi availability, nâng cấp và điều tra. Một test dùng sandbox miễn phí vẫn có thể tốn công quản lý quota, webhook, account và dữ liệu.

### 3.3. Flaky test và false alarm

**Flaky test** là test cho kết quả không ổn định trong điều kiện tương đương. Nó có thể pass hoặc fail tùy timing, tải, thứ tự hoặc trạng thái môi trường.

Flaky test gây chi phí:
- rerun;
- phân tích log;
- chờ pipeline;
- trì hoãn merge;
- giảm niềm tin vào suite;
- quarantine hoặc bỏ qua test;
- nguy cơ defect thật bị lẫn trong nhiễu.

Nếu một test fail ngẫu nhiên 5% số lần chạy, nhóm có thể phải điều tra nhiều failure không liên quan đến thay đổi code. Khi số test và tần suất chạy tăng, tổng thời gian triage có thể trở nên đáng kể.

Không nên xem retry tự động là cách sửa flaky test. Retry có thể giúp xác nhận tính không ổn định, nhưng failure đầu tiên vẫn là tín hiệu cần được điều tra.

### 3.4. False negative và test không còn phù hợp

Một test có thể luôn pass nhưng không còn kiểm đúng requirement:
- expected được cập nhật cùng implementation mà không review;
- assertion quá yếu;
- mock không phản ánh contract;
- test bị disable;
- dữ liệu không còn đi qua nhánh quan trọng;
- test chạy trên môi trường khác đáng kể so với mục tiêu.

Đây là chi phí chất lượng khó thấy ngay. Nhóm đã trả tiền để xây và chạy test nhưng không nhận được bằng chứng tương ứng.

### 3.5. Thời gian chờ pipeline và chi phí cơ hội

Suite quá dài có thể:
- làm developer chờ phản hồi;
- tăng thời gian vòng lặp sửa lỗi;
- trì hoãn phát hiện defect;
- tiêu thụ runner vào những test ít giá trị;
- buộc nhóm giảm tần suất chạy.

Cần tính cả chi phí chậm phản hồi, không chỉ tiền compute. Một suite chạy 45 phút nhưng chỉ chạy ban đêm có thể tạo feedback muộn hơn một suite chọn lọc chạy 5 phút trên pull request.

### 3.6. Công cụ và năng lực đội ngũ

Chi phí có thể gồm:
- license;
- bảo trì framework;
- cập nhật plugin;
- quản lý browser/device farm;
- đào tạo;
- thời gian của người xây platform;
- hỗ trợ nhóm khác;
- quản trị quyền và secret.

Nếu chỉ một người hiểu framework, rủi ro vận hành tăng khi người đó chuyển nhóm hoặc nghỉ việc.

## 4. So sánh chi phí kiểm thử thủ công và tự động

Để so sánh công bằng, phải dùng cùng:
- phạm vi kịch bản;
- test basis;
- chất lượng dữ liệu;
- yêu cầu bằng chứng;
- số lần chạy;
- thời gian đánh giá kết quả;
- khoảng thời gian tính toán.

### 4.1. Chi phí thủ công

Chi phí thủ công trong một kỳ có thể tính:

\[
C_{manual} =
C_{design,manual} +
N \times (C_{prepare} + C_{execute} + C_{record} + C_{review})
\]

Trong đó \(N\) là số lần thực hiện test trong kỳ.

Các phần thường gồm:
- chuẩn bị môi trường và dữ liệu;
- thao tác;
- quan sát và đối chiếu;
- ghi nhận bằng chứng;
- báo cáo lỗi;
- reset trạng thái.

Một số chi phí như phân tích requirement và thiết kế test case có thể dùng chung cho cả hai phương án. Khi so sánh incremental cost, chỉ tính phần chênh lệch để tránh tính hai lần.

### 4.2. Chi phí tự động

Một mô hình đơn giản:

\[
C_{auto} =
C_{design,auto} + C_{build} + C_{platform} +
C_{maintenance} + C_{triage} +
N \times (C_{machine/run} + C_{human/run})
\]

Trong đó:
- \(C_{design,auto}\): thiết kế phù hợp với automation;
- \(C_{build}\): viết script, framework và tích hợp;
- \(C_{platform}\): phần hạ tầng cố định trong kỳ;
- \(C_{maintenance}\): sửa và cập nhật;
- \(C_{triage}\): điều tra failure;
- \(C_{machine/run}\): tài nguyên cho mỗi lần chạy;
- \(C_{human/run}\): giám sát hoặc review mỗi lần chạy.

Tự động hóa giảm thao tác lặp lại nhưng không loại bỏ review, điều tra và bảo trì.

### 4.3. Đừng so sánh thời gian chạy với thời gian người làm

Một test tự động chạy 2 phút không có nghĩa chi phí chỉ là 2 phút. Cần tính:
- thời gian runner;
- thời gian khởi tạo môi trường;
- số lần chạy lại;
- thời gian đọc báo cáo;
- thời gian sửa test;
- phần công việc con người vẫn phải làm.

Tương tự, một test thủ công có thể chạy 10 phút nhưng chỉ được thực hiện một lần. Tự động hóa nó có thể không hoàn vốn trong thời gian sử dụng.

## 5. Điểm hòa vốn (break-even point)

**Điểm hòa vốn** là số lần chạy mà tổng chi phí tích lũy của phương án tự động bắt đầu thấp hơn hoặc bằng phương án thủ công, với các giả định đã chọn.

Để đơn giản, giả sử:
- \(F\): chi phí cố định tăng thêm của automation trong kỳ, gồm xây dựng, nền tảng cố định và bảo trì;
- \(M\): chi phí thủ công cho mỗi lần chạy;
- \(A\): chi phí tự động cho mỗi lần chạy, gồm máy và phần người cần review/triage trung bình.

Nếu \(M > A\), điểm hòa vốn gần đúng là:

\[
N_{break-even} = \frac{F}{M-A}
\]

Công thức chỉ có ý nghĩa nếu:
- hai phương án có phạm vi và chất lượng bằng chứng tương đương;
- chi phí được quy đổi về cùng đơn vị;
- số lần chạy và mức bảo trì trong kỳ có thể ước lượng;
- \(M-A\) dương.

Nếu \(M \leq A\), tự động hóa không hòa vốn nhờ tiết kiệm chi phí mỗi lần chạy theo mô hình này. Vẫn có thể có lý do khác như tốc độ phản hồi, độ lặp lại hoặc giảm rủi ro, nhưng cần ghi rõ.

### 5.1. Ví dụ định lượng

Giả sử nhóm cân nhắc tự động hóa một test regression cho quy trình áp coupon.

**Phương án thủ công:**
- chuẩn bị dữ liệu và trạng thái: 0,5 giờ;
- thực hiện và kiểm tra: 1,5 giờ;
- ghi bằng chứng và báo cáo: 0,5 giờ;
- tổng: 2,5 giờ mỗi lần.

**Phương án tự động:**
- review kết quả và xử lý thường lệ: trung bình 0,25 giờ mỗi lần;
- compute/runner và môi trường: 20.000 VND mỗi lần;
- thời gian xây automation ban đầu: 40 giờ;
- bảo trì dự kiến: 2 giờ mỗi tháng;
- kỳ đánh giá: 12 tháng.

Giả sử chi phí nhân lực quy đổi là 500.000 VND/giờ.

Tính:
- thủ công mỗi lần: \(2,5 \times 500.000 = 1.250.000\) VND;
- tự động mỗi lần: \(0,25 \times 500.000 + 20.000 = 145.000\) VND;
- xây dựng ban đầu: \(40 \times 500.000 = 20.000.000\) VND;
- bảo trì 12 tháng: \(2 \times 12 \times 500.000 = 12.000.000\) VND;
- chi phí cố định automation trong kỳ: 32.000.000 VND;
- tiết kiệm biến đổi mỗi lần: \(1.250.000 - 145.000 = 1.105.000\) VND.

Điểm hòa vốn:

\[
N_{break-even} =
\frac{32.000.000}{1.105.000}
\approx 28,96
\]

Như vậy, cần khoảng 29 lần chạy trong 12 tháng để tổng chi phí theo giả định bắt đầu có lợi.

Nếu test chạy 30 lần:
- thủ công: \(30 \times 1.250.000 = 37.500.000\) VND;
- tự động: \(32.000.000 + 30 \times 145.000 = 36.350.000\) VND.

Trong ví dụ này, automation tiết kiệm khoảng 1.150.000 VND sau 30 lần chạy. Biên tiết kiệm chưa lớn; nếu bảo trì thực tế tăng hoặc test flaky, lợi ích có thể biến mất.

### 5.2. Phân tích độ nhạy

Điểm hòa vốn thay đổi theo:
- số lần chạy;
- thời gian manual;
- thời gian build;
- tần suất thay đổi sản phẩm;
- chi phí triage;
- số lần rerun;
- chi phí hạ tầng;
- số test có thể tái sử dụng framework.

Nếu test chỉ chạy 24 lần trong năm:
- thủ công: 30.000.000 VND;
- tự động: 32.000.000 + 24 × 145.000 = 35.480.000 VND.

Với các giả định trên, tự động hóa chưa tiết kiệm chi phí trực tiếp trong năm đầu.

Nếu test chạy 52 lần:
- thủ công: 65.000.000 VND;
- tự động: 32.000.000 + 52 × 145.000 = 39.540.000 VND.

Khi tần suất tăng, chi phí ban đầu được phân bổ trên nhiều lần chạy và lợi ích rõ hơn.

### 5.3. Chi phí cố định và chi phí biến đổi

Một số chi phí là cố định theo kỳ:
- thiết lập framework;
- license cơ bản;
- môi trường dùng chung;
- bảo trì nền tảng.

Một số chi phí tăng theo số lần chạy:
- runner minutes;
- lưu artifact;
- review;
- triage;
- quota theo request.

Một số chi phí tăng theo mức thay đổi sản phẩm:
- sửa locator;
- cập nhật expected;
- thay đổi fixture;
- cập nhật contract.

Đừng giả định mọi chi phí tự động đều cố định hoặc mọi chi phí thủ công đều biến đổi. Phân loại đúng giúp mô hình thực tế hơn.

## 6. ROI và lợi ích ngoài tiết kiệm chi phí

**Return on Investment (ROI)** là cách biểu diễn lợi ích ròng so với khoản đầu tư trong một kỳ. Một mô hình tài chính đơn giản:

\[
ROI = \frac{Benefit - Cost}{Cost} \times 100\%
\]

Tuy nhiên, với kiểm thử tự động, không phải lợi ích nào cũng dễ quy đổi thành tiền. Cần tách:
- tiết kiệm giờ công;
- tăng tần suất chạy;
- rút ngắn thời gian phản hồi;
- phát hiện defect sớm hơn;
- giảm thao tác lặp;
- tăng khả năng tái hiện;
- giảm rủi ro release;
- tạo bằng chứng cho audit hoặc compliance.

Không nên gán một khoản tiền giả định cho “chất lượng tốt hơn” nếu không có phương pháp đo và căn cứ. Có thể báo cáo chỉ số chất lượng riêng song song với ROI tài chính.

### 6.1. Lợi ích về phản hồi

Test tự động chạy trong CI có thể phát hiện regression ngay sau thay đổi. Điều này giúp nhóm biết sớm commit hoặc component nào gây lỗi, khi bối cảnh thay đổi còn mới.

Lợi ích không chỉ là số phút test chạy. Phản hồi sớm có thể giảm thời gian tìm nguyên nhân và giảm công việc tích lũy khi nhiều thay đổi đã chồng lên nhau.

### 6.2. Lợi ích về tính lặp lại

Một kịch bản có dữ liệu, setup và assertion ổn định có thể được chạy:
- trên mỗi pull request;
- sau khi deploy môi trường test;
- hàng đêm;
- trước release;
- sau khi nâng cấp dependency;
- sau migration.

Việc lặp lại tạo bằng chứng nhất quán hơn cho các hành vi có thể quan sát và xác định rõ.

### 6.3. Lợi ích về phạm vi

Automation có thể giúp tăng số tổ hợp, dữ liệu hoặc cấu hình được kiểm trong cùng ngân sách thời gian. Tuy nhiên, số lượng test không tự động tương đương chất lượng. Một nghìn test có assertion yếu hoặc cùng kiểm một đường đi không nhất thiết tốt hơn một trăm test có căn cứ.

### 6.4. Giá trị giảm rủi ro

Với hành vi có hậu quả cao như quyền truy cập, thanh toán, tính phí hoặc migration, automation có thể giúp tái kiểm tra thường xuyên. Lợi ích có thể nằm ở giảm khả năng một regression lọt qua, dù không dễ định lượng chính xác.

Nên ghi rõ:
- failure mode được bảo vệ;
- mức tác động;
- tần suất chạy;
- độ tin cậy của test;
- phần rủi ro chưa được bao phủ.

## 7. Chọn test nào để tự động hóa trước?

Ưu tiên không nên dựa vào việc test nào dễ viết nhất hoặc số lượng script cần đạt. Hãy đánh giá từng ứng viên theo giá trị và chi phí vòng đời.

### 7.1. Tiêu chí ưu tiên

| Tiêu chí | Tín hiệu thuận lợi | Tín hiệu bất lợi |
|---|---|---|
| Tần suất chạy | Chạy mỗi PR, hàng ngày hoặc mỗi release | Chạy rất hiếm |
| Độ ổn định | Quy tắc và giao diện ít thay đổi | Luồng thay đổi liên tục |
| Expected result | Rõ, có oracle độc lập | Mơ hồ hoặc cần phán đoán |
| Khả năng lặp | Setup và dữ liệu tái tạo được | Phụ thuộc người hoặc dữ liệu khó kiểm soát |
| Thời gian manual | Thực hiện lâu, nhiều bước lặp | Rất ngắn |
| Rủi ro | Lỗi gây hậu quả lớn | Tác động thấp |
| Khả năng quan sát | Output/state/side effect đo được | Cần đánh giá cảm quan |
| Chi phí bảo trì | Locator/API ổn định, test ở layer phù hợp | Rất dễ vỡ |
| Khả năng phát hiện | Có thể làm lộ defect thực | Chỉ kiểm chi tiết nội bộ ít ý nghĩa |

### 7.2. Ứng viên thường phù hợp

- unit test cho business rules;
- API regression với contract rõ;
- kiểm tra tính toán và validation;
- migration và data integrity;
- kiểm tra quyền và giới hạn;
- regression lặp lại trước release;
- contract test;
- smoke test có side effect kiểm soát;
- test dữ liệu lớn hoặc nhiều cấu hình cần chạy lặp.

### 7.3. Ứng viên cần cân nhắc kỹ

- giao diện thay đổi liên tục;
- test khám phá để tìm hành vi chưa biết;
- đánh giá khả năng sử dụng;
- kiểm tra visual cần phán đoán người;
- luồng chỉ chạy một lần;
- test phụ thuộc sandbox thiếu ổn định;
- kịch bản có expected chưa được xác nhận;
- test có nhiều thao tác setup hơn chính hành vi cần kiểm.

Không có nghĩa các test này không thể tự động hóa. Có thể tự động hóa một phần, ví dụ kiểm accessibility tự động kết hợp review thủ công, hoặc dùng script chuẩn bị dữ liệu cho exploratory testing.

## 8. Chọn đúng tầng để giảm chi phí bảo trì

Cùng một rule có thể được kiểm ở nhiều tầng. Tầng thấp thường nhanh và ổn định hơn, tầng cao cung cấp bằng chứng tích hợp rộng hơn nhưng chi phí cao hơn.

### 8.1. Unit test

Ưu điểm:
- nhanh;
- dễ cô lập;
- ít phụ thuộc môi trường;
- thường ít tốn chi phí chạy.

Chi phí:
- thiết kế test seam;
- fake/stub;
- bảo trì khi logic thay đổi;
- nguy cơ test gắn chặt implementation nếu mock quá mức.

### 8.2. API/component test

Ưu điểm:
- kiểm contract và behavior qua boundary;
- ít phụ thuộc giao diện;
- có thể chạy nhiều dữ liệu;
- phù hợp CI.

Chi phí:
- môi trường service;
- test data và cleanup;
- authentication;
- dependency integration;
- quản lý version API.

### 8.3. UI end-to-end test

Ưu điểm:
- kiểm hành trình người dùng;
- phát hiện lỗi tích hợp frontend/backend;
- cung cấp bằng chứng qua giao diện.

Chi phí:
- browser/driver;
- locator và rendering;
- thời gian chạy;
- screenshot/video;
- flaky do timing và animation;
- bảo trì khi giao diện đổi.

Nên giữ UI end-to-end cho một số hành trình quan trọng. Business rule và nhiều biến thể dữ liệu thường phù hợp hơn ở unit/API layer.

### 8.4. Quy tắc phân bổ

Một chiến lược cân bằng thường:
- kiểm nhiều trường hợp logic ở tầng thấp;
- kiểm ranh giới API và tích hợp ở tầng giữa;
- kiểm một số hành trình quan trọng ở UI/system;
- bổ sung manual exploratory và usability testing.

Đây là nguyên tắc phân bổ, không phải tỷ lệ phần trăm cố định cho mọi dự án.

## 9. Chi phí bảo trì tăng theo độ mong manh của test

Một test có thể chạy nhanh nhưng tốn nhiều công sửa. **Test brittleness** là mức dễ bị hỏng bởi thay đổi không làm thay đổi hành vi cần kiểm.

### 9.1. Nguồn gây brittleness

- locator dựa trên vị trí hoặc cấu trúc DOM dễ đổi;
- assertion kiểm text hoặc CSS không thuộc contract;
- phụ thuộc thứ tự dữ liệu không được bảo đảm;
- sleep cố định;
- shared mutable test data;
- mock quá nhiều chi tiết nội bộ;
- hard-code ID hoặc timestamp;
- setup phụ thuộc môi trường cá nhân;
- test dùng chung state với suite khác.

### 9.2. Giảm chi phí bảo trì

- đặt test ở tầng thấp nhất vẫn kiểm được mục tiêu;
- dùng locator/accessibility role ổn định;
- dùng API hoặc factory tạo dữ liệu;
- có fixture và cleanup theo namespace;
- dùng clock và dependency có thể điều khiển;
- tránh assertion vào chi tiết presentation không thuộc requirement;
- gom helper chung có trách nhiệm rõ;
- giữ test độc lập và có thể chạy riêng;
- ghi owner và cách debug.

Không nên tạo abstraction quá sớm. Framework quá phức tạp cũng có chi phí học, debug và nâng cấp.

### 9.3. Bảo trì không chỉ là sửa test fail

Cần định kỳ:
- loại test trùng lặp;
- xóa test không còn giá trị;
- cập nhật test basis;
- rà soát expected;
- cập nhật contract và fixture;
- xem lại dữ liệu và secret;
- đo thời gian chạy;
- đánh giá flaky rate;
- xem xét test bị quarantine.

Một test cũ nhưng luôn pass có thể nguy hiểm nếu requirement đã đổi.

## 10. Quản lý flaky test và chi phí triage

### 10.1. Đo flakiness

Có thể theo dõi:

\[
Flake\ Rate =
\frac{\text{Số lần chạy không ổn định}}
{\text{Tổng số lần chạy được đánh giá}}
\times 100\%
\]

Cần định nghĩa rõ một lần “không ổn định”: cùng build, cùng input và điều kiện tương đương nhưng kết quả khác nhau. Không trộn lỗi sản phẩm có tính ngẫu nhiên thật với lỗi test.

### 10.2. Chi phí triage

\[
C_{triage} =
N_{failure} \times T_{investigation} \times R_{hour}
\]

Đây là ước lượng đơn giản. Có thể tính thêm chi phí rerun, chờ pipeline và gián đoạn nhóm.

Ví dụ 40 lần failure trong tháng, mỗi lần mất trung bình 15 phút để phân loại, tương đương 10 giờ công triage. Nếu nhiều failure là false alarm, cải thiện độ ổn định có thể có giá trị lớn hơn việc thêm nhiều test mới.

### 10.3. Phân loại failure

Khi test fail, phân loại:
- product defect;
- test defect;
- environment/dependency issue;
- data/setup issue;
- flaky/timing issue;
- requirement/expected result chưa rõ.

Không tự động retry mọi failure rồi chỉ giữ kết quả cuối. Cần lưu kết quả đầu tiên và lịch sử retry để giữ bằng chứng.

### 10.4. Quarantine có thời hạn

Nếu phải tạm ngừng một test gây nhiễu:
- ghi lý do;
- chỉ định owner;
- mở việc sửa;
- đặt thời hạn xem lại;
- giữ khả năng chạy thủ công hoặc theo trigger nếu phù hợp;
- theo dõi rủi ro bị bỏ trống.

Quarantine vô thời hạn biến test thành tài sản không còn bảo vệ sản phẩm nhưng vẫn tồn tại trong repository.

## 11. Lập kế hoạch đầu tư automation theo từng giai đoạn

Không nên tự động hóa cả bộ test trong một lần nếu chưa có số liệu về chi phí và độ ổn định.

### 11.1. Giai đoạn 1: đo baseline

Trước khi đầu tư, đo:
- thời gian thực hiện thủ công;
- số lần chạy trong kỳ;
- thời gian chuẩn bị dữ liệu;
- thời gian ghi nhận;
- tần suất thay đổi chức năng;
- defect history;
- chi phí chờ và lặp;
- mức độ quan trọng của test.

Baseline giúp so sánh sau này. Nếu không có baseline, khó biết automation thực sự tạo giá trị hay chỉ chuyển chi phí sang nơi khác.

### 11.2. Giai đoạn 2: pilot nhỏ

Chọn một nhóm test:
- thường xuyên chạy;
- có expected rõ;
- có dữ liệu kiểm soát;
- ít phụ thuộc ngoài;
- rủi ro hoặc thời gian manual đáng kể.

Đo:
- thời gian build;
- chi phí runner;
- maintenance hours;
- flaky rate;
- triage time;
- số lần chạy;
- defect được phát hiện;
- thời gian feedback.

Không nên chỉ báo số test đã chuyển thành script.

### 11.3. Giai đoạn 3: mở rộng có điều kiện

Chỉ mở rộng khi:
- test ổn định;
- kết quả đáng tin;
- chi phí bảo trì trong dự kiến;
- runner và môi trường đáp ứng;
- có owner;
- test được chạy ở đúng thời điểm;
- lợi ích được xác nhận.

Nếu pilot cho thấy UI suite quá flaky, có thể chuyển nhiều kiểm tra xuống API hoặc component layer thay vì đầu tư thêm locator và retry.

### 11.4. Giai đoạn 4: rà soát vòng đời

Theo chu kỳ:
- xem test nào ít chạy;
- xem test nào fail do môi trường;
- xem chi phí triage;
- cập nhật TCO;
- bỏ test không còn hữu ích;
- bổ sung test cho rủi ro mới;
- điều chỉnh lịch chạy và mức parallelism.

## 12. Chỉ số đánh giá hiệu quả

Không nên chỉ dùng số lượng test tự động hoặc tỷ lệ automation làm thước đo thành công.

| Chỉ số | Ý nghĩa | Cách sử dụng |
|---|---|---|
| Cost per reliable run | Chi phí cho một lần chạy tạo kết quả đáng tin | So sánh suite/layer |
| Automation build effort | Giờ công xây ban đầu | Đối chiếu ước lượng |
| Maintenance hours | Công sửa và cập nhật theo kỳ | Phát hiện test quá mong manh |
| Flake rate | Tỷ lệ kết quả không ổn định | Theo dõi độ tin cậy |
| Triage time | Thời gian phân loại failure | Đo chất lượng báo cáo |
| Feedback latency | Thời gian từ commit đến kết quả | Đánh giá tốc độ vòng lặp |
| Eligible test coverage | Phần test phù hợp đã tự động hóa | Không tính mọi test đều phải tự động |
| Defect detection | Defect được test phát hiện trước release | Đánh giá giá trị phát hiện |
| Escaped defect trend | Defect lọt qua test trong các kỳ | Xem cùng rủi ro và thay đổi |
| Suite duration | Thời gian hoàn tất suite | Điều chỉnh layer và parallelism |

### 12.1. Cost per reliable run

Một cách nhìn hữu ích là chia tổng chi phí cho số lần chạy có kết quả đáng tin:

\[
CostPerReliableRun =
\frac{TCO}{N_{reliable\ runs}}
\]

Nếu suite chạy 1.000 lần nhưng 150 lần phải retry hoặc bị quarantine do nhiễu, không nên coi cả 1.000 là kết quả đáng tin mà không phân tích.

### 12.2. Tỷ lệ automation cần có mẫu số hợp lý

Nếu báo cáo “80% test đã tự động hóa”, cần giải thích 80% của tập nào:
- tất cả test case;
- test regression đủ điều kiện;
- test có expected xác định;
- test chạy thường xuyên;
- test có thể thực thi bằng máy.

Một số hoạt động như exploratory testing, usability review hoặc đánh giá nội dung vẫn cần con người. Không đưa chúng vào mẫu số rồi coi tỷ lệ thấp là thất bại.

## 13. Phân tích danh mục test: tự động, thủ công hay kết hợp?

| Loại hoạt động | Cách tiếp cận thường phù hợp | Lý do |
|---|---|---|
| Kiểm tra rule tính tiền | Tự động ở unit/API | Nhiều trường hợp, expected rõ |
| Kiểm tra quyền truy cập | Tự động ở API/security layer, bổ sung review | Lặp lại và rủi ro cao |
| Regression API | Tự động | Contract và dữ liệu kiểm soát |
| Kiểm tra migration | Tự động với database thật | Có thể lặp và cần kiểm tính toàn vẹn |
| Exploratory testing | Thủ công có ghi chép | Cần khám phá và đặt câu hỏi |
| Usability test | Con người đánh giá, có thể dùng công cụ hỗ trợ | Trải nghiệm và ngữ cảnh |
| Visual regression | Tự động hỗ trợ, review thủ công | Snapshot có thể có khác biệt hợp lệ |
| Kiểm tra nội dung/giọng điệu | Kết hợp công cụ và người review | Ý nghĩa không chỉ là khớp chuỗi |
| Smoke test sau deploy | Tự động có kiểm soát | Phản hồi nhanh |
| Kiểm tra tích hợp sandbox | Tự động một phần, giám sát | Provider có quota và state |
| Đánh giá release risk | Kết hợp dữ liệu tự động và quyết định con người | Cần cân nhắc rủi ro tổng thể |

Không phải lựa chọn nhị phân. Có thể dùng automation để chuẩn bị dữ liệu và thực hiện thao tác lặp, sau đó người kiểm thử khám phá hoặc đánh giá phần cần phán đoán.

## 14. Ví dụ xuyên suốt: quyết định tự động hóa bộ regression đặt lịch

### 14.1. Bối cảnh

Một sản phẩm đặt lịch có 120 test case:
- 50 test API kiểm tra rule, validation và quyền;
- 30 test UI end-to-end;
- 20 test tích hợp queue/email;
- 20 test exploratory và usability.

Nhóm phát hành hai lần mỗi tuần. Hiện tại một tester mất khoảng 8 giờ để chạy và ghi nhận bộ regression chính, chưa tính exploratory.

### 14.2. Phân tích ứng viên

**50 API tests**
- expected rõ;
- chạy thường xuyên;
- dễ tạo dữ liệu;
- thời gian chạy thấp;
- phù hợp tự động hóa ưu tiên.

**30 UI end-to-end tests**
- có giá trị cho hành trình quan trọng;
- locator và timing có thể thay đổi;
- cần giữ một tập nhỏ cho luồng đăng nhập, đặt lịch và hủy;
- các rule chi tiết nên kiểm ở API/unit.

**20 integration tests**
- một phần cần broker và email thật trong môi trường test;
- một phần có thể dùng stub;
- cần kiểm contract và cleanup;
- chọn theo rủi ro và tần suất.

**20 exploratory/usability**
- tiếp tục do con người thực hiện;
- có thể dùng script hỗ trợ reset dữ liệu, tạo account và ghi evidence;
- không cố chuyển toàn bộ thành assertion tự động.

### 14.3. Quyết định theo giai đoạn

1. Tự động hóa API rule và validation trước.
2. Thiết lập database/container và test data factory.
3. Tự động hóa các hành trình UI có giá trị cao, giữ số lượng vừa phải.
4. Thêm integration test cho queue và email theo contract.
5. Duy trì exploratory và usability như hoạt động riêng.
6. Đo thời gian manual tiết kiệm, flaky rate, maintenance và triage trong vài chu kỳ release.
7. Điều chỉnh danh mục theo kết quả.

### 14.4. Báo cáo hiệu quả phải nêu giới hạn

Không thể kết luận toàn bộ regression đã được tự động hóa chỉ vì 100 test trong số 120 có script. Cần nêu:
- test nào được tự động hóa;
- test nào vẫn thủ công;
- tầng và dependency đã dùng;
- số lần chạy;
- độ tin cậy;
- chi phí xây dựng và bảo trì;
- rủi ro chưa được kiểm;
- quyết định tiếp theo.

## 15. Những sai lầm thường gặp khi tính chi phí

| Sai lầm | Hệ quả | Cách cải thiện |
|---|---|---|
| Chỉ tính thời gian viết script | Đánh giá thấp TCO | Tính data, môi trường, CI, triage và bảo trì |
| Giả định test chạy một lần là đủ | Không tính rerun và flaky | Dùng số lần chạy và tỷ lệ failure thực |
| Không tính công người xem kết quả | Phóng đại mức tự động | Ghi review/triage time |
| Dùng số lượng script làm ROI | Khuyến khích test trùng hoặc yếu | Đo reliable runs và defect detection |
| Tính mọi test đều phù hợp automation | Đầu tư vào test ít giá trị | Phân loại theo objective và rủi ro |
| Không tính chi phí cơ hội của pipeline | Feedback chậm | Đo feedback latency và suite duration |
| Bỏ qua bảo trì khi UI/API đổi | Suite xuống cấp | Dự báo change rate và owner |
| Dùng retry để che flaky test | Tăng chi phí và false confidence | Điều tra nguyên nhân, theo dõi retry |
| So sánh phạm vi manual/auto khác nhau | Kết luận sai | Dùng cùng test basis và evidence |
| Không ghi giả định break-even | Mô hình không thể kiểm chứng | Nêu kỳ, rate, frequency và assumptions |
| Chỉ tính tiết kiệm tiền | Bỏ qua lợi ích rủi ro và phản hồi | Báo cáo cả chỉ số tài chính và chất lượng |
| Giữ test không còn dùng | Tăng thời gian chạy và bảo trì | Review và loại bỏ có kiểm soát |

## 16. Bài thực hành: lập TCO cho một test thanh toán

### Bối cảnh

Một test kiểm tra thanh toán bằng thẻ có thể thực hiện thủ công hoặc tự động.

**Thủ công:**
- chuẩn bị order và account: 20 phút;
- thực hiện và xác minh: 25 phút;
- ghi evidence và cleanup: 15 phút;
- tổng 60 phút mỗi lần.

**Tự động:**
- xây dựng ban đầu: 24 giờ;
- review kết quả mỗi lần: 5 phút;
- runner và sandbox: 12.000 VND mỗi lần;
- bảo trì dự kiến: 3 giờ mỗi quý;
- chi phí nhân lực quy đổi: 400.000 VND/giờ;
- kỳ đánh giá: 1 năm.

### 16.1. Nhiệm vụ

1. Tính chi phí manual cho mỗi lần chạy.
2. Tính chi phí auto cho mỗi lần chạy.
3. Tính chi phí cố định automation trong một năm.
4. Tính điểm hòa vốn.
5. So sánh nếu test chạy 12, 30 hoặc 60 lần trong năm.
6. Nêu chi phí nào chưa được tính trong giả định.
7. Đề xuất có nên tự động hóa hay không, kèm điều kiện và giới hạn.

### 16.2. Gợi ý đáp án

Manual:
- 60 phút = 1 giờ;
- chi phí mỗi lần = 400.000 VND.

Auto:
- review: 5 phút = 1/12 giờ;
- chi phí nhân lực mỗi lần = khoảng 33.333 VND;
- cộng runner/sandbox 12.000 VND;
- tổng khoảng 45.333 VND mỗi lần.

Chi phí cố định một năm:
- xây dựng: 24 × 400.000 = 9.600.000 VND;
- bảo trì: 3 giờ/quý × 4 quý × 400.000 = 4.800.000 VND;
- tổng: 14.400.000 VND.

Tiết kiệm biến đổi mỗi lần:
- 400.000 − 45.333 = khoảng 354.667 VND.

Điểm hòa vốn:

\[
N \approx \frac{14.400.000}{354.667} \approx 40,6
\]

Cần khoảng 41 lần chạy trong năm theo các giả định.

So sánh:
- 12 lần: manual 4.800.000 VND; auto khoảng 14.944.000 VND, chưa hòa vốn.
- 30 lần: manual 12.000.000 VND; auto khoảng 15.760.000 VND, chưa hòa vốn.
- 60 lần: manual 24.000.000 VND; auto khoảng 17.120.000 VND, tiết kiệm khoảng 6.880.000 VND.

Kết quả chưa tính chi phí thiết lập sandbox, license, CI, false alarm, triage ngoài review thường lệ, thay đổi provider contract và lợi ích giảm rủi ro. Nếu test có hậu quả lỗi thanh toán cao, tần suất thấp vẫn có thể đáng tự động hóa vì giá trị bảo vệ, nhưng cần ghi rõ đây là quyết định theo rủi ro thay vì tiết kiệm giờ công.

### Câu hỏi tự kiểm tra

1. Vì sao tự động hóa vẫn có chi phí sau khi script đã viết xong?
2. TCO gồm những nhóm chi phí nào?
3. Chi phí ẩn của test data và môi trường là gì?
4. Flaky test làm tăng chi phí theo những cách nào?
5. Break-even point có ý nghĩa gì?
6. Vì sao cần so sánh cùng phạm vi test?
7. Khi nào automation có thể không hòa vốn về tài chính?
8. Lợi ích ngoài tiết kiệm giờ công gồm những gì?
9. Vì sao số lượng test tự động không phải chỉ số thành công đủ tốt?
10. Test nào thường phù hợp để tự động hóa trước?
11. Vì sao UI end-to-end thường cần chọn lọc?
12. Khi nào nên giữ hoạt động kiểm thử thủ công?
13. Quarantine test cần có điều kiện gì?
14. Cost per reliable run khác cost per execution như thế nào?
15. Khi nào cần tính lại TCO và break-even?

**Định hướng trả lời:** (1) Vì cần runner, dữ liệu, môi trường, review, triage và cập nhật. (2) Build, run, maintenance, triage, platform và opportunity cost. (3) Tạo/reset dữ liệu, account, quota, cleanup và trạng thái dùng chung. (4) Rerun, điều tra, chờ pipeline, giảm niềm tin và che failure thật. (5) Số lần chạy cần có để tổng chi phí auto không vượt manual theo giả định. (6) Nếu phạm vi hoặc evidence khác nhau, so sánh không công bằng. (7) Khi test hiếm chạy, build/maintenance cao hoặc chi phí auto mỗi lần không thấp hơn manual. (8) Feedback sớm, lặp lại, phạm vi và giảm rủi ro. (9) Có thể có nhiều test yếu, trùng hoặc không đáng tin. (10) Test lặp thường xuyên, expected rõ, ổn định và có dữ liệu kiểm soát. (11) Vì timing, locator, browser và thay đổi giao diện làm chi phí bảo trì cao. (12) Exploratory, usability và đánh giá cần phán đoán. (13) Owner, lý do, thời hạn và kế hoạch khôi phục. (14) Reliable run loại trừ kết quả không đáng tin hoặc phải xử lý nhiễu theo định nghĩa. (15) Khi tần suất, kiến trúc, requirement, maintenance hoặc chi phí hạ tầng đổi.

## 17. Checklist đánh giá đầu tư tự động hóa

**Trước khi xây**
- [ ] Test objective và test basis đã rõ?
- [ ] Test có expected result xác định và dữ liệu tái tạo?
- [ ] Tần suất chạy và thời gian manual đã được đo?
- [ ] Độ ổn định và mức thay đổi của chức năng đã được đánh giá?
- [ ] Rủi ro nếu không tự động hóa đã được ghi?
- [ ] Tầng test phù hợp đã được chọn?
- [ ] Chi phí build, data, environment, CI và training đã được ước lượng?

**Khi vận hành**
- [ ] Runner, license, sandbox và quota được tính?
- [ ] Test có owner và hướng dẫn debug?
- [ ] Flaky rate, retry và triage time được theo dõi?
- [ ] Log, trace, screenshot và evidence được lưu có kiểm soát?
- [ ] Cleanup và isolation đáng tin?
- [ ] Thời gian phản hồi và suite duration được đo?

**Khi bảo trì và đánh giá**
- [ ] Maintenance hours được ghi?
- [ ] Contract, test data và expected được cập nhật có review?
- [ ] Test trùng, yếu hoặc lỗi thời được loại bỏ?
- [ ] Quarantine có owner và thời hạn?
- [ ] TCO và break-even dùng cùng phạm vi và kỳ đánh giá?
- [ ] Giả định, đơn vị và chi phí bị bỏ qua được nêu?
- [ ] Lợi ích chất lượng được báo riêng với ROI tiền tệ?
- [ ] Quyết định mở rộng hoặc dừng automation dựa trên số liệu và rủi ro?

---

**Ghi nhớ:** Tự động hóa chuyển chi phí thực thi lặp lại thành chi phí xây dựng, nền tảng, vận hành, triage và bảo trì. Hãy tính TCO trong một kỳ cụ thể, so sánh cùng phạm vi và dùng điểm hòa vốn như một mô hình có giả định, không phải lời hứa chắc chắn. Ưu tiên test lặp thường xuyên, ổn định, có expected rõ và rủi ro đáng kể; chọn tầng test để giảm độ mong manh. Đo reliable runs, flaky rate, maintenance hours, triage time và feedback latency bên cạnh ROI. Giữ kiểm thử thủ công cho khám phá và đánh giá cần con người, đồng thời dùng automation để hỗ trợ thao tác lặp. **Tự động hóa có giá trị khi tổng bằng chứng đáng tin mà nó tạo ra lớn hơn chi phí vòng đời và phù hợp với rủi ro sản phẩm.**
