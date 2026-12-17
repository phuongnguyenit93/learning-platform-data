# Đồng bộ hủy đăng ký, sửa điểm và thu hồi kết quả

> **Trọng tâm bài học:** Lan truyền đúng đối tượng, phiên bản và phạm vi của một thay đổi học vụ có căn cứ đến mọi hệ thống liên quan. **Nguyên tắc cốt lõi:** Nhận được thông báo không đồng nghĩa đã áp dụng xong tác động; đích giữ lịch sử, kiểm tra phụ thuộc và không tự thay thế quyền quyết định của nguồn hoặc của cơ sở khác.

## Mục tiêu học tập

- Phân biệt hủy một lần đăng ký, sửa điểm và thu hồi kết quả bằng đối tượng, hiệu lực và hệ quả riêng.
- Thiết kế bảng tác động tới lịch học, LMS, tiên quyết, tích lũy, tài chính và công nhận tín chỉ của đúng hồ sơ chương trình.
- Kiểm chứng nguồn có thẩm quyền, phiên bản bản ghi và căn cứ thay thế trước khi áp dụng một thay đổi.
- Xử lý bản tin lặp, đến muộn, sai thứ tự và liên thông một phần mà không lặp tác động hay ghi đè bản mới.
- Lập bằng chứng theo từng đích để phân biệt đã nhận, đã áp dụng và đã hoàn tất nghĩa vụ xử lý phụ thuộc.

## 1. Vấn đề nghiệp vụ: dữ liệu đã gửi đi không thể chỉ sửa ở nơi gốc

Trong quản lý đào tạo, một thay đổi hợp lệ tại hệ thống đào tạo có thể làm nhiều hệ thống khác trở nên sai: cổng sinh viên vẫn hiện lớp đã hủy, LMS còn cho người học truy cập, hệ thống xét tốt nghiệp vẫn tính tín chỉ từ kết quả đã thu hồi, hoặc đối tác vẫn lưu bảng điểm cũ.

“Đồng bộ” ở đây không chỉ là chuyển giá trị mới. Đích nhận cần biết **đối tượng nào bị thay đổi, quyết định nào cho phép, phiên bản nào thay thế phiên bản nào, thay đổi có hiệu lực khi nào và những kết luận nào phải tính lại**.

Bài học thuộc phạm vi nghiệp vụ giáo dục và đào tạo. Các quy định, mã trường và con số trong ví dụ đều là **giả định để học**, không phải quy chế chung áp dụng cho mọi cơ sở.

## 2. Định danh đúng trước khi lan truyền thay đổi

### 2.1. Không dùng một “mã môn” cho mọi đối tượng

| Đối tượng | Ý nghĩa | Điều không được suy ra |
|---|---|---|
| Học phần | Đơn vị kiến thức trong danh mục, có mã, số tín chỉ và các phiên bản | Cùng mã học phần không có nghĩa mọi khóa áp dụng cùng nội dung hoặc cách tính |
| Lớp học phần | Một lần mở học phần trong một kỳ, có lịch, giảng viên, chỉ tiêu | Hủy một đăng ký không phải hủy cả lớp |
| Kỳ học | Phạm vi tổ chức đào tạo và các mốc khóa dữ liệu | Kỳ đã khóa không có nghĩa được xóa lịch sử khi có quyết định điều chỉnh |
| Lần đăng ký | Quan hệ một người học đăng ký một lớp học phần ở một lần cụ thể | Đăng ký lại cùng học phần phải có mã lần đăng ký khác |
| Lần thi/đánh giá | Một cơ hội đánh giá theo quy định, gắn người học và bối cảnh học tập | Điểm của lần thi sau không được ghi đè định danh của lần thi trước |
| Kết quả học tập | Kết quả được xác lập từ các thành phần/lần đánh giá theo chính sách | Kết quả mới nhất theo thời gian không nhất thiết là kết quả được dùng tích lũy |
| Quyết định công nhận tín chỉ | Quyết định cho phép dùng kết quả từ nguồn khác trong chương trình đích | Thu hồi chứng cứ nguồn không tự động đồng nghĩa mọi quyết định đích đã bị thu hồi |
| Bản tổng hợp/bảng điểm | Dữ liệu dẫn xuất hoặc tài liệu được phát hành theo một thời điểm | Cập nhật tổng hợp hiện tại không thay đổi âm thầm bản đã phát hành |

Khóa liên thông nên có ít nhất mã cơ sở, loại đối tượng và mã định danh ổn định. Không đối chiếu chỉ bằng họ tên, tên học phần hoặc mã sinh viên có thể trùng giữa các trường.

Nếu hệ thống cũ không có mã lần đăng ký, cần thống nhất ánh xạ và cấp mã bền vững trước khi nhận thay đổi. Không ghép “sinh viên + mã học phần” rồi cho rằng đó là cùng một lần học.

### 2.2. Gắn thay đổi với chương trình của từng khóa

Với một sinh viên, việc tính lại điều kiện phải tra đúng:

1. Cơ sở đào tạo và đơn vị có thẩm quyền.
2. Khóa tuyển sinh, ngành/chuyên ngành và phiên bản chương trình đang áp dụng.
3. Phiên bản danh mục học phần, quan hệ tương đương và quy tắc tiên quyết.
4. Phiên bản chính sách học vụ có hiệu lực cho nghiệp vụ đó.
5. Quyết định ngoại lệ hoặc chuyển chương trình, nếu có.

Một điểm đổi từ đạt sang không đạt có thể ảnh hưởng điều kiện học phần sau của khóa này nhưng không ảnh hưởng khóa khác. Đích nhận không được tự lấy chương trình hiện hành của trường thay cho chương trình áp dụng cho người học.

## 3. Phân biệt ba loại thay đổi

### 3.1. Hủy lần đăng ký

Hủy đăng ký làm thay đổi hiệu lực của **một lần đăng ký**. Ví dụ, cơ sở cho phép hủy trước hạn và hoàn lại suất; sau hạn có thể dùng trạng thái rút học với cách xử lý khác.

Không mặc định rằng hủy đăng ký sẽ:

- Xóa điểm danh, bài nộp, lần thi hoặc nghĩa vụ tài chính đã phát sinh.
- Hoàn toàn bộ học phí.
- Giải phóng suất ở mọi giai đoạn.
- Cho người đầu danh sách chờ vào lớp ngay.
- Xóa lớp khỏi bản ghi lịch sử học tập.

Hợp đồng liên thông phải phân biệt ít nhất đăng ký không thành công, đăng ký có hiệu lực rồi bị hủy, và rút học theo quyết định. Tên trạng thái có thể khác giữa các cơ sở nhưng ý nghĩa và hệ quả phải được ánh xạ rõ.

### 3.2. Sửa điểm

Sửa điểm thay thế một giá trị hoặc một kết luận đánh giá trước đó bằng phiên bản được phê duyệt mới. Nguyên nhân có thể là sửa nhập liệu, tính sai thành phần, chấm lại hoặc phúc khảo.

Sửa điểm không đồng nghĩa thu hồi toàn bộ kết quả. Một kết quả sau sửa vẫn có thể **hợp lệ nhưng không đạt**. Ngược lại, điểm tăng sau phúc khảo vẫn phải đi qua quy trình phê duyệt và công bố tương ứng, không được đồng bộ trực tiếp từ bản nháp của giảng viên.

Phải phân biệt:

- Điểm thành phần, điểm lần thi, điểm tổng kết học phần.
- Giá trị trước và sau sửa.
- Trạng thái phê duyệt/công bố.
- Kết luận đạt/không đạt theo chính sách được chỉ định.
- Việc chọn kết quả để tính tích lũy khi có học lại hoặc nhiều lần thi.

### 3.3. Thu hồi kết quả

Thu hồi làm cho một kết quả đã được xác lập **không còn được phép sử dụng trong phạm vi quyết định thu hồi**. Ví dụ giả định: phát hiện kết quả được gán nhầm người học và hội đồng có thẩm quyền ra quyết định thu hồi.

Thu hồi không phải sửa điểm về 0. Điểm 0 có thể là một kết quả hợp lệ; kết quả bị thu hồi là một trạng thái hiệu lực khác. Cũng không được xóa lần thi để che mất căn cứ đã từng phát sinh.

Cần ghi rõ đối tượng bị thu hồi:

- Một kết quả của một lần đánh giá.
- Kết quả tổng kết của một lần học.
- Quyết định công nhận tín chỉ.
- Một tài liệu kết quả đã phát hành.

Bốn đối tượng này không được dùng chung một cờ “đã xóa”. Thu hồi một kết quả nguồn chỉ khởi động việc rà soát các quyết định phụ thuộc; thẩm quyền và thủ tục thu hồi mỗi quyết định đích phải được xác định riêng.

## 4. Nguồn có thẩm quyền và ranh giới trách nhiệm

Một hệ thống nhận có thể biết dữ liệu đã lỗi thời nhưng không có quyền tự tạo quyết định học vụ mới.

| Thay đổi | Nguồn xác lập trong mô hình giả định | Đích cần phản ánh | Việc đích không được tự làm |
|---|---|---|---|
| Hủy đăng ký đã được chấp thuận | Phân hệ đăng ký của hệ thống đào tạo | Cổng sinh viên, LMS, xếp lịch cá nhân, quản lý thi, học phí | Tự xóa nghĩa vụ học phí hoặc ghi trạng thái vắng thi |
| Điểm sửa đã được phê duyệt và công bố | Phân hệ quản lý điểm | Bảng điểm, xét điều kiện học tiếp, học bổng, xét tốt nghiệp | Chọn điểm cao hơn vì có lợi hơn nếu chính sách không quy định như vậy |
| Thu hồi kết quả | Phân hệ quản lý kết quả theo quyết định có thẩm quyền | Tổng hợp tín chỉ, xét điều kiện, kho bảng điểm, đơn vị đã nhận kết quả | Tự thu hồi bằng hoặc quyết định tốt nghiệp |
| Thu hồi công nhận tín chỉ | Phân hệ quản lý công nhận theo quyết định tương ứng | Chương trình cá nhân, tiến độ đào tạo, xét tốt nghiệp | Sửa kết quả học tập gốc tại trường đối tác |
| Điều chỉnh khoản phải thu/hoàn phí | Phân hệ tài chính theo chính sách và phê duyệt | Công nợ, thanh toán, cổng sinh viên | Suy từ sự kiện hủy đăng ký rằng tiền đã được hoàn |

Nếu một trường sử dụng hệ thống khác làm nguồn chính thức, bảng trách nhiệm phải được thay đổi theo thực tế. Điểm quan trọng là với mỗi loại dữ liệu chỉ rõ **nguồn nào quyết định**, **đích nào tính lại** và **ai xử lý tranh chấp**.

Đối tác gửi thông báo thu hồi không phải là lời cho phép bỏ qua kiểm tra nguồn. Cần xác thực đơn vị gửi, định danh bản ghi, quyền phát hành và phạm vi quyết định trước khi sử dụng. Thông tin chưa xác minh được đưa vào hàng đợi rà soát, không tự động làm mất tín chỉ.

## 5. Từ quyết định nghiệp vụ đến một thay đổi có thể liên thông

### 5.1. Tách yêu cầu, quyết định và sự kiện

Một yêu cầu “xin hủy lớp” chưa phải việc hủy đã thành công. Tương tự, đơn phúc khảo chưa phải điểm đã được thay đổi.

Luồng tối thiểu:

```mermaid
flowchart TD
    A["Tiếp nhận yêu cầu hoặc quyết định thay đổi"] --> B{"Đúng nguồn và đủ thẩm quyền?"}
    B -->|Chưa đủ| C["Giữ hồ sơ chờ xác minh"]
    C -->|Bổ sung căn cứ| B
    B -->|Đã đủ| D["Ghi thay đổi chính thức và nhiệm vụ phát"]
    D --> E["Gửi đúng đối tượng và phiên bản tới các đích"]
    E --> F{"Bản tin hoặc tác động đã xử lý?"}
    F -->|Đã xử lý| G["Trả lại kết quả cũ, không lặp hệ quả"]
    F -->|Chưa xử lý| H{"Đủ ánh xạ và phiên bản phụ thuộc?"}
    H -->|Chưa đủ| I["Đối soát hoặc lấy bản chính thức theo hợp đồng"]
    I --> H
    H -->|Đã đủ| J["Áp dụng trạng thái đúng phạm vi"]
    J --> K["Tính lại và mở hồ sơ tác động theo chính sách"]
    K --> L{"Còn quyết định đích hoặc phản hồi chưa hoàn tất?"}
    L -->|Còn| M["Theo dõi đúng chủ xử lý, không báo xong"]
    M --> K
    L -->|Không| N["Đóng chuỗi trong phạm vi đã đối soát"]
    G --> L
```

Tại thời điểm ghi nhận chính thức, hệ thống nguồn cần lưu cả thay đổi và nhiệm vụ phát thông báo một cách nhất quán. Không để “đã hủy trên hệ thống đào tạo nhưng không có dấu vết nào để gửi lại”. Đây là yêu cầu về khả năng hoàn tất nghiệp vụ, dù giải pháp kỹ thuật có thể khác nhau.

### 5.2. Thông tin tối thiểu cần trao đổi

| Nhóm | Dữ liệu cần có | Mục đích |
|---|---|---|
| Định danh | Cơ sở, người học nội bộ, học phần, lớp học phần, kỳ, lần đăng ký/lần thi/kết quả | Sửa đúng đối tượng |
| Loại thay đổi | Hủy đăng ký, công bố điểm sửa, thu hồi kết quả, khôi phục theo quyết định mới | Không suy nghĩa từ giá trị rỗng |
| Phiên bản | Mã sự kiện, mã nghiệp vụ thay đổi, phiên bản bản ghi và phiên bản hợp đồng | Chống lặp và phân biệt bản cũ/mới |
| Căn cứ | Mã quyết định, mã lý do, chủ thể phê duyệt, trạng thái công bố | Kiểm tra thẩm quyền và khả năng sử dụng |
| Thời gian | Thời điểm quyết định, có hiệu lực, công bố, phát và nhận | Phân biệt hồi tố với lỗi truyền chậm |
| Phạm vi chính sách | Cơ sở, khóa, chương trình và phiên bản chính sách áp dụng | Tính lại đúng quy tắc |
| Nội dung | Trạng thái mới; giá trị trước/sau nếu được phép; các liên kết phụ thuộc | Xác định tác động |
| Theo dõi | Mã thao tác, tương quan, nguyên nhân, nguồn tra bản chính thức | Theo dõi chuỗi ảnh hưởng và đối soát |

