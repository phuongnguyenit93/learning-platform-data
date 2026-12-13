# Vì sao không có một ngưỡng độ bao phủ phù hợp cho mọi dự án

Trong module **CODE_QUALITY_CONTINUOUS_INSPECTION_FUNDAMENTALS**, nhóm tích hợp đánh giá chất lượng mã liên tục vào commit, pull request (PR) và CI bằng rule, quality profile, quality gate cùng các chỉ số coverage, duplication và complexity. Coverage thường được dùng làm một điều kiện của quality gate, nhưng việc đặt một ngưỡng giống nhau cho mọi dự án dễ dẫn đến quyết định thiếu chính xác.

Không có một tỷ lệ coverage duy nhất phù hợp với mọi codebase vì các dự án khác nhau về rủi ro nghiệp vụ, kiến trúc, ngôn ngữ, khả năng kiểm thử, loại mã và chi phí thay đổi. Một dịch vụ xử lý thanh toán, một thư viện dùng chung, một ứng dụng giao diện và một công cụ chuyển đổi dữ liệu có thể cần cách kiểm soát khác nhau. Ngay trong cùng một dự án, phần mã mới trên luồng xác thực cũng có thể cần mức kiểm thử nghiêm ngặt hơn phần giao diện ít rủi ro.

Coverage là tín hiệu cho biết mã nào đã được thực thi trong bộ kiểm thử. Nó không trực tiếp đo mức độ đúng của assertion, chất lượng dữ liệu kiểm thử hay khả năng phát hiện lỗi. Vì vậy, nhóm cần chọn ngưỡng dựa trên rủi ro và bằng chứng, xác định rõ phạm vi đo, kết hợp với các loại kiểm thử khác và điều chỉnh qua dữ liệu vận hành.

## 1. Coverage đo phạm vi thực thi, không đo toàn bộ chất lượng kiểm thử

Coverage cho biết phần mã đủ điều kiện đã được thực thi trong quá trình chạy test. Tùy công cụ, metric có thể được đo theo dòng lệnh, câu lệnh, nhánh hoặc điều kiện.

Một số dạng thường gặp:

- **Line coverage:** tỷ lệ dòng có thể thực thi đã được chạy ít nhất một lần.
- **Statement coverage:** tỷ lệ câu lệnh có thể thực thi đã được chạy.
- **Branch coverage:** tỷ lệ nhánh điều khiển đã được thực thi, chẳng hạn cả nhánh đúng và nhánh sai của một điều kiện.
- **Condition coverage:** mức độ các điều kiện logic nhận những kết quả được đo theo phương pháp của công cụ.

Công thức minh họa cho line coverage:

\[
\text{Line Coverage} =
\frac{\text{Số dòng có thể thực thi đã chạy}}
{\text{Tổng số dòng có thể thực thi}}
\times 100\%
\]

Nếu một module có 200 dòng có thể thực thi và test đã chạy qua 160 dòng, line coverage là 80%.

Con số 80% chỉ mô tả phạm vi dòng mã đã được chạy theo cách đo đó. Nó không cho biết các test có kiểm tra kết quả mong đợi hay không. Một test có thể gọi hàm và chạy qua nhiều dòng nhưng không có assertion có ý nghĩa. Coverage vẫn tăng dù test chưa bảo vệ hành vi.

Ví dụ, test sau có thể thực thi hàm nhưng không xác minh kết quả:

~~~javascript
test("calculates refund", () => {
  calculateRefund(100, 20);
});
~~~

Test có assertion rõ ràng cung cấp bằng chứng tốt hơn:

~~~javascript
test("calculates refund after previous refunds", () => {
  expect(calculateRefund(100, 20)).toBe(80);
});
~~~

Đây vẫn chỉ là ví dụ đơn giản. Với logic nghiệp vụ, cần kiểm tra thêm dữ liệu không hợp lệ, giá trị biên, lỗi phụ thuộc và các trạng thái khác nhau.

Vì vậy, coverage nên được xem là một chỉ số trong hệ thống bằng chứng chất lượng, không phải điểm số tổng hợp cho chất lượng sản phẩm.

## 2. Rủi ro của dự án quyết định mức độ kiểm soát cần thiết

Một ngưỡng phù hợp phải phản ánh hậu quả nếu mã có lỗi và khả năng lỗi đó xuất hiện trong môi trường thực tế.

Hãy xem xét các yếu tố:

- **Tác động nghiệp vụ:** lỗi có thể làm mất tiền, sai dữ liệu, lộ thông tin, gián đoạn dịch vụ hoặc chỉ gây bất tiện nhỏ?
- **Mức độ phơi lộ:** thành phần có nhận dữ liệu từ người dùng, API công khai hoặc hệ thống bên ngoài không?
- **Tầm quan trọng của luồng:** mã có xử lý xác thực, phân quyền, thanh toán, dữ liệu cá nhân hoặc quyết định nghiệp vụ trọng yếu không?
- **Khả năng phục hồi:** nếu xảy ra lỗi, hệ thống có thể phát hiện, rollback hoặc khôi phục dễ dàng không?
- **Mức độ phụ thuộc:** nhiều dịch vụ hoặc ứng dụng có dùng chung thành phần này không?
- **Tần suất thay đổi:** mã có thường xuyên được chỉnh sửa, mở rộng hoặc tích hợp với thành phần khác không?

Một lỗi trong hàm tính số tiền hoàn có thể ảnh hưởng trực tiếp đến dữ liệu tài chính. Một lỗi trong tiện ích định dạng nội dung nội bộ có thể có phạm vi nhỏ hơn. Do đó, nhóm có lý do để yêu cầu bằng chứng kiểm thử khác nhau cho hai khu vực.

### 2.1. Ví dụ về mức rủi ro khác nhau

| Loại thành phần | Rủi ro thường gặp | Trọng tâm kiểm thử |
|---|---|---|
| Xác thực và phân quyền | Truy cập trái phép, lộ dữ liệu | Quyền hợp lệ/không hợp lệ, vai trò, trạng thái phiên và trường hợp bị từ chối |
| Thanh toán và hoàn tiền | Sai số tiền, xử lý giao dịch lặp, mất nhất quán | Giá trị biên, làm tròn, retry, timeout, tính idempotent và đối soát |
| Thư viện dùng chung | Lỗi lan sang nhiều dịch vụ | Hợp đồng API, tương thích ngược, đầu vào đa dạng và regression |
| API nghiệp vụ thông thường | Sai trạng thái hoặc dữ liệu trả về | Luồng thành công, lỗi xác thực, dữ liệu thiếu và lỗi phụ thuộc |
| Giao diện người dùng | Hiển thị sai, tương tác không đúng | Trạng thái giao diện, điều hướng, accessibility và luồng người dùng |
| Công cụ nội bộ ít rủi ro | Kết quả xử lý sai trong phạm vi hạn chế | Luồng chính, dữ liệu biên và xử lý lỗi thiết yếu |

Bảng chỉ gợi ý trọng tâm. Không thể kết luận một loại thành phần luôn có rủi ro thấp hoặc cao nếu chưa biết cách triển khai và cách sử dụng thực tế.

### 2.2. Rủi ro cần được đánh giá theo luồng, không chỉ theo repository

Một repository có thể chứa nhiều thành phần với mức độ quan trọng khác nhau. Nếu chỉ đặt một ngưỡng chung cho toàn bộ repository, một thư mục rủi ro cao có thể bị che khuất bởi nhiều dòng mã ít rủi ro có coverage tốt.

Ví dụ, phần giao diện chiếm phần lớn số dòng và có coverage cao, trong khi module kiểm tra quyền có coverage thấp. Tỷ lệ toàn dự án vẫn có thể đạt mục tiêu nhưng khu vực quan trọng nhất chưa được kiểm thử đủ.

Khi cần, hãy chia phạm vi đo theo module, package, service hoặc vùng sở hữu. Mỗi phạm vi nên có người chịu trách nhiệm, cách tính và tiêu chí phù hợp. Việc chia nhỏ cần có lý do rõ ràng để tránh tạo quá nhiều gate khó quản lý.

## 3. Kiến trúc và ngôn ngữ làm thay đổi khả năng đo coverage

Không phải mọi phần mã đều có thể được đo hoặc kiểm thử theo cùng một cách.

Một dự án có thể bao gồm:

- Backend service với logic nghiệp vụ và truy cập dữ liệu.
- Frontend với component, state và tương tác trình duyệt.
- Mobile app với vòng đời ứng dụng và phụ thuộc thiết bị.
- Data pipeline với xử lý batch, stream và dữ liệu lớn.
- Infrastructure as Code hoặc cấu hình triển khai.
- Mã sinh tự động từ schema, compiler hoặc công cụ build.
- Thư viện native, mã tích hợp phần cứng hoặc thành phần phụ thuộc môi trường.

Các ngôn ngữ và công cụ coverage có thể hỗ trợ các dạng metric khác nhau. Có dự án đo line và branch coverage tốt; dự án khác chỉ có thể đo một phần mã hoặc phải dùng công cụ riêng. Một số tệp cấu hình không có khái niệm dòng thực thi như mã ứng dụng.