Không gửi toàn bộ hồ sơ cá nhân hoặc nội dung chi tiết của đơn khiếu nại cho mọi đích. Đích quản lý tín chỉ thường cần mã lý do, trạng thái hiệu lực và căn cứ tra cứu, không cần tài liệu nhạy cảm của vụ việc.

Ví dụ dưới đây là hợp đồng minh họa cho điểm đã công bố. Các mã không đại diện dữ liệu thật:

```json
{
  "eventId": "EVT-EDUA-RES101-004",
  "changeId": "CHG-EDUA-017",
  "eventType": "PublishedResultCorrected",
  "schemaVersion": 1,
  "institutionId": "EDU-A",
  "studentId": "SV-017",
  "academicTermId": "HK2-2026",
  "courseId": "HP-CS101",
  "courseOfferingId": "LHP-CS101-01",
  "registrationAttemptId": "REG-017-CS101-01",
  "assessmentAttemptId": "EX-017-CS101-01",
  "resultId": "RES-017-CS101-01",
  "entityVersion": 4,
  "previousPublishedVersion": 3,
  "decisionId": "QD-SD-017",
  "policyVersion": "HV-2026.2",
  "programVersion": "CT-CNTT-K2026-v1",
  "publishedState": {
    "score": 4.0,
    "validity": "VALID",
    "outcome": "FAILED"
  },
  "supersedesPublishedVersion": 3,
  "effectiveAt": "2026-12-10T09:00:00+07:00",
  "publishedAt": "2026-12-11T14:00:00+07:00"
}
```

Trường phiên bản xuất bản ở đây chỉ rõ bản được thay thế. Không giả định mọi lần lưu nháp đều được gửi cho đích. Quy ước thang điểm, làm tròn, kiểu số và ý nghĩa ngày hiệu lực phải nằm trong hợp đồng, không được suy từ ví dụ.

## 6. Đồng bộ hủy đăng ký: bảo toàn suất, lịch và nghĩa vụ

### 6.1. Chuỗi tác động cần theo dõi

Sau quyết định hủy, từng đích nhận phải áp dụng hệ quả đúng phạm vi:

- **Đăng ký:** lần đăng ký chuyển trạng thái; lưu lý do, căn cứ và thời điểm.
- **Chỉ tiêu:** chỉ giải phóng suất nếu chính sách của cơ sở cho phép trong giai đoạn đó.
- **Danh sách chờ:** xem xét người kế tiếp, kiểm tra lại điều kiện hiện tại trước khi cấp hoặc giữ suất.
- **Lịch cá nhân:** bỏ nghĩa vụ tham gia lớp đã hủy từ thời điểm có hiệu lực, không xóa lịch sử điểm danh.
- **LMS:** điều chỉnh quyền truy cập theo chính sách lưu bài nộp và khiếu nại, không xóa bài nộp mặc định.
- **Tổ chức thi:** tính lại tư cách dự thi của đúng lần đăng ký; không đụng vào lần học khác.
- **Học phí:** chuyển yêu cầu tính điều chỉnh; hiển thị riêng tình trạng công nợ và hoàn tiền.
- **Cổng sinh viên:** cho biết đăng ký đã hủy, tài chính đang xử lý hay đã hoàn tất.

Không cần buộc mọi đích hoàn thành tức thì mới công nhận việc hủy. Tuy nhiên, phải nêu rõ đích nào là điều kiện bắt buộc trước khi mở quyền mới. Chẳng hạn, không cấp thêm suất khi nguồn quản lý chỉ tiêu chưa xác nhận suất đã được giải phóng.

### 6.2. Tranh suất cuối và danh sách chờ

Giả sử lớp có 30 suất, đang đủ 30 người. SV-017 hủy hợp lệ, SV-028 đứng đầu danh sách chờ, SV-029 đồng thời tự đăng ký.

Nếu chính sách ưu tiên danh sách chờ, suất vừa giải phóng phải được đưa vào cơ chế cấp suất có kiểm soát tại nguồn. Hai hệ thống nhận không được cùng nhìn “còn 1 chỗ” rồi chấp thuận hai người.

Một thiết kế nghiệp vụ minh bạch cần quy định:

1. Hủy thành công ghi nhận đúng một lần giải phóng suất.
2. Nguồn chỉ tiêu quyết định giữ suất cho người chờ hay mở đăng ký tự do.
3. Trước khi xác nhận SV-028, kiểm tra lại tiên quyết theo chương trình của khóa, giới hạn tín chỉ và lịch hiện tại.
4. Nếu SV-028 có lịch trùng mới phát sinh, xử lý bỏ qua/giữ chờ theo chính sách được nêu rõ, không mặc định phạt hoặc loại vĩnh viễn.
5. Suất đã giữ có thời hạn nếu trường dùng cơ chế mời xác nhận; hết hạn thì chuyển đúng quy trình.
6. Thông báo hủy bị gửi lại không được tạo thêm suất hoặc thêm lời mời.

Đếm số người từ bản sao LMS không phải căn cứ cấp suất. Bản sao đó có thể chậm hoặc giữ người học để bảo toàn bài nộp.

### 6.3. Hủy rồi đăng ký lại

REG-017-CS102-01 đã hủy phải tiếp tục tồn tại trong lịch sử. Nếu được phép đăng ký lại, tạo REG-017-CS102-02.

Bản tin hủy đến muộn của lần 01 chỉ tác động lần 01. Nó không được khóa LMS hoặc xóa lịch của lần 02 một cách mù quáng. Đích cấp quyền phải tính lại **quyền hiệu lực từ tất cả quan hệ còn hợp lệ**, thay vì chỉ thực hiện câu lệnh “remove user” theo bản tin cũ.

## 7. Đồng bộ sửa điểm: tính lại kết luận, không chỉ thay một ô số

### 7.1. Ví dụ giả định theo đúng chương trình

Cơ sở EDU-A áp dụng cho khóa K2026:

- Chương trình CT-CNTT-K2026-v1.
- Chính sách HV-2026.2: ngưỡng đạt HP-CS101 là 5,0; HP-CS102 yêu cầu đã đạt HP-CS101.
- Bản kết quả đã công bố v3 của SV-017 cho HP-CS101 là 5,5.
- Sau xử lý sai sót và quyết định QD-SD-017, bản v4 là 4,0, vẫn hợp lệ nhưng không đạt.
- SV-017 đã có một lần đăng ký HP-CS102 dựa trên bản v3.

Các con số chỉ đủ để phân tích ca này; không suy thành thang điểm hoặc quy định chung của các trường.

### 7.2. Bản đồ tác động

| Đối tượng phụ thuộc | Phải làm | Không được làm mặc định |
|---|---|---|
| Bảng điểm hiện tại | Thay kết quả đang hiển thị bằng bản v4, có dấu vết điều chỉnh | Giữ 5,5 chỉ vì đã hiển thị trước đó |
| Tổng tín chỉ tích lũy | Tính lại từ các kết quả hợp lệ và quy tắc chọn kết quả | Trừ thẳng một số tín chỉ mà không kiểm tra học lại/tương đương |
| Điểm trung bình | Tính lại theo chính sách áp dụng và thời điểm hiệu lực | Dùng công thức của chương trình mới nhất cho mọi khóa |
| Đăng ký HP-CS102 | Đánh dấu cần rà soát tiên quyết; chuyển người có thẩm quyền xử lý | Tự hủy hồi tố đăng ký đã được chấp thuận nếu chính sách chưa cho phép |
| Học bổng/cảnh báo học vụ | Tính lại hoặc tạo hồ sơ rà soát cho kỳ liên quan | Tự thu tiền học bổng đã chi hoặc tự kỷ luật |
| Xét tốt nghiệp | Kiểm tra lại điều kiện và tạm chặn bước quyết định mới nếu quy định yêu cầu | Tự thu hồi quyết định tốt nghiệp/bằng đã cấp |
| Công nhận tín chỉ ở nơi khác | Gửi bản sửa và căn cứ đến đích đã nhận kết quả | Tự sửa quyết định công nhận của cơ sở khác |