Vì vậy, trước khi đặt ngưỡng, cần xác định metric nào thực sự được hỗ trợ và có ý nghĩa cho từng phần của hệ thống.

### 3.1. Mã sinh tự động và mã ngoài phạm vi

Mã sinh tự động có thể chiếm nhiều dòng nhưng ít khi được developer sửa trực tiếp. Thư viện bên thứ ba cũng không thuộc quyền kiểm soát kiểm thử của dự án. Nhóm có thể loại các phần này khỏi phạm vi coverage nếu có lý do và cấu hình nhất quán.

Tuy nhiên, loại trừ quá rộng có thể làm tỷ lệ coverage trông cao hơn mà bỏ qua mã quan trọng. Ví dụ, loại cả thư mục service chỉ vì trong đó có một phần mã sinh tự động sẽ làm metric mất ý nghĩa.

Mỗi exclusion nên có:

- Đường dẫn hoặc mẫu tệp cụ thể.
- Lý do loại trừ.
- Người sở hữu cấu hình.
- Phạm vi ảnh hưởng.
- Ngày hoặc điều kiện xem xét lại nếu cần.

Không nên dùng exclusions như cách đạt ngưỡng khi test chưa đủ.

### 3.2. Mã khó kiểm thử

Một số mã phụ thuộc thời gian, mạng, filesystem, thiết bị, hệ thống bên ngoài hoặc trạng thái toàn cục. Việc kiểm thử có thể cần test double, fake, mock, môi trường tích hợp hoặc thiết bị chuyên dụng.

Nếu coverage thấp vì thiết kế khó kiểm thử, đây có thể là tín hiệu về coupling hoặc ranh giới thành phần chưa rõ. Thay vì chỉ hạ ngưỡng, nhóm nên xem xét:

- Có thể tách logic nghiệp vụ khỏi I/O không?
- Có thể đưa dependency qua interface hoặc tham số không?
- Có thể dùng fake hoặc test container để kiểm thử ổn định không?
- Có thể kiểm tra hợp đồng ở ranh giới dịch vụ không?
- Có thể mô phỏng lỗi và timeout một cách lặp lại không?

Không phải mọi đoạn mã đều cần unit test riêng. Có phần phù hợp hơn với integration test, contract test hoặc kiểm thử trên môi trường gần thực tế.

## 4. Loại coverage và loại test cần phù hợp với rủi ro

Line coverage cao không đảm bảo mọi nhánh quan trọng đã được kiểm tra. Một hàm có thể chạy qua tất cả dòng nhưng chỉ đi theo nhánh thành công.

Ví dụ:

~~~typescript
function authorize(user: User, resource: Resource): boolean {
  if (!user.active) return false;
  if (!user.roles.includes("admin") && resource.ownerId !== user.id) {
    return false;
  }
  return true;
}
~~~

Một test chỉ kiểm tra user hợp lệ có thể chạy qua nhánh trả về true. Những trường hợp user bị vô hiệu hóa, thiếu quyền hoặc không phải chủ sở hữu vẫn cần được kiểm tra.

Với logic nhiều điều kiện, branch coverage hoặc condition coverage có thể bổ sung góc nhìn. Tuy nhiên, ngay cả khi mọi nhánh đã chạy, test vẫn cần assertion để xác minh hành vi.

### 4.1. Kết hợp các cấp độ kiểm thử

| Loại test | Mục tiêu | Phù hợp với |
|---|---|---|
| Unit test | Kiểm tra logic nhỏ và các trường hợp đầu vào | Hàm tính toán, quy tắc nghiệp vụ, điều kiện |
| Integration test | Kiểm tra tương tác giữa thành phần | Database, queue, cache, service adapter |
| Contract test | Kiểm tra hợp đồng giữa các hệ thống | API, event schema, service consumer/provider |
| End-to-end test | Kiểm tra luồng người dùng hoặc nghiệp vụ xuyên hệ thống | Luồng đăng nhập, đặt hàng, thanh toán |
| Property-based test | Kiểm tra nhiều đầu vào theo thuộc tính bất biến | Parser, phép tính, xử lý cấu trúc dữ liệu |
| Mutation testing | Đánh giá test có phát hiện thay đổi sai trong mã hay không | Logic quan trọng cần đánh giá sức mạnh assertion |

Không phải loại test nào cũng đóng góp trực tiếp vào cùng một coverage report. Cần hiểu công cụ ghi nhận coverage từ test nào và có gộp dữ liệu đúng cách không.

### 4.2. Coverage không thay thế chất lượng assertion

Hai bộ test có thể có cùng coverage nhưng sức mạnh rất khác nhau. Một bộ chỉ kiểm tra rằng hàm không ném exception; bộ khác xác minh giá trị trả về, dữ liệu được lưu và side effect đúng. Tỷ lệ coverage không thể hiện đầy đủ khác biệt đó.

Có thể đánh giá thêm:

- Test có assertion xác minh kết quả nghiệp vụ không?
- Có kiểm tra trường hợp biên và dữ liệu không hợp lệ không?
- Có kiểm tra lỗi từ dependency không?
- Test có thực sự thất bại khi hành vi bị thay đổi sai không?
- Có test bị flaky hoặc phụ thuộc thứ tự chạy không?
- Có test trùng lặp nhiều nhưng ít bổ sung bằng chứng không?

Mutation testing có thể giúp đánh giá xem test có phát hiện một số thay đổi sai có chủ đích hay không. Nó bổ sung bằng chứng về chất lượng test nhưng cũng có chi phí chạy và không phải tiêu chí bắt buộc cho mọi dự án.

## 5. Quy mô codebase và lịch sử chất lượng ảnh hưởng đến ngưỡng

Một dự án mới có thể chưa có nhiều mã và dễ xây dựng coverage tốt ngay từ đầu. Một hệ thống lâu năm có thể chứa nhiều thành phần cũ, phụ thuộc chặt chẽ và thiếu test. Ép toàn bộ codebase đạt ngay một ngưỡng cao có thể tạo ra lượng công việc lớn, làm chậm thay đổi mà không tập trung đúng rủi ro.

Nhóm nên phân biệt:

- **Overall coverage:** độ bao phủ của toàn bộ mã thuộc phạm vi đo.
- **New Code coverage:** độ bao phủ của phần mã được xác định là mới theo baseline.
- **Coverage theo module:** độ bao phủ của một thành phần hoặc khu vực cụ thể.
- **Coverage của luồng quan trọng:** bằng chứng kiểm thử cho một số hành vi nghiệp vụ cần bảo vệ.

Một cách triển khai thường hữu ích là giữ baseline hiện tại và nâng dần chất lượng, đồng thời yêu cầu thay đổi mới đáp ứng tiêu chí rõ ràng. Cách này tránh tạo thêm nợ kỹ thuật và giúp nhóm cải thiện có thể đo được.

### 5.1. Dùng New Code để kiểm soát thay đổi mới

New Code là phạm vi mã được xem là mới theo mốc tham chiếu do nền tảng hoặc nhóm cấu hình. Mốc có thể là nhánh đích, phiên bản phát hành, commit hoặc khoảng thời gian, tùy công cụ.

Quality gate có thể đặt điều kiện coverage cho New Code. Khi đó:

- PR chịu trách nhiệm về test cho logic mới hoặc logic bị thay đổi.
- Chất lượng toàn bộ codebase vẫn được theo dõi như baseline.
- Nợ kỹ thuật cũ được xử lý qua kế hoạch riêng.
- Nhóm cần giữ định nghĩa New Code nhất quán để so sánh.

Nếu thay đổi baseline tùy tiện, coverage New Code có thể biến động dù test không thay đổi. Khi so sánh qua nhiều PR, hãy xác nhận phạm vi đo và mốc tham chiếu.

### 5.2. Cải thiện baseline theo từng giai đoạn

Với codebase cũ, có thể đặt lộ trình dựa trên dữ liệu:

1. Đo coverage hiện tại và kiểm tra chất lượng báo cáo.
2. Xác định module có rủi ro cao hoặc thường xuyên thay đổi.
3. Bổ sung test cho các luồng trọng yếu trước.
4. Yêu cầu New Code đạt tiêu chí đã thống nhất.
5. Tăng dần coverage ở các module hiện hữu theo kế hoạch.
6. Rà soát exclusions và các khu vực không thể đo.
7. Theo dõi cả coverage lẫn sự ổn định của test.

Lộ trình không nhất thiết phải tăng tỷ lệ theo cùng một bước cho tất cả module. Một thành phần quan trọng có thể cần ưu tiên hơn thành phần ít rủi ro.

## 6. Ngưỡng coverage cần phản ánh phạm vi và mẫu số

Một tỷ lệ không có phạm vi rõ ràng rất dễ bị diễn giải sai. Coverage 85% trên 20 dòng mã khác với 85% trên 20.000 dòng. Cùng một phần trăm cũng có thể che giấu khu vực chưa được kiểm thử.