Nếu SV-017 đã đạt HP-CS101 bằng một lần học lại hợp lệ khác, việc đổi v3 thành v4 có thể không làm mất điều kiện tiên quyết. Hệ thống phải xét toàn bộ chứng cứ được phép dùng, không chỉ lần học đang bị sửa.

### 7.3. Sản phẩm mẫu: phiếu theo dõi bản sửa v4 và tác động liên thông

Dùng đúng EDU-A, K2026, CT-CNTT-K2026-v1, HV-2026.2 và QD-SD-017 ở mục 7.1. Giả định bổ sung của **riêng kịch bản này**: nguồn đã hoàn tất phê duyệt/công bố; đích bảng điểm hiện tại đã xác nhận áp dụng v4; đích kiểm tra tiên quyết cũng đã áp dụng v4 và đang rà soát HP-CS102; hồ sơ xét tốt nghiệp mới ở giai đoạn chuẩn bị; đích công nhận tín chỉ bên ngoài chưa phản hồi. Không có dữ liệu tín chỉ, các lần học khác hoặc quy tắc xử lý hồi tố đầy đủ, nên không tính một tổng tín chỉ/GPA tưởng tượng hay tự kết luận hủy đăng ký.

Chuyên viên đi từ quyết định nguồn, đối chiếu định danh/phiên bản, phân loại từng đích, rồi lập **phiếu EDUA-CHG017-01**. Các bằng chứng phản hồi trong phiếu là giả định đã cung cấp ở đoạn trên, không phải kết quả đo một hệ thống thật.

| Thành phần của phiếu | Giá trị hoặc kết luận được phép ghi |
|---|---|
| Phạm vi hồ sơ | EDU-A; SV-017; K2026; CT-CNTT-K2026-v1; HV-2026.2 |
| Đối tượng thay đổi | RES-017-CS101-01, gắn REG-017-CS101-01 và EX-017-CS101-01 trong HK2-2026 |
| Căn cứ và liên kết | QD-SD-017; CHG-EDUA-017; EVT-EDUA-RES101-004; bản công bố v4 thay v3 |
| Thời gian | Có hiệu lực 10/12/2026 09:00 +07:00; công bố 11/12/2026 14:00 +07:00; thời điểm nhận/áp dụng giữ riêng theo phản hồi từng đích |
| Sự thật hiện hành | Điểm 4,0; VALID; FAILED theo ngưỡng 5,0 của HV-2026.2; không phải REVOKED |
| Đích bảng điểm hiện tại | Đã áp dụng v4 theo phản hồi giả định; giữ quan hệ với v3 và căn cứ sửa, không xóa v3 khỏi lịch sử |
| Đích tiên quyết / HP-CS102 | Đã áp dụng v4, hồ sơ rà soát còn mở; phải xác định chứng cứ khác và quy tắc hồi tố trước kết luận, chưa ghi “đăng ký đã hủy” |
| Đích tích lũy / xét tốt nghiệp | Nhiệm vụ tính lại và kiểm điều kiện còn mở; cần đủ kết quả, quy tắc chọn và chính sách trước khi chốt tổng; chưa ghi quyết định tốt nghiệp bị thu hồi |
| Đích công nhận bên ngoài | Chưa có phản hồi; trạng thái áp dụng và quyết định công nhận phụ thuộc đều chưa được chứng minh |
| Kết luận chuỗi | Nguồn đã công bố và một số đích đã áp dụng, nhưng **chưa hoàn tất tác động liên thông**; giữ người chịu trách nhiệm và hạn xử lý theo thỏa thuận |
| Phạm vi cung cấp dữ liệu | Đích nhận mã kết quả, phiên bản, căn cứ và thông tin cần tính lại; không phát tán nội dung đơn phúc khảo hoặc hồ sơ cá nhân cho mọi nơi |

**Ba lựa chọn thiết kế cần bảo vệ:**

1. **Giữ hai lớp sự thật và nghĩa vụ xử lý.** v4 = 4,0 là sự thật tại nguồn; hủy HP-CS102 hoặc thu hồi công nhận ở nơi khác là quyết định phụ thuộc. Vì vậy một bản tin sửa điểm không mang sẵn quyền thực hiện mọi hậu quả.
2. **Gắn trạng thái theo đích thay vì dùng một cờ chung.** Bảng điểm áp dụng thành công không che việc đối tác chưa nhận hoặc người có thẩm quyền chưa giải quyết rà soát. Phiếu chỉ được đóng khi phạm vi đã cam kết có đủ kết luận.
3. **Giữ định danh và chuỗi phiên bản bất biến.** REG, EX và RES không đổi chỉ vì phúc khảo; eventId chống nhận lại và changeId chống cùng thay đổi bị đóng gói mới. Phản hồi phải nêu đúng v4 để không lấy ACK của v3 làm bằng chứng hoàn tất.

**Nhánh ngoại lệ.** Nếu v3 = 5,5 đến sau v4, giữ v4 hiện hành và trả thông tin đã xử lý, không khôi phục chứng cứ đạt. Nếu đối tác chỉ hỗ trợ giá trị điểm mà không phản ánh hiệu lực, giữ hồ sơ ngoại lệ và thống nhất ánh xạ phù hợp; không thay thu hồi bằng điểm 0. Nếu sau đó nhận một quyết định khôi phục, chỉ dùng khi nguồn, phạm vi, hiệu lực và phiên bản mới đã được xác minh; bản v3 cũ gửi lại không phải căn cứ khôi phục.

### 7.4. Phúc khảo và nhiều lần thi

Có thể có trạng thái đang phúc khảo trong khi điểm công bố hiện tại vẫn có hiệu lực. Có trường lại quy định tạm dừng một số quyết định khi phúc khảo đang mở. Phải trao đổi rõ chính sách nào áp dụng.

Khi phúc khảo hoàn tất:

- Không tự tạo một “lần thi mới” nếu đó chỉ là chấm lại cùng lần thi.
- Liên kết bản điểm sửa với đúng lần đánh giá, quyết định và bản công bố cũ.
- Nếu không đổi điểm, vẫn có thể lưu kết quả xử lý phúc khảo, nhưng không phát sự kiện sửa điểm giả.
- Nếu kết quả tổng kết phụ thuộc nhiều thành phần, nguồn có thẩm quyền phải công bố kết quả tính lại; đích không tự tái hiện công thức từ dữ liệu thiếu.

Nếu có thi lại hoặc học lại thật, phải lưu các lần riêng và quy tắc chọn kết quả. “Lấy điểm mới nhất”, “lấy điểm cao nhất” hay “giữ cả hai trên bảng điểm” là chính sách riêng, không phải một mặc định kỹ thuật.

## 8. Đồng bộ thu hồi: chặn sử dụng nhưng giữ lịch sử

### 8.1. Mô hình trạng thái có ý nghĩa học vụ

Một mô hình minh họa có thể tách hai chiều:

- **Công bố:** nháp, đã phê duyệt, đã công bố.
- **Hiệu lực:** hợp lệ, tạm đình chỉ sử dụng theo quyết định, đã thu hồi.

Một kết quả đã công bố nhưng bị thu hồi vẫn là bản ghi đã từng được công bố. Không đổi nó thành “chưa bao giờ tồn tại”.

Sự kiện thu hồi phải nêu rõ kết quả bị ảnh hưởng, phiên bản quyết định, thời điểm hiệu lực và phạm vi cấm sử dụng. Khôi phục kết quả, nếu được phép, phải dựa trên quyết định mới và phiên bản mới. Không khôi phục chỉ vì nhận lại một bản điểm cũ còn trạng thái hợp lệ.

### 8.2. Các hệ quả không được nhập làm một

Ví dụ độc lập: RES-029-CS102-01 được xác định gán nhầm người học, sau đó có quyết định thu hồi hợp lệ.

1. Kho kết quả giữ bản ghi với trạng thái đã thu hồi và liên kết quyết định.
2. Tổng hợp hiện tại loại kết quả này khỏi tập chứng cứ được dùng theo phạm vi quyết định.
3. Dịch vụ xác minh trực tuyến trả trạng thái hiện tại, không chỉ trả bản điểm đã ký trước đó.
4. Tài liệu đã phát hành được đánh dấu không còn hiệu lực hoặc được thay thế theo thủ tục tài liệu của cơ sở.
5. Nơi đã nhận kết quả được thông báo và theo dõi phản hồi.
6. Các quyết định học vụ phụ thuộc được đưa vào quy trình xem xét có thẩm quyền.

Nếu hồ sơ xét tốt nghiệp mới đang chuẩn bị, có thể cần chặn việc duyệt tiếp khi thiếu điều kiện. Nếu quyết định tốt nghiệp đã ban hành, đó là một hồ sơ xử lý khác. Không biến thao tác đồng bộ thành quyền thu hồi văn bằng.

### 8.3. Liên thông công nhận tín chỉ

Một kết quả nguồn có thể được dùng cho nhiều quyết định công nhận tại các cơ sở khác nhau. Vì vậy cần lưu được quan hệ:

```text
Kết quả nguồn + cơ sở nguồn + phiên bản
  → hồ sơ đề nghị công nhận
  → quyết định công nhận tại cơ sở đích
  → học phần/tín chỉ được miễn hoặc tích lũy trong chương trình đích
```

Khi nguồn gửi bản thu hồi đã xác thực, đích cần đánh dấu chứng cứ nguồn không còn hợp lệ, xác định quyết định công nhận bị ảnh hưởng và xử lý theo chính sách của mình. Nếu cần quyết định thu hồi công nhận riêng, phải ghi rõ trạng thái “đang rà soát”, không nói tín chỉ đã bị thu hồi khi mới nhận cảnh báo.

Không lan truyền thu hồi bằng cách sửa kết quả của mọi người học cùng học phần, cùng lớp hoặc cùng chứng chỉ. Phạm vi là các bản ghi được quyết định và các quan hệ phụ thuộc đã được xác minh.

## 9. Bản tin trùng, sai thứ tự và thay đổi hồi tố

### 9.1. Hai lớp chống lặp

- **Theo bản tin:** cùng eventId nhận lại không áp dụng lần hai.
- **Theo nghiệp vụ:** cùng changeId hoặc cùng quyết định và phiên bản có thể được đóng gói lại trong bản tin khác; không được hoàn phí, giải phóng suất hoặc tạo hồ sơ thu hồi hai lần.

Đích cần ghi nhận việc đã áp dụng và kết quả nghiệp vụ tương ứng. Chỉ ghi “đã nhận bản tin” chưa đủ để chứng minh không lặp tác động.

### 9.2. Phiên bản chỉ có nghĩa trong đúng đối tượng và hợp đồng

Nếu đích đã áp dụng kết quả v4 rồi nhận v3, không cho v3 ghi đè. Nếu nhận một bản có khoảng nhảy phiên bản, cần biết hợp đồng đang sử dụng:

- Luồng phát mọi phiên bản liên tiếp: có thể phát hiện thiếu bản và chờ/đối soát.
- Luồng chỉ phát các bản đã công bố: số phiên bản bản ghi có thể nhảy do có bản nháp; không coi mọi khoảng nhảy là lỗi.
- Thông báo chứa đầy đủ trạng thái chính thức: có thể lấy bản chính thức mới nhất để hội tụ nếu hợp đồng cho phép.
- Thông báo chỉ chứa phần thay đổi: không áp dụng khi thiếu nền tảng cần thiết; yêu cầu bổ sung hoặc lấy lại bản chuẩn.

Không so phiên bản của kết quả với phiên bản của đăng ký. Không dùng thời gian nhận bản tin hoặc đồng hồ máy chủ để thay thế phiên bản do nguồn quản lý.

### 9.3. Thứ tự giữa các loại đối tượng

Một chuỗi sửa điểm có thể phát ra thông báo điểm sửa, yêu cầu tính lại tích lũy và yêu cầu rà soát đăng ký học tiếp. Các thông báo khác đối tượng có thể đến lệch thứ tự.

Đích phải giữ quan hệ nguyên nhân. Nếu tác vụ rà soát HP-CS102 tham chiếu RES-017-CS101-01 v4 nhưng đích mới có v3, không được kết luận dựa trên v3 rồi đóng hồ sơ. Nó cần lấy đủ dữ liệu hoặc chờ, đồng thời hiển thị việc chưa hoàn tất.

Không cần giả định một số thứ tự toàn cục cho mọi hệ thống. Cần phiên bản đúng đối tượng, mã thay đổi và các điều kiện phụ thuộc rõ ràng.

### 9.4. Hồi tố và khóa kỳ

Ba thời điểm cần tách biệt:

- Quyết định có hiệu lực về học vụ.
- Bản mới được công bố.
- Hệ thống đích nhận và áp dụng.

Một quyết định tháng 12 có thể điều chỉnh kết quả của kỳ trước theo thẩm quyền cho phép. Kỳ đã khóa thường đòi hỏi một nghiệp vụ điều chỉnh có kiểm soát, không phải âm thầm mở khóa và sửa số liệu cũ.

Nên phân biệt “bảng điểm theo dữ liệu đã biết tại ngày phát hành” với “kết quả hiện hành sau điều chỉnh”. Cả hai có ích khi giải quyết khiếu nại, nhưng phải gắn nhãn rõ để người dùng không hiểu nhầm bản lịch sử vẫn có giá trị hiện tại.

## 10. Theo dõi hoàn tất và xử lý đồng bộ một phần

### 10.1. Bốn mức không được đánh đồng

| Mức | Bằng chứng | Kết luận cho phép |
|---|---|---|
| Đã phát | Nguồn ghi nhận thông báo được đưa vào kênh gửi | Chưa biết đích đã nhận |
| Đã nhận | Đích xác nhận nhận được và kiểm tra cấu trúc | Chưa biết dữ liệu nghiệp vụ đã đổi |
| Đã áp dụng | Đích ghi trạng thái/phiên bản chính thức đã áp dụng | Đích đó đã phản ánh thay đổi |
| Đã xử lý tác động | Tính lại, rà soát và quyết định phụ thuộc được giải quyết theo phạm vi | Chuỗi nghiệp vụ đã hoàn tất ở phạm vi được báo cáo |