Khi đọc hoặc đặt ngưỡng, cần biết:

- Tử số là số dòng, câu lệnh, nhánh hay điều kiện đã được chạy?
- Mẫu số gồm những phần tử nào?
- Mã sinh tự động hoặc tệp ngoài phạm vi có bị loại không?
- Coverage tính trên toàn project, module, PR hay New Code?
- Báo cáo được tạo từ đúng commit không?
- Công cụ có đo được ngôn ngữ và loại tệp đang dùng không?

### 6.1. Không dùng trung bình cộng đơn giản cho coverage toàn dự án

Giả sử có hai module:

| Module | Dòng đã chạy | Dòng đủ điều kiện | Coverage |
|---|---:|---:|---:|
| A | 90 | 100 | 90% |
| B | 100 | 1.000 | 10% |

Trung bình cộng của hai tỷ lệ là 50%. Nhưng coverage tổng hợp theo số dòng là:

\[
\frac{90 + 100}{100 + 1000} \times 100\%
\approx 17.27\%
\]

Hai cách tính trả lời hai câu hỏi khác nhau. Trung bình cộng cho mỗi module trọng số như nhau; coverage tổng hợp theo dòng tính mỗi dòng đủ điều kiện như nhau. Nếu muốn đánh giá rủi ro, cả hai vẫn chưa đủ: cần biết module nào quan trọng hơn và phần chưa được chạy nằm ở đâu.

Không nên dùng một con số tổng hợp để che khuất module có rủi ro cao. Hãy xem metric theo module hoặc theo khu vực quan trọng khi cần.

### 6.2. Tỷ lệ cao không đồng nghĩa rủi ro thấp

Coverage 95% vẫn có thể bỏ sót 5% mã nằm trong nhánh xử lý hoàn tiền, phân quyền hoặc phục hồi lỗi. Coverage 70% có thể tập trung tốt vào logic quan trọng nhưng còn nhiều mã chuyển đổi hoặc adapter ít rủi ro chưa được chạy.

Điều đó không có nghĩa 70% luôn tốt hơn 95%. Nó cho thấy tỷ lệ cần được đọc cùng vị trí chưa được bao phủ, tác động nghiệp vụ và loại test đã thực hiện.

## 7. Vì sao đặt cùng một ngưỡng cho mọi dự án gây tác dụng ngược?

Một ngưỡng đồng nhất có vẻ dễ quản lý nhưng có thể tạo ra một số vấn đề:

### 7.1. Ngưỡng quá cao so với baseline

Nếu codebase có coverage thấp và thiết kế khó kiểm thử, yêu cầu toàn bộ dự án đạt ngay một mức rất cao có thể dẫn đến:

- Khối lượng test bù lớn mà không theo ưu tiên rủi ro.
- Refactor vội vàng chỉ để tăng phần trăm.
- Test yếu chỉ nhằm chạy qua dòng mã.
- Developer tìm cách loại trừ mã khỏi phạm vi.
- PR bị chặn bởi nợ kỹ thuật cũ không liên quan đến thay đổi mới.

Giải pháp là xây dựng baseline, tập trung vào New Code và lập kế hoạch cải thiện các khu vực rủi ro cao.

### 7.2. Ngưỡng quá thấp với luồng quan trọng

Nếu mọi module đều dùng một ngưỡng thấp để dễ đạt, các thành phần quan trọng có thể không có đủ bằng chứng kiểm thử. Một module xác thực hoặc tính toán tài chính cần test cho nhánh lỗi, dữ liệu biên và quyền truy cập, ngay cả khi coverage tổng thể của dự án đạt ngưỡng.

Nhóm cần đặt điều kiện riêng cho các luồng có tác động lớn và kiểm tra những nhánh quan trọng.

### 7.3. Chạy theo phần trăm

Khi coverage trở thành mục tiêu duy nhất, nhóm có thể tối ưu metric thay vì chất lượng:

- Thêm test không có assertion.
- Kiểm tra các dòng dễ chạy nhưng bỏ qua logic rủi ro.
- Loại trừ tệp có coverage thấp.
- Chia nhỏ hàm chỉ để công cụ tính khác đi.
- Bỏ qua flaky test hoặc chỉ chạy một phần bộ test.

Để hạn chế hành vi này, hãy kết hợp coverage với test quality, review, regression, defect trend và các điều kiện chất lượng khác.

### 7.4. Khó so sánh giữa dự án