Không báo “đã đồng bộ tất cả” khi mới có phản hồi của LMS mà bảng điểm đối tác chưa áp dụng. Cũng không gọi việc một hồ sơ rà soát đang chờ hội đồng là lỗi truyền dữ liệu.

### 10.2. Các nhóm lỗi và hướng xử lý

| Tình huống | Hướng xử lý nghiệp vụ |
|---|---|
| Đích tạm ngừng hoạt động | Gửi lại có kiểm soát, giữ cùng định danh thay đổi; không sửa lại điểm nguồn để kích hoạt gửi |
| Không tìm thấy lần đăng ký/lần thi | Giữ bản tin chờ đối chiếu ánh xạ; không tự ghép với lần gần nhất |
| Đích chưa hỗ trợ trạng thái thu hồi | Chặn việc xem đó là đã đồng bộ; đưa vào xử lý ngoại lệ, không ánh xạ sang điểm 0 |
| Điểm sửa dựa trên bản cũ trong khi có phúc khảo mới | Chuyển nguồn giải quyết xung đột phiên bản; đích không chọn ngẫu nhiên |
| Hoàn phí đã thực hiện trước khi hủy bị sửa lại | Tạo nghiệp vụ điều chỉnh tài chính theo thẩm quyền; không xóa giao dịch đã trả tiền |
| Đối tác không phản hồi | Phân loại theo mức rủi ro và thời hạn đã thỏa thuận; người phụ trách theo dõi bằng chứng liên hệ |
| Bản tổng hợp dùng chính sách sai khóa | Sửa cấu hình/ánh xạ, tính lại nhóm ảnh hưởng và đối soát, không chỉ gửi lại cùng giá trị |
| Người dùng thấy dữ liệu cũ do bộ nhớ đệm | Kiểm tra phiên bản hiển thị và thời điểm cập nhật; làm mới bản sao theo hợp đồng |

Việc nhận thất bại tại đích không tự động đảo ngược quyết định hợp lệ tại nguồn. Hoàn tác, nếu thật sự cần, là một thay đổi có căn cứ mới, không phải “undo” vì mạng chậm.

### 10.3. Đối soát chủ động

Ngoài gửi sự kiện, cần cơ chế so sánh định kỳ hoặc theo đợt các thay đổi rủi ro cao:

- Danh sách quyết định hủy/sửa/thu hồi theo khoảng phát hành và cơ sở.
- Trạng thái và phiên bản chính thức tại nguồn so với từng đích bắt buộc.
- Số hồ sơ tác động đang mở, quá hạn hoặc bị từ chối.
- Đăng ký còn hiệu lực tại nguồn nhưng bị mất quyền học ở đích, và ngược lại.
- Kết quả đã thu hồi nhưng vẫn đang được tính tín chỉ hoặc xác minh là hợp lệ.
- Tài liệu đã phát hành trước điều chỉnh và tình trạng thông báo thay thế.

Đối soát phải dùng định danh và phiên bản, không chỉ tổng số bản ghi. Hai hệ thống cùng có 30 sinh viên vẫn có thể đang chứa hai danh sách khác nhau.

## Lỗi thường gặp và cách sửa

| Cách làm sai / biểu hiện | Nguyên nhân hoặc hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Hủy lần 01 bằng thao tác bỏ mọi quyền của sinh viên trong lớp | Không xét lần đăng ký lại còn hiệu lực; người học bị mất quyền LMS sai | Áp dụng hủy theo mã lần đăng ký rồi tính quyền từ tất cả quan hệ hợp lệ, giữ lịch sử lần 01 và lần 02 |
| Nhận lặp thông báo hủy rồi cộng thêm một suất | Nhầm bản tin với một quyết định hủy mới; có thể cấp quá chỉ tiêu | Ghi kết quả đã áp dụng theo eventId và changeId, chỉ phát sinh một lần giải phóng theo quyết định |
| Đổi kết quả thu hồi thành điểm 0 | Lẫn hiệu lực với mức độ đạt; công thức tích lũy có thể tiếp tục chọn nguồn không được dùng | Giữ điểm lịch sử, gắn hiệu lực/phạm vi quyết định và loại khỏi tập chứng cứ đúng chính sách |
| Bản v3 đến muộn ghi đè v4 vì nhận sau | Dùng thời gian nhận thay phiên bản do nguồn quản lý; đảo ngược kết luận học vụ | So đúng loại đối tượng, bản công bố và quan hệ thay thế; bản cũ không được làm lùi trạng thái |
| Sửa điểm là tự hủy đăng ký học tiếp hoặc quyết định tốt nghiệp | Tự mở rộng thẩm quyền từ nguồn điểm sang quyết định phụ thuộc | Tính lại điều kiện và mở hồ sơ rà soát; chỉ thực hiện biện pháp khi có chính sách và người có quyền xác nhận |
| Cổng báo đã hoàn tiền khi đăng ký chuyển sang hủy | Nhầm trạng thái học vụ với một giao dịch tài chính đã thực hiện | Hiển thị hai trạng thái riêng, dẫn hồ sơ điều chỉnh và chỉ xác nhận hoàn tất từ nguồn tài chính |
| Đóng chuỗi khi mới nhận ACK truyền dữ liệu | Đích có thể chưa áp dụng hoặc tác động học vụ còn mở; báo thành công quá sớm | Theo dõi đã nhận/áp dụng/xử lý tác động theo từng đích, giữ bằng chứng phiên bản và chủ đầu việc còn thiếu |

## Bài thực hành

### Bài 1. Hủy đăng ký và tranh suất cuối

Cơ sở giả định EDU-A có lớp LHP-CS102-02 thuộc kỳ HK2-2026, đủ 30/30 suất. Chính sách đăng ký DK-2026.2 của cơ sở áp dụng cho lớp này:

- Hủy trước hạn được giải phóng một suất.
- Danh sách chờ được ưu tiên trước đăng ký tự do.
- Người được mời từ danh sách chờ phải được kiểm tra lại tiên quyết và trùng lịch tại lúc cấp suất.
- Việc hoàn phí do phân hệ tài chính xử lý riêng.
- Quyền LMS được duy trì nếu người học còn ít nhất một lần đăng ký có hiệu lực cho lớp.

Diễn biến:

1. Lần đăng ký REG-017-CS102-01 của SV-017 được hủy hợp lệ.
2. Nguồn giải phóng một suất. SV-028 đứng đầu danh sách chờ nhưng vừa đăng ký một lớp khác gây trùng lịch.
3. SV-029 đồng thời gửi yêu cầu đăng ký tự do.
4. Sau đó SV-017 được phép đăng ký lại và có REG-017-CS102-02 hiệu lực, thông qua một lượt cấp suất hợp lệ khác.
5. LMS nhận bản tin hủy của lần 01 sau khi đã nhận thông tin lần 02. Bản tin hủy cũng bị gửi lại thêm một lần.

Hãy xác định:

- Có thể kết luận SV-029 được nhận ngay không?
- Những dữ kiện/chính sách nào còn cần để xử lý SV-028?
- LMS nên giữ hay bỏ quyền của SV-017?
- Nhận lại bản tin hủy có được tăng số suất trống lần nữa không?
- Cổng sinh viên có thể nói đã hoàn tiền ngay sau bước 1 không?

### Bài 2. Sửa điểm và bản cũ đến muộn

Dùng chương trình và chính sách ở mục 7. Ngoài những dữ kiện đã nêu, giả sử:

- SV-017 chỉ có một kết quả HP-CS101 đủ điều kiện xem xét, không có học lại hay tín chỉ tương đương khác.
- Đích xét điều kiện đã áp dụng v4 là 4,0.
- Sau đó đích nhận lại bản v3 là 5,5.
- Hồ sơ xét tốt nghiệp chưa được phê duyệt.
- Quy tắc xử lý đăng ký HP-CS102 đã chấp thuận khi tiên quyết bị sửa hồi tố chưa được cung cấp.
- Đích công nhận tín chỉ bên ngoài chưa phản hồi bản sửa.

Hãy nêu trạng thái đúng của điểm, tập chứng cứ đạt tiên quyết, việc cần làm với HP-CS102 và điều gì chưa thể tuyên bố hoàn tất.

### Bài 3. Thu hồi nguồn nhưng công nhận đích chưa có quyết định

Ca độc lập EDU-B: kết quả RES-B-11 của SV-B đã được nguồn xác nhận thu hồi bằng QD-TH-B v2 do gán sai người học. Đích C đã xác thực thông báo, đối chiếu đúng kết quả nguồn và có quyết định CN-C-09 từng dùng RES-B-11 để công nhận 3 tín chỉ đích. Chính sách C-CN-v1 quy định chỉ hội đồng C được quyết định thu hồi công nhận; chưa có kết luận của hội đồng. Không có dữ kiện về các tín chỉ khác, và chưa có văn bằng được phát hành trong ca này.

Yêu cầu: lập bảng ba hàng cho chứng cứ nguồn, CN-C-09 và tổng tích lũy; nêu trạng thái/kết luận nào đã biết và phần nào phải chờ thẩm quyền. Chỉ ra tối thiểu ba bằng chứng cần giữ và thông báo phù hợp cho người học. Không tự trừ 3 tín chỉ rồi tuyên bố hoàn tất.

### Bài 4. Thiết kế đối soát nhiều đích và thay đổi đến lặp

Ca độc lập EDU-D: QD-D-SD-07 đã công bố kết quả RES-D-07 v8 = 7,0 thay v7 = 6,0; cả hai đạt theo P-D-v3. Điểm tích lũy phải tính lại trên toàn bộ nguồn chính thức nhưng đề không cung cấp đủ dữ liệu để tính số mới. Hợp đồng D-SYNC-v1 yêu cầu hai đích bắt buộc là bảng điểm hiện tại T và hệ thống tích lũy G. Hoàn tất chuỗi khi T đã áp dụng và G đã áp dụng lẫn xác nhận xong tính lại. T đã báo áp dụng v8; G mới ACK nhận, chưa xác nhận áp dụng hoặc tính lại. Cùng changeId được gửi lại với eventId mới; sau đó T nhận một bản v7 cũ. Không có thay đổi về chương trình hoặc chính sách.

Yêu cầu: thiết kế phiếu theo dõi T/G ở thời điểm này và điều kiện đóng chuỗi; viết ba tiêu chí Given–When–Then phủ đóng sớm, lặp tác động và bản cũ. Nêu cách cập nhật khi G xác nhận áp dụng v8 nhưng tính lại thất bại; không gọi đây là lỗi điểm nguồn và không đổi điểm để kích hoạt gửi lại.

<details>
<summary>Đáp án gợi ý Bài 1–4</summary>

### Đáp án Bài 1

- Chưa thể kết luận SV-029 được nhận. Nguồn phải giải quyết ưu tiên danh sách chờ và cấp suất một cách nhất quán.
- SV-028 cần được kiểm tra theo chương trình áp dụng cho khóa, lịch hiện tại và chính sách xử lý người chờ không đủ điều kiện. Đề không quy định bỏ qua, giữ chờ hay cho đổi lịch, nên không được tự chọn thay cơ sở.
- LMS giữ quyền nếu REG-017-CS102-02 vẫn hiệu lực và các điều kiện quyền khác được đáp ứng; hủy lần 01 không hủy lần 02.
- Bản tin trùng không được giải phóng thêm suất hoặc tạo thêm nghiệp vụ hoàn phí.
- Cổng chỉ được nói đăng ký đã hủy; hoàn tiền là tình trạng riêng, chỉ báo hoàn tất khi có xác nhận tài chính.

### Đáp án Bài 2

- Điểm hiện hành vẫn là v4: 4,0, hợp lệ và không đạt. Bản v3 đến muộn không ghi đè.
- Theo giả định không có chứng cứ đạt nào khác, SV-017 không còn chứng cứ đạt HP-CS101 để đáp ứng tiên quyết được mô tả.
- Đăng ký HP-CS102 cần rà soát và cần quy định xử lý hồi tố. Không tự hủy khi thiếu quy định/thẩm quyền.
- Hồ sơ xét tốt nghiệp cần được tính lại theo chương trình, kiểm tra điều kiện và xử lý theo chính sách trước khi duyệt. Không suy ra rằng đã có quyết định thu hồi tốt nghiệp.
- Đích công nhận tín chỉ chưa phản hồi nên chưa thể báo hoàn tất liên thông đến đích đó. Ngay cả khi đã nhận bản sửa, quyết định công nhận phụ thuộc vẫn có thể đang chờ rà soát.

### Đáp án Bài 3

- **Chứng cứ nguồn:** RES-B-11 đã thu hồi theo QD-TH-B v2, không còn là chứng cứ hợp lệ trong phạm vi quyết định. Giữ bản cũ, trạng thái mới và quan hệ với quyết định, không biến giá trị thành 0 hoặc xóa khỏi lịch sử.
- **CN-C-09:** đang có hồ sơ rà soát tác động; chưa được ghi “đã thu hồi công nhận” chỉ từ việc nhận thông báo. Hội đồng C còn phải kết luận theo C-CN-v1; quyền này khác quyền thu hồi kết quả nguồn.
- **Tổng tích lũy:** chưa đủ căn cứ để chốt tổng mới. Đánh dấu quan hệ 3 tín chỉ cần rà soát và phạm vi bị ảnh hưởng, phân biệt số liệu được tính thử để phân tích với kết quả chính thức được phép sử dụng.
- Giữ xác thực nguồn/QD-TH-B v2, ánh xạ RES-B-11 → CN-C-09 và phiên bản C-CN-v1; thêm hồ sơ chuyển hội đồng, kết luận và thời điểm xử lý khi có. Thông báo “kết quả nguồn bị thu hồi, công nhận liên quan đang được cơ sở C rà soát”, không tuyên bố tín chỉ hoặc văn bằng đã bị thu hồi.

### Đáp án Bài 4

| Đích | Đã nhận | Đã áp dụng | Tác động / việc còn mở |
|---|---|---|---|
| T | Có theo phản hồi đã cho | v8 | Không để v7 làm lùi; giữ lịch sử v7/v8 |
| G | ACK nhận | Chưa có bằng chứng | Chưa chứng minh tính lại; giữ hồ sơ theo dõi và chủ xử lý |
| Chuỗi D-SYNC-v1 | Chưa hoàn tất | Không dùng ACK của G thay bằng chứng v8 | Đóng khi T áp dụng v8 và G áp dụng v8 + xác nhận xong tính lại |

Ba tiêu chí nghiệm thu mẫu:

1. **Given** T đã áp dụng v8 còn G mới ACK, **When** xem trạng thái tổng, **Then** chuỗi chưa hoàn tất, thể hiện rõ thiếu bằng chứng áp dụng/tính lại tại G.
2. **Given** QD-D-SD-07 và changeId đã được xử lý ở T, **When** nhận eventId mới cho cùng thay đổi/phiên bản, **Then** không tạo lần sửa nghiệp vụ hoặc tác động lặp; lưu phản hồi tham chiếu kết quả cũ. G vẫn phải hoàn tất phần chưa thực hiện, không bỏ công việc chỉ vì T đã xong.
3. **Given** T đang v8, **When** bản v7 đến, **Then** v8 = 7,0 vẫn hiện hành và lịch sử v7 không bị dùng thay thế.

Nếu G đã áp dụng v8 nhưng tính lại thất bại, cập nhật hai mốc riêng: áp dụng xong, tác động chưa hoàn tất. Sửa nguyên nhân của tính lại/nguồn dữ liệu phụ thuộc theo trách nhiệm rồi thử lại có kiểm soát; không sửa v8 hoặc tạo QD sửa điểm giả chỉ để gửi lại. Chưa có đủ dữ liệu nên không bịa tổng điểm mới.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao điểm 0 không thể dùng làm ký hiệu thay cho kết quả đã thu hồi?
2. Tại sao hủy một lần đăng ký cũ không đủ để quyết định mất quyền LMS của người học?
3. EventId và changeId giúp tránh hai dạng lặp khác nhau nào?
4. Khi đích đã có v4, bản v3 đến muộn cần được đối chiếu theo thông tin gì thay vì thời gian nhận?
5. Thu hồi kết quả nguồn có tự thu hồi mọi quyết định công nhận phụ thuộc không?
6. Khi nào có thể báo chuỗi tác động hoàn tất, và vì sao “đã nhận” chưa đủ?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Điểm 0 mô tả một giá trị đánh giá có thể vẫn hợp lệ; thu hồi thay đổi quyền sử dụng một kết quả trong phạm vi quyết định. Gộp chúng có thể làm phép tính chọn nhầm chứng cứ không được dùng và che lịch sử.
2. Quyền có thể còn dựa trên lần đăng ký lại hoặc quan hệ hợp lệ khác. Phải đối chiếu đúng mã lần rồi tính lại quyền theo chính sách, không chỉ chạy lệnh bỏ người khỏi lớp.
3. EventId nhận diện một bản tin bị gửi lại; changeId/quyết định kèm phiên bản nhận diện cùng thay đổi nghiệp vụ được đóng gói bằng nhiều bản tin. Cần cả hai để tránh lặp tác động.
4. So đúng định danh/loại đối tượng, phiên bản công bố và quan hệ thay thế trong hợp đồng. Thời gian nhận không chứng minh v3 có quyền thay v4; thiếu bản phụ thuộc thì đối soát theo hợp đồng.
5. Không. Đích xác thực nguồn, đánh dấu chứng cứ và mở rà soát đúng quan hệ; mỗi quyết định công nhận còn phụ thuộc thẩm quyền, chính sách và thủ tục của cơ sở đích.
6. Khi các đích và tác động bắt buộc trong phạm vi đã có đủ bằng chứng hoàn tất hoặc kết luận ngoại lệ được người có quyền chấp thuận. “Đã nhận” chỉ xác nhận bước tiếp nhận, chưa chứng minh trạng thái đã đổi hoặc tính lại đã xong.

</details>

## Checklist nghiệm thu / rà soát

- [ ] Hủy đúng một lần đăng ký, không ảnh hưởng lần đăng ký lại còn hiệu lực hoặc hủy cả lớp.
- [ ] Một suất cuối chỉ được cấp đúng một lần; bản tin trùng không sinh thêm suất hoặc nghiệp vụ hoàn phí.
- [ ] Người trong danh sách chờ được kiểm tra lại tiên quyết theo chương trình áp dụng và trùng lịch tại thời điểm cấp suất.
- [ ] Điểm sửa chỉ xuất hiện như kết quả chính thức sau đủ phê duyệt và công bố theo chính sách của nguồn.
- [ ] Hiệu lực kết quả và kết luận đạt/không đạt được lưu riêng; thu hồi không bị ánh xạ thành điểm 0.
- [ ] Học lại, thi lại, phúc khảo và công nhận tín chỉ có định danh và quan hệ phù hợp, không ghép mọi lần vào một bản ghi.
- [ ] Tính lại dùng đúng chương trình theo khóa và phiên bản chính sách, kể cả hồi tố hoặc khóa kỳ.
- [ ] Bản cũ hoặc bản gửi lại không đảo ngược bản mới, cộng trùng tín chỉ hoặc lặp tác động tài chính.
- [ ] Kết quả bị thu hồi không còn được dùng ngoài phạm vi cho phép; lịch sử và căn cứ vẫn truy vết được.
- [ ] Tài liệu đã phát hành, công nhận tín chỉ và quyết định tốt nghiệp đi qua thẩm quyền xử lý riêng.
- [ ] Theo từng đích, chỉ rõ đã nhận phiên bản nào, đã áp dụng gì và tác động nào còn chờ; phản hồi lặp không làm đóng chuỗi sớm.
- [ ] Thiếu chính sách, ánh xạ hoặc bằng chứng nguồn được giữ đúng phần chờ xác minh, có chủ xử lý và không phát tán dữ liệu nhạy cảm.

**Nguyên tắc kết thúc:** lan truyền một thay đổi học vụ là lan truyền một sự thật có căn cứ và các nghĩa vụ xử lý phát sinh. Không phải mọi đích đều có quyền quyết định như nguồn, và không phải mọi tác động đều có thể hoàn tất chỉ bằng cập nhật dữ liệu.

## Tài liệu tham khảo

Các nguồn sau hỗ trợ mô hình hóa trao đổi dữ liệu và dấu vết; không quy định thay chính sách đăng ký, điểm hay thu hồi tại một trường. OneRoster và Ed-Fi chủ yếu phục vụ bối cảnh K–12, nên khi dùng làm tham khảo cho giáo dục đại học Việt Nam phải đối chiếu và mô tả rõ ánh xạ, phiên bản hợp đồng và phần mở rộng; không tuyên bố ví dụ JSON trong bài là một thông điệp chuẩn đã được chứng nhận.

1. **1EdTech, OneRoster Version 1.2.** Tra các dịch vụ rostering/gradebook và mô hình trao đổi SIS–LMS để phân biệt ghi danh, kết quả và giao diện trao đổi; ý nghĩa trạng thái học vụ phải được thống nhất theo hợp đồng riêng. [Đặc tả chính thức](https://www.imsglobal.org/spec/oneroster/v1p2/).
2. **Ed-Fi Alliance, Student Academic Record Domain.** Tra ranh giới dữ liệu điểm, báo cáo và hồ sơ kết quả học tập để nhận diện phần nguồn, phần tổng hợp và các quan hệ khi sửa kết quả. [Tài liệu mô hình chính thức](https://docs.ed-fi.org/reference/data-exchange/data-standard/model-reference/student-academic-record-domain/).
3. **W3C, PROV-DM: The PROV Data Model.** Tra mô hình nguồn gốc, hoạt động, chủ thể chịu trách nhiệm và quan hệ phiên bản/hiệu lực để thiết kế dấu vết thay đổi, thay thế và kiểm chứng chuỗi phụ thuộc; chuẩn dữ liệu không trao quyền thu hồi một quyết định học vụ. [Khuyến nghị W3C](https://www.w3.org/TR/prov-dm/).