Các dự án có ngôn ngữ, công cụ và cấu trúc khác nhau có thể có cách đo coverage khác nhau. Một tỷ lệ bằng nhau không nhất thiết có cùng ý nghĩa. Nếu dashboard xếp hạng dự án chỉ theo coverage, kết quả có thể khuyến khích so sánh sai.

Khi báo cáo ở cấp tổ chức, cần nêu định nghĩa metric, phạm vi, công cụ và mục tiêu của từng nhóm dự án. Có thể so sánh xu hướng trong cùng một dự án hoặc giữa các nhóm có định nghĩa tương thích.

## 8. Cách xây dựng ngưỡng theo rủi ro và bằng chứng

Một quy trình thiết lập ngưỡng có thể thực hiện theo các bước sau.

### Bước 1: Xác định phạm vi đo

Chọn rõ metric line, branch hoặc statement coverage; xác định project, module, New Code hay toàn bộ codebase. Kiểm tra source path, exclusions và cách nhập báo cáo.

### Bước 2: Đánh giá rủi ro

Xác định luồng nghiệp vụ quan trọng, dữ liệu nhạy cảm, mức độ phơi lộ và tác động khi lỗi xảy ra. Không dùng tỷ lệ coverage để thay thế đánh giá rủi ro.

### Bước 3: Đo baseline thực tế

Chạy test và thu thập coverage trên revision ổn định. Xác minh báo cáo được tạo từ đúng commit và mẫu số phản ánh đúng phạm vi. Nếu dữ liệu thiếu, sửa pipeline trước khi chọn ngưỡng.

### Bước 4: Xác định bằng chứng cần có

Chọn loại test phù hợp: unit, integration, contract hoặc end-to-end. Xác định các nhánh, điều kiện và trường hợp biên phải được kiểm tra. Với logic quan trọng, có thể yêu cầu assertion, review hoặc kiểm thử bổ sung ngoài coverage.

### Bước 5: Chọn ngưỡng khả thi

Chọn ngưỡng dựa trên baseline, rủi ro và khả năng duy trì test. Có thể dùng ngưỡng khác nhau theo module hoặc loại project nếu có định nghĩa và chủ sở hữu rõ ràng.

### Bước 6: Áp dụng trước cho New Code

Đặt điều kiện cho phần mã mới để ngăn chất lượng suy giảm. Khi đã ổn định, lập lộ trình nâng baseline ở các khu vực cũ.

### Bước 7: Theo dõi và điều chỉnh

Theo dõi gate fail, thời gian sửa, issue tái xuất hiện, flaky test và defect sau phát hành. Điều chỉnh khi có bằng chứng về thay đổi kiến trúc, rủi ro hoặc cách đo.

## 9. Ví dụ về chính sách coverage theo loại thành phần

Các giá trị dưới đây chỉ minh họa cách nhóm có thể thiết kế chính sách; chúng không phải chuẩn chung hoặc khuyến nghị mặc định cho mọi dự án.

| Thành phần giả định | Phạm vi ưu tiên | Cách đặt điều kiện |
|---|---|---|
| Dịch vụ thanh toán | New Code và logic tính tiền | Đặt ngưỡng coverage cho mã mới, yêu cầu test nhánh cho tính toán, làm tròn, retry và lỗi phụ thuộc |
| Dịch vụ xác thực | Module xác thực và phân quyền | Theo dõi branch coverage cùng test cho quyền hợp lệ, không hợp lệ, phiên hết hạn và truy cập bị từ chối |
| Thư viện dùng chung | API công khai và các module lõi | Yêu cầu test hợp đồng, đầu vào biên, tương thích và regression |
| Ứng dụng giao diện | Component và luồng người dùng quan trọng | Kết hợp component test, integration test và end-to-end cho các hành trình chính |
| Công cụ nội bộ | Logic cốt lõi và luồng dữ liệu | Chọn ngưỡng phù hợp baseline, ưu tiên test cho đầu vào sai và lỗi có thể phục hồi |

Không nên lấy các ví dụ này để xếp hạng dự án. Mục tiêu là thể hiện rằng ngưỡng và loại bằng chứng cần gắn với trách nhiệm của thành phần.

### 9.1. Ví dụ quality gate cho New Code

Một nhóm có thể mô tả chính sách ở dạng khái niệm:

~~~yaml
quality_gate:
  scope: new_code
  coverage:
    metric: line_coverage
    minimum: 80
    required_report: true
  additional_evidence:
    - branch_tests_for_critical_logic
    - assertions_for_expected_behavior
  exclusions:
    require_reason: true
    owner_required: true
~~~

Ngưỡng 80 trong ví dụ chỉ là con số minh họa. Tên metric, khả năng cấu hình và cách gate xử lý dữ liệu thiếu phụ thuộc nền tảng. Chính sách thực tế cần được hiệu chỉnh theo baseline và rủi ro của dự án.

### 9.2. Dữ liệu thiếu không phải coverage bằng 0

Quality gate cần phân biệt:

- **Measured 0%:** phép đo hoàn tất, có mẫu số hợp lệ và test không chạy qua dòng nào.
- **Missing:** không có báo cáo hoặc scanner không nhập được dữ liệu.
- **N/A:** phạm vi không có mã đủ điều kiện hoặc metric không phù hợp.
- **Pending:** lần phân tích chưa hoàn tất.

Nếu coverage là điều kiện bắt buộc, missing không nên tự động được coi là đạt. Nhóm cần xác định chính sách: chờ kết quả, yêu cầu chạy lại hoặc đánh dấu bước kiểm tra không đạt cho đến khi có bằng chứng. N/A chỉ được bỏ qua khi phạm vi và lý do đã được xác minh theo quy định.

## 10. Tích hợp ngưỡng vào commit, PR và CI

Một quality gate hữu ích cần tạo phản hồi gần với thời điểm thay đổi được tạo ra.

Luồng tham khảo:

~~~mermaid
flowchart TD
    A["Commit / Pull Request"] --> B["Build và test"]
    B --> C["Tạo coverage report"]
    C --> D["Kiểm tra dữ liệu và revision"]
    D --> E["Phân tích mã và nhập coverage"]
    E --> F["Đánh giá Quality Gate"]
    F --> G{"Dữ liệu hợp lệ và điều kiện đạt?"}
    G -->|Có| H["Hiển thị Passed trên PR"]
    G -->|Không đạt| I["Hiển thị điều kiện coverage chưa đạt"]
    G -->|Thiếu dữ liệu| J["Điều tra pipeline hoặc chờ analysis"]
    I --> K["Bổ sung test hoặc sửa mã"]
    J --> L["Khôi phục báo cáo và chạy lại"]
    K --> B
    L --> B
~~~

CI cần bảo đảm:

- Build, test, coverage và scanner dùng cùng commit SHA.
- Báo cáo coverage được tạo từ test của revision đang phân tích.
- Scanner đọc đúng định dạng và đường dẫn.
- Scope và exclusions nhất quán.
- Pipeline chờ analysis hoàn tất trước khi đọc gate status.
- PR hiển thị riêng trạng thái test, analysis và quality gate.
- Gate chỉ đánh giá khi metric có dữ liệu hợp lệ theo chính sách.

Nếu report không được tạo, đây là lỗi dữ liệu hoặc pipeline cần điều tra. Không nên dùng coverage của commit trước để quyết định PR hiện tại.

## 11. Đánh giá ngưỡng qua dữ liệu vận hành

Ngưỡng cần được xem xét định kỳ. Một chính sách ban đầu có thể hợp lý nhưng trở nên không phù hợp khi kiến trúc, mức độ rủi ro, đội ngũ hoặc công cụ thay đổi.

Một số tín hiệu nên theo dõi:

| Tín hiệu | Điều cần tìm hiểu |
|---|---|
| Tỷ lệ PR fail vì coverage | Ngưỡng có quá cao, baseline sai hoặc test thiếu không? |
| Thời gian khắc phục gate fail | Developer có thể xác định và xử lý điều kiện nhanh không? |
| Flaky test | Kết quả gate có ổn định qua các lần chạy không? |
| Defect sau phát hành | Test có bỏ sót lỗi quan trọng dù coverage đạt không? |
| Coverage theo module | Khu vực rủi ro cao có đang bị che bởi tỷ lệ toàn dự án không? |
| Exclusions tăng | Có xu hướng loại mã khỏi phạm vi để đạt ngưỡng không? |
| Chất lượng assertion | Test có xác minh hành vi hay chỉ chạy qua mã? |
| Thay đổi baseline | Xu hướng có còn so sánh được qua các lần phân tích không? |

Không nên điều chỉnh ngưỡng chỉ để giảm số lần gate fail. Nếu gate thường xuyên thất bại do report thiếu, hãy sửa pipeline. Nếu test flaky, cải thiện độ ổn định. Nếu ngưỡng không phản ánh rủi ro, thay đổi chính sách sau khi có phân tích và thống nhất.

### 11.1. Khi nào nên tăng ngưỡng?

Có thể cân nhắc tăng khi:

- Baseline đã ổn định và nhóm có khả năng duy trì test.
- Các module quan trọng đã có bộ test đáng tin cậy.
- Tỷ lệ gate fail không chủ yếu đến từ dữ liệu hoặc hạ tầng.
- Có bằng chứng cho thấy phần chưa được bao phủ vẫn chứa rủi ro đáng kể.
- Nhóm đã thống nhất kế hoạch và chi phí thực hiện.

### 11.2. Khi nào cần xem lại hoặc điều chỉnh ngưỡng?

Cần xem lại khi:

- Kiến trúc hoặc ngôn ngữ thay đổi khiến cách đo không còn phù hợp.
- Một phần mã không thể đo bằng công cụ hiện tại.
- Ngưỡng tạo ra test hình thức hoặc exclusions không hợp lý.
- Phạm vi New Code thay đổi.
- Dữ liệu thực tế cho thấy ngưỡng không tương quan với rủi ro hoặc defect.
- Một module được tách thành project riêng với trách nhiệm và baseline khác.

Điều chỉnh ngưỡng cần có lý do, người phê duyệt và ngày hiệu lực. Nếu thay đổi phạm vi hoặc cách tính, hãy ghi nhận để không diễn giải nhầm xu hướng lịch sử.

## 12. Những sai lầm cần tránh

1. **Dùng một ngưỡng cho mọi ngôn ngữ và thành phần:** bỏ qua khác biệt về kiến trúc, công cụ và rủi ro.
2. **Chỉ nhìn coverage tổng thể:** che giấu module quan trọng có coverage thấp.
3. **Đánh đồng line coverage với branch coverage:** bỏ sót các nhánh và điều kiện quan trọng.
4. **Coi coverage cao là test tốt:** bỏ qua assertion, dữ liệu biên và chất lượng kiểm thử.
5. **Đặt ngưỡng cao ngay cho codebase cũ:** tạo khối lượng nợ kỹ thuật khó xử lý.
6. **Hạ ngưỡng để làm PR xanh:** làm suy yếu chính sách mà không giải quyết nguyên nhân.
7. **Loại trừ mã tùy tiện:** làm metric mất tính đại diện.
8. **Coi dữ liệu thiếu là 0 hoặc Passed:** đưa ra kết luận không có bằng chứng.
9. **So sánh phần trăm khác phạm vi:** tạo xu hướng sai.
10. **Dùng coverage làm chỉ tiêu cá nhân:** khuyến khích tối ưu con số thay vì hành vi đúng.

## 13. Checklist thiết lập ngưỡng coverage

Trước khi đưa coverage vào quality gate, hãy kiểm tra:

- [ ] Đã chọn rõ line, statement, branch hoặc condition coverage.
- [ ] Đã xác định phạm vi project, module, PR hoặc New Code.
- [ ] Đã đánh giá rủi ro nghiệp vụ và mức độ phơi lộ.
- [ ] Đã xác định các luồng quan trọng và trường hợp lỗi cần test.
- [ ] Đã đo baseline từ dữ liệu của đúng commit.
- [ ] Mẫu số và source scope được xác minh.
- [ ] Generated code và exclusions có lý do, phạm vi và owner.
- [ ] Loại test phù hợp với kiến trúc và ranh giới thành phần.
- [ ] Test có assertion kiểm tra hành vi mong đợi.
- [ ] Có kiểm tra nhánh, dữ liệu biên và lỗi phụ thuộc khi cần.
- [ ] Ngưỡng phản ánh baseline và khả năng duy trì của nhóm.
- [ ] New Code gate được xác định nhất quán.
- [ ] Missing, N/A và Pending được xử lý theo chính sách rõ ràng.
- [ ] PR hiển thị trạng thái test, analysis và gate riêng biệt.
- [ ] Có kế hoạch theo dõi và xem lại ngưỡng bằng dữ liệu vận hành.

## Kết luận

Không có một ngưỡng coverage phù hợp cho mọi dự án vì rủi ro, kiến trúc, ngôn ngữ, phạm vi mã và khả năng kiểm thử khác nhau. Coverage chỉ đo phần mã được thực thi theo một phương pháp cụ thể; nó không chứng minh assertion đúng hoặc mọi hành vi sản phẩm đã được xác minh. Nhóm nên đánh giá rủi ro, đo baseline đáng tin cậy, chọn metric và phạm vi rõ ràng, kết hợp các cấp độ kiểm thử, áp dụng điều kiện phù hợp cho New Code và cải thiện codebase theo lộ trình. Quality gate có giá trị khi ngưỡng phản ánh bằng chứng và trách nhiệm của dự án, còn dữ liệu thiếu được xử lý minh bạch thay vì biến thành một con số thuận tiện.
