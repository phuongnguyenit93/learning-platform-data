# Kiểm thử quy trình đầu cuối, ngoại lệ và quyền thực hiện

## 1. Mục tiêu của bài học

Một phiếu nhập được, một API trả thành công và một nút Duyệt hiển thị đúng chưa đủ chứng minh quy trình dùng được. Phiếu có thể bị tạo sai cấp, người không phụ trách vẫn duyệt được qua một kênh khác, hồ sơ bổ sung bị nhân đôi hoặc báo cáo lấy mốc sai. UAT cần xem người dùng có thực hiện được công việc nghiệp vụ trong điều kiện và quyền đã được xác nhận hay không.

Bài này kết hợp ba câu hỏi: **luồng công việc có đạt kết quả đầu cuối không, ngoại lệ có giữ quy tắc không và ai được thực hiện hành động nào trên đối tượng/trạng thái nào**. Một đường thuận lợi đạt không thay bằng chứng cho hai câu hỏi còn lại.

Sau bài này, người học có thể:

- Chọn ranh giới đầu–cuối và tiêu chí kết quả có nguồn cho một hành trình nghiệp vụ.
- Chuyển quy trình/quy tắc thành kịch bản thuận lợi, ngoại lệ và ca quyền cho phép/từ chối.
- Lập ma trận vai trò–hành động–đối tượng–trạng thái, phân biệt quyền nghiệp vụ với quyền quản trị kỹ thuật.
- Kiểm tra qua giao diện và nơi thực thi, không lấy việc ẩn nút hoặc mã API làm kết luận duy nhất.
- Giữ định danh, dữ kiện/bản, lịch sử và tác động khi bổ sung, gửi lại hoặc đổi trạng thái.
- Nộp actual/bằng chứng theo từng lần chạy, báo rõ phần chưa kiểm chứng và điều kiện chuyển tiếp.
- Đo chờ/sai cấp với định nghĩa rõ và vận dụng các ca độc lập của module.

Tên hệ thống, tài khoản, trạng thái, dữ liệu/mốc và cách chia trách nhiệm bổ sung trong bài đều là **giả lập hoặc đề xuất**, không phải chính sách có sẵn của một tổ chức. Các dữ kiện/quy tắc nguồn được nêu ngay tại ca tương ứng. Bài không chạy giao dịch, đổi quyền hoặc gửi thông báo thật.

## 2. Đầu cuối là kết quả công việc, không chỉ đi hết các màn hình

### 2.1. Chốt phạm vi trước khi thiết kế ca

Một hành trình có thể bắt đầu khi người gửi tạo phiếu và kết thúc khi tác vụ được định tuyến đúng cấp. Hành trình khác có thể đi tiếp tới quyết định duyệt, ghi nhận kết quả, thông báo và báo cáo. Cả hai đều có thể có ích nếu ghi rõ ranh giới; không kết luận phần ngoài ranh giới đã đạt.

| Nội dung cần chốt | Ví dụ giả lập |
|---|---|
| Mục tiêu người dùng | nộp phiếu để được xử lý đúng điều kiện/cấp |
| Điểm đầu | người gửi đã có quyền tạo và dữ liệu đầu vào cần kiểm tra |
| Điểm cuối | kết quả tiếp nhận rõ, hoặc tác vụ/ quyết định đã được xác nhận trong phạm vi |
| Bên tham gia | người gửi, nguồn chứng từ, hệ thống phiếu, hệ thống tác vụ, người duyệt |
| Phần ngoài phạm vi | thanh toán/chi tiền nếu chưa được đưa vào hành trình |
| Nguồn expected | quy tắc, mô hình, hợp đồng, ma trận quyền và phiên bản đã xác nhận |
| Nơi quan sát | hồ sơ/tác vụ thực, quyết định, lịch sử, nguồn báo cáo và thông tin hiển thị |
| Phụ thuộc | nguồn thật hay mock, hệ thống nào chưa thử trực tiếp |

“Đã duyệt phiếu” không tự là “đã thanh toán”. “Đã tạo tác vụ” không tự là “đã duyệt”. “Người dùng bấm thành công” không tự là “hệ thống đích đã ghi kết quả”. Phải định nghĩa thành công của từng bước và của hành trình.

### 2.2. UAT phối hợp với các kiểm tra khác

Người dùng nghiệp vụ giúp đánh giá công việc, dữ liệu và ngoại lệ đúng thực tế sử dụng; BA làm rõ nguồn/tiêu chí/liên kết; QA và đội kỹ thuật hỗ trợ thiết kế ca, môi trường, cách quan sát và lỗi tích hợp/quyền. Người có trách nhiệm nghiệp vụ xác nhận phần thuộc quyền, không mặc định BA tự nghiệm thu mọi thứ.

ISTQB mô tả acceptance testing như hoạt động có sự phối hợp giữa chủ sản phẩm/BA và người kiểm thử, gồm tiêu chí, quy trình/quy tắc và kiểm tra phù hợp nhu cầu. Tham khảo [ISTQB Acceptance Testing](https://istqb.org/certifications/certified-tester-acceptance-testing/). Bài áp dụng tinh thần phối hợp đó, không biến người dùng UAT thành người phải tự thực hiện mọi phép thử kỹ thuật.

Một kiểm tra quyền qua API do đội có khả năng thực hiện trong môi trường được giao có thể bổ sung bằng chứng cho UAT. Một mock trả FULL có thể giúp thử màn hình nhưng chưa chứng minh nguồn thật cung cấp nghĩa FULL. Giữ kết luận đúng tầng đã thử, không gọi một demo có trợ giúp là toàn quy trình đã sẵn sàng.

## 3. Ca trung tâm và nguồn quy tắc

### 3.1. Những điều được cho và thứ tự bắt buộc

Quy tắc nguồn của bài:

1. Trước tiên, số tiền phải là **số nguyên dương**, đơn vị đồng.
2. Tiền hợp lệ nhưng phiếu thiếu chứng từ: **trả bổ sung trước khi chọn cấp duyệt**.
3. Tiền hợp lệ và đủ chứng từ: dưới 20000000 đồng trưởng bộ phận duyệt; từ 20000000 đồng giám đốc duyệt.
4. Cần đo thời gian chờ và tỷ lệ sai cấp; mốc/tập đo cụ thể cần làm rõ.

FULL trong ví dụ là **đã được xác minh đủ chứng từ cho đúng bộ dữ kiện/phiên bản**, không chỉ đã tải tệp. MISSING là thiếu đã xác nhận. UNKNOWN hoặc nguồn lỗi/chưa trả kết quả không tự là FULL/MISSING. Hướng chờ xác minh cho UNKNOWN là **đề xuất cần xác nhận**, không phải một cấp duyệt mới do bài cho sẵn.

| Dữ kiện | Expected có căn cứ |
|---|---|
| tiền không là số nguyên dương | xử lý lỗi tiền trước, chưa chọn cấp |
| tiền hợp lệ, MISSING | trả bổ sung trước chọn cấp |
| tiền hợp lệ dưới 20000000, FULL | trưởng bộ phận |
| tiền hợp lệ từ 20000000, FULL | giám đốc |
| tiền hợp lệ, chưa xác định đủ | chưa đủ căn cứ chọn cấp; theo cơ chế xác minh đã chốt |

Đúng 20000000 thuộc giám đốc. Không làm tròn để đổi nhánh. Với 0 đồng đồng thời thiếu chứng từ, lỗi tiền được xử lý trước; không dùng nhánh thiếu chứng từ để bỏ qua kiểm tra tiền. Kiểm tra phía giao diện không thay trách nhiệm kiểm tra ở nơi tiếp nhận/thực thi.

### 3.2. Các chính sách chưa được nguồn cho

Đề chưa xác định ai được xem hồ sơ phòng khác, ai xác minh chứng từ, có cấm tự duyệt không, giám đốc có quyền thay trưởng bộ phận với phiếu dưới ngưỡng không, ai được sửa khi đang chờ, cách ủy quyền, quyền quản trị hay hiệu lực thay đổi vai trò. Những câu hỏi này cần nguồn/đúng người quyết định trước khi thành expected nghiệm thu.

Trong bài, ma trận quyền đề xuất sẽ giới hạn theo người gửi, phòng và tác vụ được phân. Nó giúp thực hành nhưng **không được trình bày như chính sách thật đã được giao**. Nếu tổ chức chọn chính sách khác, điều chỉnh ma trận/ca nhất quán; không thay ngưỡng hoặc thứ tự tiền/chứng từ đã được cho.

Trưởng bộ phận/giám đốc là cấp duyệt nghiệp vụ trong ca. Danh xưng quản trị viên không mặc nhiên cho quyền duyệt mọi phiếu. Quyền cấu hình tài khoản, xem log, xác minh chứng từ, quyết định nghiệp vụ và phát lại tác vụ phải phân biệt. Được tham gia UAT hoặc xem bằng chứng cũng không tự có quyền thao tác trên mọi hồ sơ.

### 3.3. Mô hình luồng đề xuất để tìm đường kiểm thử

```mermaid
flowchart TD
    A[Người gửi nộp phiếu] --> B{Tiền là số nguyên dương?}
    B -->|Không| C[Báo sửa tiền, chưa chọn cấp]
    B -->|Có| D[Xác minh chứng từ cho đúng bộ và bản]
    D --> E{Kết quả xác minh}
    E -->|MISSING| F[Trả bổ sung, chưa chọn cấp]
    E -->|UNKNOWN| G[Chờ xác minh theo cơ chế được chốt]
    E -->|FULL| H{Tiền dưới 20000000?}
    H -->|Có| I[Tác vụ trưởng bộ phận]
    H -->|Không| J[Tác vụ giám đốc]
    I --> K[Người có quyền xử lý tác vụ]
    J --> K
    K --> L[Ghi quyết định và lịch sử theo chính sách]
    F --> M[Người gửi bổ sung gắn hồ sơ và lần mới]
    M --> B
```

Sơ đồ diễn đạt logic kiểm thử, chưa xác nhận hệ thống thật có các trạng thái/cơ chế này. Nhánh K/L là phạm vi mở rộng **đề xuất** để kiểm tra quyền và kết quả quyết định. Điều kiện chấp thuận/từ chối, trả về hoặc ủy quyền ở bước đó chưa được nguồn định nghĩa; muốn kiểm thử cụ thể phải chốt chính sách tương ứng.

Gửi bổ sung quay lại đánh giá tiền → chứng từ → cấp với dữ kiện mới, giữ lịch sử. Không tạo tác vụ ở hai nhánh cấp trước khi biết FULL. Không dùng xử lý song song để bỏ phụ thuộc này.

## 4. Lập ma trận quyền có điều kiện

### 4.1. Một ô “vai trò được duyệt” chưa đủ

Một quyết định quyền có thể cần các chiều:

```text
Chủ thể + hành động + đối tượng + trạng thái + quan hệ/phạm vi
+ điều kiện dữ liệu/quyền có hiệu lực tại lúc thực hiện
```

Ví dụ giả lập: tài khoản TBP-A được giao vai trò trưởng bộ phận A, chỉ xử lý tác vụ trưởng bộ phận của phòng A đang chờ nó và đủ điều kiện. Tài khoản khác cùng vai trò phòng B không tự được xử lý hồ sơ A. Một vai trò có quyền ở trạng thái Chờ không tự có quyền sửa quyết định đã Kết thúc.

OWASP hướng dẫn kiểm tra quyền theo chức năng/tài nguyên và xét truy cập theo chiều ngang/chiều dọc. Tham khảo [OWASP WSTG về kiểm tra vượt quyền](https://wstg.owasp.org/v4.2/4-Web_Application_Security_Testing/05-Authorization_Testing/02-Testing_for_Bypassing_Authorization_Schema/). Trong UAT của bài, điều này được chuyển thành ca đúng/sai vai trò, đúng/sai hồ sơ, đúng/sai trạng thái trong phạm vi kiểm thử được giao.

### 4.2. Ma trận mẫu phải được xác nhận trước khi làm expected

Giả định **đề xuất**: NS-A là người gửi phòng A, NS-B là người gửi khác; XV là người xác minh được giao; TBP-A/TBP-B là trưởng phòng tương ứng; GD là giám đốc được giao; OPS là hỗ trợ vận hành. Chính sách mẫu giới hạn việc duyệt theo đúng cấp và tác vụ/phạm vi, không tự thêm quyền duyệt thay.

| Chủ thể đề xuất | Hành động | Đối tượng/trạng thái | Expected theo chính sách mẫu |
|---|---|---|---|
| NS-A | tạo/nộp | hồ sơ của mình trong trạng thái cho phép nộp | cho phép tiếp nhận, vẫn kiểm tra tiền/chứng từ |
| NS-A | bổ sung | hồ sơ của mình đã trả bổ sung | cho phép theo lần/bản, đánh giá lại điều kiện |
| NS-B | sửa/nộp thay | hồ sơ NS-A, chưa có quyền được giao | từ chối theo chính sách mẫu, không đổi hồ sơ/tác vụ |
| XV | xác nhận chứng từ | phần việc/bộ dữ kiện được giao, trạng thái phù hợp | cho phép theo nguồn/cơ chế đã xác nhận |
| NS-A | tự gán FULL | không có quyền xác minh tương ứng | không dùng cờ do người gửi tự đặt để bỏ kiểm tra |
| TBP-A | quyết định duyệt | tác vụ cấp trưởng bộ phận thuộc phạm vi A, đang chờ, đủ điều kiện | cho phép theo chính sách quyết định đã chốt |
| TBP-B | quyết định duyệt | tác vụ A ngoài phạm vi | từ chối theo chính sách mẫu |
| TBP-A | quyết định duyệt | phiếu từ 20000000/FULL thuộc cấp giám đốc | từ chối cấp không phù hợp, không ghi quyết định |
| GD | quyết định duyệt | tác vụ giám đốc được giao, đang chờ, đủ điều kiện | cho phép theo chính sách quyết định đã chốt |
| GD | duyệt thay dưới 20000000 | tác vụ trưởng bộ phận, không có chính sách thay được xác nhận | chưa tự kết luận được phép chỉ vì cấp cao hơn; cần nguồn |
| OPS | tra cứu/đối soát | phần hỗ trợ được giao | theo quyền tra cứu, không tự có quyền sửa/duyệt/replay |
| Bất kỳ tài khoản | ghi quyết định lần nữa | tác vụ đã kết thúc | không tạo quyết định/tác động mới trái hợp đồng; hành vi cụ thể cần chốt |

“Cho phép” trong bảng nghĩa chủ thể có thể thực hiện khi **mọi điều kiện liên quan cùng đạt**, không phải bỏ kiểm tra dữ liệu hoặc trạng thái. “Từ chối” cần chứng minh không có tác động trái quyền, không chỉ một thông báo UI. Các ô chưa có chính sách phải ở trạng thái cần làm rõ, không tự lấy actual của sản phẩm làm chuẩn.

Nếu cần tự duyệt, phân tách nhiệm vụ, ủy quyền hoặc thay thế, bổ sung quan hệ, hiệu lực và điều kiện rõ. Người được ủy quyền phải được kiểm tra trong phạm vi/mốc được giao; không mặc định nút chuyển người xử lý cấp cho người nhận mọi quyền. Việc thêm chính sách phải có nguồn và quyền quyết định phù hợp.

### 4.3. Cặp ca cho phép và từ chối

Với một hành động quan trọng, chọn cặp chỉ thay một yếu tố có ý nghĩa, chẳng hạn cùng tác vụ A/đang chờ nhưng lần lượt dùng TBP-A và TBP-B; hoặc cùng TBP-A nhưng tác vụ thuộc cấp giám đốc. Điều này giúp biết đang kiểm tra quyền nào, thay vì đổi cả tiền, vai trò và trạng thái cùng lúc rồi không xác định được lý do từ chối.

Sau cặp rõ nguyên nhân, thêm ca kết hợp cần thiết như tiền sai và thiếu chứng từ để kiểm tra ưu tiên, hoặc dữ kiện đổi sau mở màn hình để kiểm tra phiên bản. Không cần chạy mọi tổ hợp lý thuyết nếu không liên quan, nhưng phải biết các chiều quan trọng chưa được bao phủ.

Cùng vai trò khác phạm vi là ca quyền ngang; vai trò thấp cố làm việc của cấp khác là ca quyền dọc. Cả hai cần được đánh giá theo ma trận đã xác nhận. Quyền đọc, tải chứng từ, sửa, duyệt và tra cứu log là hành động khác nhau; không chỉ kiểm tra Duyệt rồi kết luận mọi quyền đều đúng.

## 5. Chuẩn bị dữ liệu, tài khoản và điểm quan sát

### 5.1. Bộ dữ liệu có mục đích

Bộ sau **giả lập và độc lập** với các ca hoàn tiền/CRM/nhà cung cấp/API:

| Mã ca | Tiền | Chứng từ | Expected bước tiếp nhận/định tuyến |
|---|---:|---|---|
| D0 | 0 | MISSING | xử lý tiền không hợp lệ trước; chưa chọn cấp |
| D1 | 1.5 | FULL | không là số nguyên dương đồng; chưa chọn cấp |
| D2 | 12000000 | MISSING | trả bổ sung trước cấp |
| D3 | 19999999 | FULL | trưởng bộ phận |
| D4 | 20000000 | FULL | giám đốc |
| D5 | 20000001 | FULL | giám đốc |
| D6 | 12000000 | UNKNOWN, đã tải tệp | chưa có căn cứ FULL; theo cơ chế xác minh được xác nhận |

Thêm ca tiền âm, không đọc được, tràn miền biểu diễn hoặc đơn vị sai khi phù hợp hợp đồng. Không làm tròn/ép dữ liệu sai để nghiệm thu. Nếu đầu vào số thập phân không tới được backend qua UI, vẫn cần xác minh nơi chịu trách nhiệm kiểm tra dữ liệu theo các kênh trong phạm vi, do người có khả năng thực hiện ca tương ứng.

FULL cần bằng chứng nguồn/mô phỏng được ghi rõ. Nếu tất cả ca dùng một mock trả FULL, chưa thử đường MISSING/UNKNOWN hoặc nguồn thật; báo giới hạn, không đổi dữ liệu đề để mọi ca đi thuận lợi.

### 5.2. Tài khoản phải phản ánh đúng quyền

Tạo bộ tài khoản thử theo ma trận đã được xác nhận, không dùng chung tài khoản quản trị để đi hết luồng. Cần biết vai trò, phòng/phạm vi, quan hệ với hồ sơ, hiệu lực và quyền được giao tại thời điểm thử. Người dùng nhiều vai trò cần ca riêng nếu sản phẩm cho phép; không suy từ tên tài khoản.

Một lần chạy nên nối được chủ thể thực hiện với mỗi hành động. Nếu hỗ trợ thao tác thay trong buổi thử, ghi rõ ai làm gì, quyền nào và mức trợ giúp. Đừng dùng quyền cao để “đẩy qua” bước vướng rồi báo người dùng thường tự hoàn thành.

Môi trường/dữ liệu phải phù hợp phạm vi đã được giao. Nếu cần thao tác tạo tác động thật mà chưa có trong phạm vi, hoàn thiện ca/mẫu/bằng chứng chuẩn bị trước và giải quyết đúng quyền; bài học không tự cho phép đổi quyền hay thử trên sản xuất. Với dữ liệu cô lập và thao tác được giao, không thêm cổng hỏi lại cho từng ca chỉ vì tên ca là ngoại lệ.

### 5.3. Điểm quan sát không chỉ nằm ở giao diện

| Điểm | Điều cần quan sát |
|---|---|
| Dữ kiện nguồn | tiền/bộ chứng từ/bản, kết quả xác minh và mốc hiệu lực |
| Hồ sơ | trạng thái, chủ thể, lần nộp/bổ sung và lịch sử |
| Định tuyến | cấp dự kiến và cấp thực lần đầu, tác vụ, bản quy tắc |
| Quyền | chủ thể/quyền/phạm vi có hiệu lực, hành động và kết quả từ chối/cho phép |
| Tác động | tác vụ/quyết định/giao dịch thực, không chỉ phản hồi API |
| Giao diện | thông tin phù hợp trạng thái thật và hành động người dùng được phép |
| Đo lường | mốc hàng đợi/bắt đầu, cấp đầu và phần dữ liệu thiếu |

Các khóa đề xuất gồm caseId, submissionVersion, intentId, taskId và mã lần gọi. caseId nối đối tượng; phiên bản nối đúng dữ kiện; intentId nối cùng thao tác gửi lại theo hợp đồng; taskId là tác động ở đích. Không dùng số tiền làm khóa ý định. Một mã trace giúp tìm log nhưng không tự ngăn trùng.

## 6. Kịch bản xuyên suốt có bổ sung và bàn giao người xử lý

### 6.1. Đường kiểm thử đề xuất

Giả lập P-A của NS-A/phòng A có 12000000 đồng. Phương án quyền đã xác nhận cho phép NS-A bổ sung hồ sơ mình được trả, XV xác minh đúng phần được giao và TBP-A xử lý tác vụ trưởng bộ phận A đang chờ. Chính sách quyết định mẫu cho phép ghi Chấp thuận/Từ chối ở tác vụ phù hợp; đây là **thiết kế bổ sung cho ví dụ**, không phải tiêu chí nghiệp vụ chi tiết do nguồn bài cung cấp.

| Bước | Người/bên thực hiện | Input/điều kiện | Expected và điểm kiểm tra |
|---|---|---|---|
| 1 | NS-A | nộp P-A, tiền 12000000, MISSING đã xác nhận | tiền hợp lệ; trả bổ sung trước cấp; không có tác vụ duyệt |
| 2 | NS-A | xem lý do, bổ sung bộ dữ kiện ở lần mới liên kết P-A | giữ bản cũ/mới và chủ thể; không nhân thành hồ sơ không liên quan |
| 3 | hệ thống/XV theo cơ chế | kiểm tra lại tiền, xác minh đủ cho đúng bộ/bản mới | FULL có nguồn; chưa dùng kết quả của bộ cũ cho bộ mới nếu không còn giá trị |
| 4 | hệ thống | P-A đủ điều kiện, 12000000 | tác vụ T-A tại trưởng bộ phận A theo chính sách phạm vi; ghi cấp đầu/mốc hàng đợi |
| 5 | TBP-A | mở tác vụ được giao đang chờ | thấy đúng dữ kiện/bản và hành động trong quyền; ghi mốc bắt đầu theo định nghĩa |
| 6 | TBP-A | quyết định mẫu Chấp thuận theo chính sách đã chốt | ghi đúng quyết định, chủ thể, dữ kiện/bản, trạng thái và lịch sử |
| 7 | NS-A/đối soát | xem lại kết quả và lịch sử theo quyền | thấy đúng kết quả, chưa tự báo đã chi tiền; các bên/tác vụ liên kết khớp |

Bảng là expected/kế hoạch, chưa chạy. Không gõ actual giống expected rồi báo đạt. Trạng thái ở từng bước cần kiểm chứng tại nguồn chịu trách nhiệm, nhất là “không có tác vụ” ở bước 1 và quyết định thực ở bước 6.

Một lần UAT không nhất thiết thực hiện đủ mọi nhánh của cùng P-A. Sau kịch bản xuyên suốt, dùng các ca độc lập có trạng thái đầu phù hợp để kiểm tra ngưỡng, sai quyền và ngoại lệ. Khi dùng dữ liệu được dựng sẵn để kiểm tra bước cuối, ghi đó là điều kiện đầu được thiết lập, chưa chứng minh các bước trước đã chạy.

### 6.2. Điểm dừng sai quyền trong cùng hành trình

Dùng bản sao/kịch bản thử phù hợp để không làm thay đổi dữ liệu của đường chính ngoài ý muốn:

- Ở trạng thái trả bổ sung, NS-B thử sửa P-A không thuộc mình theo chính sách mẫu: từ chối và không đổi dữ kiện/tác vụ. Sau đó NS-A vẫn bổ sung được hợp lệ.
- Ở trạng thái chờ TBP-A, TBP-B thử hành động ngoài phạm vi: không có quyết định hay chuyển trạng thái trái quyền. TBP-A thực hiện hợp lệ vẫn được.
- Với D4/tác vụ giám đốc, TBP-A thử duyệt: không được ghi quyết định của cấp không phù hợp, kể cả dùng đường gọi trực tiếp trong ca được giao.
- Sau kết thúc, thử lại thao tác quyết định cũ theo hợp đồng: không tạo quyết định/tác động mới trái chính sách; nếu trả lại kết quả cũ phải nối đúng thao tác, không giả thành quyết định mới.

Ca từ chối cần có input dữ liệu khác hợp lệ để biết bị chặn do quyền. Nếu tiền đồng thời sai, hệ thống có thể chặn vì tiền mà phép thử chưa đi tới kiểm tra quyền; chưa chứng minh ma trận quyền đã thực thi.

### 6.3. Dữ kiện thay đổi sau khi màn hình đã mở

Biến thể giả lập: một tác vụ trưởng bộ phận được mở khi phiếu là 19000000/FULL, sau đó dữ kiện được sửa hợp lệ thành 20000000 trước khi người dùng gửi quyết định. Điều kiện cho phép sửa, ai sửa và chuyển tiếp tác vụ phải được xác nhận trước.

Không để quyết định theo dữ kiện cũ được áp dụng âm thầm lên bản mới chỉ vì nút vẫn hiện. Cần kiểm tra phiên bản/trạng thái/dữ kiện có hiệu lực tại lúc thực hiện; cơ chế có thể là phát hiện bản cũ và yêu cầu nạp lại, hoặc một quy trình đánh giá lại/tạo tác vụ theo quyết định chuyển tiếp. Đây là lựa chọn thiết kế phải chốt, không tự là tính năng có sẵn.

Kết quả sau đánh giá lại phải giữ nguồn ngưỡng 20000000 thuộc giám đốc. Giữ lịch sử dữ kiện, tác vụ cũ và cách kết thúc/chuyển nó, không có hai quyết định hiệu lực trái nhau. Đổi cấp do dữ kiện mới đúng khác sửa cấp đầu đã sai trên cùng dữ kiện; báo cáo cần phân biệt.

Biến thể quyền tương tự: vai trò/phạm vi hết hiệu lực sau khi người dùng mở màn hình. Nếu chính sách yêu cầu không được thực hiện kể từ mốc thu hồi, một màn hình/phiên cũ không được tự bỏ qua. Cần chốt hiệu lực và quan sát nơi thực thi; không tự giả định hệ thống phải có cùng cơ chế token/refresh cụ thể.

## 7. Ngoại lệ: giữ đúng kết quả và trách nhiệm

### 7.1. Ma trận ngoại lệ có ý nghĩa nghiệp vụ

| Ngoại lệ giả lập | Điều cần giữ | Câu hỏi/hành động tiếp theo |
|---|---|---|
| tiền sai và thiếu chứng từ | xử lý tiền trước, chưa cấp | cách sửa lỗi tiền, giữ dữ liệu nào theo hợp đồng |
| tiền hợp lệ/MISSING | trả bổ sung trước cấp | ai nhận bổ sung, trạng thái/lần đánh giá mới |
| nguồn chứng từ lỗi/chưa biết | không mặc định FULL hoặc MISSING | cơ chế chờ/xác minh, người nhận và điều kiện tiếp tục |
| gửi lại sau mất phản hồi | bên gọi chưa biết không đồng nghĩa đích chưa làm | tra/gửi lại cùng ý định theo hợp đồng không thêm tác động |
| tác vụ đã ghi nhưng UI chưa cập nhật | tác vụ thực có thể đã tồn tại | đối chiếu nguồn/độ mới; không tự tạo tác vụ mới |
| người không có quyền gửi hành động | không đọc/ghi/tác động ngoài chính sách | phản hồi và log phù hợp; không đổi hồ sơ do lời gọi bị từ chối |
| tác vụ đã kết thúc nhưng nút cũ còn hiện | kết quả không bị ghi đè trái hợp đồng | kiểm tra lại trạng thái/phiên bản ở nơi thực thi |
| hai người gửi quyết định đồng thời | chỉ kết quả hợp lệ theo cơ chế quyết định | xác định quyết định nào hiệu lực, không hai tác động ngoài chính sách |
| thông báo lỗi sau quyết định đã ghi | quyết định thật không tự trở thành chưa có | xử lý riêng bước thông báo và trạng thái hiểu biết |
| người xử lý không còn nhận việc | không tự cấp quyền cho người bất kỳ | cơ chế bàn giao/ủy quyền được xác nhận, giữ trách nhiệm |

Không phải mọi ngoại lệ đều là bug. Dữ liệu chưa đủ có thể đúng là phải bổ sung; chủ thể không có quyền bị từ chối có thể là kết quả đạt của ca âm. Ngược lại, một nhãn “ngoại lệ đã xử lý” không đủ nếu vẫn chọn sai cấp hoặc tạo thêm tác động.

### 7.2. Gửi lại phải phân biệt lần nhận với tác động

Một thao tác có thể có nhiều lần gọi/nhận nhưng chỉ một ý định và một tác động hợp lệ. Cần hợp đồng định danh/nội dung/hiệu lực, cùng khóa khác payload, trường hợp đang xử lý, đồng thời, bản tới muộn và tra cứu chưa chắc. Phải kiểm chứng tới nơi tạo tác vụ/quyết định, không chỉ nơi cất mã.

Trong ca mất phản hồi, nếu đích đã ghi tác vụ T-A còn bên gọi chưa biết, expected là tra/nối kết quả hoặc gửi lại an toàn theo hợp đồng đã chốt; không tự sinh ý định mới để tạo T-B. Nếu nguồn chưa trả lời chắc, giữ chưa biết và nơi nhận đối soát. Tra chưa thấy không tự là kết luận chắc chưa có tác động khi hợp đồng không bảo đảm điều đó.

Một self-message kiểm tra trùng rồi tạo chưa chứng minh an toàn khi hai bản đồng thời đều kiểm tra trước khi bên kia ghi. Đội kỹ thuật cần xác nhận cơ chế nhất quán; UAT/kiểm thử liên quan quan sát số tác vụ/định danh/trạng thái thật. Khóa nút UI chỉ giúp một tương tác, không thay chống lặp phía thực thi.

### 7.3. Ca từ chối cần chứng minh không có tác động

Trong môi trường và kênh được giao, người kiểm thử có thể gọi đúng thao tác với tài khoản không có quyền, đổi sang mã hồ sơ không thuộc phạm vi hoặc dùng yêu cầu được tạo trước khi trạng thái/quyền đổi. Đây là kiểm tra giới hạn của sản phẩm trong phạm vi đã xác nhận, không phải yêu cầu thử hệ thống bên ngoài.

Expected phải gồm cả phản hồi thích hợp theo hợp đồng và **không có kết quả trái quyền**: dữ kiện/quyết định/tác vụ/giao dịch không bị đổi ngoài cho phép; dữ liệu không được đọc ngoài phạm vi; không có tác động phụ không được chấp nhận. Log từ chối có thể được ghi để truy vết theo chính sách; “không có tác động” không có nghĩa cấm mọi log kỹ thuật.

Một mã 403/404 hoặc thông báo Không có quyền chưa tự chứng minh không ghi ở nền; một mã 200 cũng chưa tự chứng minh đã thực hiện nếu body là kết quả từ chối theo hợp đồng. Đọc hợp đồng và quan sát nguồn thực. Nếu API hứa từ chối mà thực tế vẫn ghi quyết định, ghi lỗi, không hạ expected để hợp sản phẩm.

Kiểm tra hành động thật cần tài khoản/phạm vi và dữ liệu phù hợp. Không đưa token/khóa bí mật vào bằng chứng chia sẻ; chỉ cần danh tính vai trò/phạm vi và liên kết đã được phép. Không dùng tài khoản admin thay người thường rồi kết luận người thường bị chặn hoặc được phép đúng.

## 8. Ghi actual, lỗi và phạm vi đã kiểm chứng

### 8.1. Một ca đủ để người khác kiểm tra lại

Mẫu **đề xuất**:

```text
Mã ca/lần chạy:
Nhu cầu/yêu cầu/quy tắc/quyền và phiên bản:
Bản ứng dụng/cấu hình/môi trường, phụ thuộc thật/mô phỏng:
Chủ thể: vai trò, phạm vi, hiệu lực; đối tượng và quan hệ:
Trạng thái/dữ kiện/bản đầu; điều kiện thiết lập trước:
Bước thực hiện và mốc liên quan:
Expected độc lập từ nguồn:
Actual UI, API và trạng thái/tác động ở nguồn:
Khóa hồ sơ, lần nộp, ý định, tác vụ và bằng chứng liên kết:
Kết quả: khớp/không khớp/chưa chạy/bị chặn/chưa đủ bằng chứng:
Giới hạn, issue và người nhận phần việc tiếp:
```

Tên trạng thái kết quả thử tùy công cụ nhưng nghĩa phải rõ. “Bị chặn vì môi trường chưa có tài khoản” không là ca quyền đã đạt; “đã soạn” không là “đã chạy”. Một ca từ chối đúng chính sách là đạt, còn phép thử không thể tới điểm cần quan sát là chưa đủ kết luận.

Expected và actual phải độc lập. Nếu ca 20000000/FULL có expected trưởng bộ phận và actual như vậy, báo PASS không chứng minh đúng nghiệp vụ. Sửa bản ca theo nguồn giám đốc, giữ lần chạy cũ cùng lý do chuẩn sai, xử lý thực thi và chạy lại phần liên quan. Không thay actual cũ hoặc đổi ngưỡng nguồn.

### 8.2. Báo lỗi theo tác động công việc

Ví dụ issue **giả lập**: tài khoản TBP-B ngoài phạm vi A theo chính sách mẫu gửi quyết định cho T-A đang chờ; UI báo từ chối nhưng nguồn đã ghi quyết định của TBP-B. Expected không có quyết định trái quyền; actual có mã quyết định và lịch sử. Đây là lỗi thực thi quyền, không phải chỉ sai thông báo.

Ghi đủ input/chủ thể/phạm vi/bản, bước, kết quả nguồn, phần ảnh hưởng đã biết và giới hạn; không tự suy mọi phiếu thật đều bị ảnh hưởng từ một ca giả lập. Phân biệt lỗi mã, cấu hình quyền, nguồn/expected chưa rõ, lỗi dữ liệu hoặc cách dựng môi trường trước khi chốt nguyên nhân.

Sau sửa, chạy lại đúng ca đã để lọt, cặp ca hợp lệ liên quan và phần ảnh hưởng có lý do. Không cần lặp toàn bộ những kiểm tra không bị tác động, cũng không chỉ nhìn issue đóng mà bỏ kết quả thử. Sửa quyền phải kiểm tra người đúng vẫn thực hiện được, không chỉ chặn tất cả cho hết lỗi.

Giữ bản/run lỗi và run mới. Nếu tác động sai thật đã phát sinh, sửa phần mềm không tự thu hồi quyết định/tác vụ/tiền; cần đối soát/khắc phục trong quyền theo trạng thái thực. Không xóa lịch sử để số liệu sai cấp hoặc sai quyền thành 0.

## 9. Kiểm tra dữ liệu đo chờ và sai cấp

### 9.1. Mốc nghiệp vụ phải cùng nghĩa

Các định nghĩa sau là **đề xuất**, cần chủ sở hữu xác nhận:

```text
Chờ tại cấp đã kết thúc = bắt đầu xử lý − vào hàng đợi cấp duyệt
Tuổi mở tại báo cáo = mốc báo cáo − vào hàng đợi, khi xác nhận còn chờ
Sai cấp lần đầu = phiếu đủ điều kiện chọn sai cấp ngay lần đầu
                 / phiếu đủ điều kiện đã định tuyến lần đầu × 100%
```

Vào hàng đợi ở sau tiền hợp lệ/FULL và tác vụ được ghi. Bắt đầu xử lý khác duyệt xong. Nếu cần đo chờ tiếp nhận, xác minh hoặc bổ sung, dùng chỉ số/mốc riêng; không đổi nghĩa rồi giữ tên để so số liệu như cùng đại lượng.

Tập thời gian **giả lập độc lập**: W1 vào hàng đợi 08:00, bắt đầu 08:30 → chờ đã kết thúc 30 phút. W2 vào 08:10, xác nhận vẫn chờ lúc báo cáo 11:00 → tuổi mở 170 phút, chưa có chờ đã kết thúc. W3 thiếu mốc bắt đầu và chưa rõ trạng thái → chưa biết, không tự là mở hoặc 0.

Không trộn W2 với W1 trong trung bình chờ đã kết thúc. Nếu chỉ tính trên W1, nói rõ một ca có đủ dữ liệu, W2 còn mở và W3 chưa biết; không báo đó là trung bình cả ba. Mốc âm hoặc mâu thuẫn cần xác minh nguồn/đơn vị/múi giờ, không tự lấy trị tuyệt đối.

Mốc cần nối cùng hồ sơ/tác vụ/lần định tuyến. Nếu một hồ sơ có nhiều lần bổ sung hoặc tác vụ, join chỉ theo caseId có thể ghép sai. Thời điểm UI nhận API thành công không tự bằng thời điểm vào hàng đợi. Lần chạy UAT cần đối chiếu log nguồn với phép tính/báo cáo, không chỉ xem số trên dashboard.

### 9.2. Cấp đầu, quyền thực hiện và phần thiếu dữ liệu

Sai cấp lần đầu so cấp thực với nguồn đúng theo cùng dữ kiện/bản. Đổi cấp sau không xóa sai đầu. Định tuyến đúng cấp nhưng người ngoài phạm vi vẫn quyết định được là lỗi quyền khác; không để một tỷ lệ sai cấp 0 che lỗi quyền. Phiếu sai tiền/MISSING vẫn tạo tác vụ là vi phạm điều kiện tiếp nhận riêng dù ngoài mẫu số đủ điều kiện của chỉ số đề xuất.

Tập **giả lập độc lập**: 12 phiếu đủ điều kiện, 10 đủ log cấp lần đầu, trong đó 9 đúng/1 sai; hai phiếu còn lại chưa xác nhận cấp thực.

```text
Sai cấp quan sát = 1/10 × 100% = 10%
Bao phủ log cấp lần đầu = 10/12 × 100% ≈ 83.33%
Tỷ lệ sai cấp toàn 12 = chưa xác định từ dữ liệu này
```

Không dùng 1/12 như hai phiếu thiếu log đều đúng, không điền chúng theo expected. 83.33% là phép tính, chưa là ngưỡng chấp nhận. Mẫu số 0 không tự là 0%. Các cặp quyền được phép/từ chối và số issue chưa kiểm chứng nên báo riêng, không cộng thành một tỷ lệ đủ để bù lỗi nghiêm trọng.

Các số giả lập kiểm tra định nghĩa/cách tính, chưa chứng minh giải pháp giảm chờ hoặc giảm sai quyền/sai cấp thật. Muốn đánh giá giá trị sau thay đổi cần dữ liệu/cách so sánh phù hợp, cùng định nghĩa, nhìn lưu lượng, cơ cấu phiếu và điều kiện vận hành. Lưu phiên bản phép đo và không tự tạo dữ liệu lịch sử thiếu.

## 10. Vận dụng trong các ca độc lập của module

### 10.1. Hoàn tiền: đầu cuối phải tới tác động tiền

Đơn hàng giả lập 900000 đồng có hai ý định hoàn 300000 và 200000; yêu cầu thứ hai gửi trùng. Khi hai khoản đã được nguồn xác nhận hoàn thành, expected tổng hoàn 500000, còn 400000. Bản gửi trùng không tạo ý định hoàn thứ ba.

Hành trình cần quan sát từ chủ thể có quyền yêu cầu hoàn, điều kiện thao tác, định danh/nội dung, gửi lại tới giao dịch nguồn và số dư. Vai trò cụ thể/giới hạn hoàn chưa được đề cho nên phải xác nhận, không mượn ngưỡng duyệt phiếu 20 triệu để áp vào hoàn tiền.

Ca quyền mẫu có thể kiểm tra người không được giao không thể tạo/đổi khoản hoàn; đây là **đề xuất phải chốt chính sách**. Ca retry phải chứng minh không có khoản 200000 thứ hai do replay. Ba receipts có thể chỉ hai ý định/tác động; cùng tiền không tự là trùng và cùng mã khác nội dung cần cơ chế xung đột.

Màn hình còn 400000 hoặc response giống nhau chưa đủ; nối mã đơn/ý định/lần gọi tới giao dịch tiền/trạng thái nguồn. Nếu khoản còn chờ/chưa biết, tách đúng nghĩa, không cộng như đã hoàn hoặc tự gửi mới. Không thực hiện hoàn thật trong bài.

### 10.2. Fit-Gap: hai phương án CRM, cùng hành trình/tiêu chí

So sánh **đúng hai phương án CRM**, tên giả lập CRM-A/CRM-B. Có thể dùng cùng hành trình, dữ kiện, vai trò, ngoại lệ và tiêu chí đã xác nhận để đánh giá mỗi bên trong cấu hình/phiên bản cụ thể. Không để một bên dùng admin/đường thuận lợi còn bên kia dùng người thường/ca lỗi rồi so như cùng điều kiện.

Một prototype do nhóm dựng hoặc mock trả thành công chưa chứng minh CRM thực hỗ trợ hành trình/quyền đó. Giữ phần đã thử, mức bằng chứng và gap/chưa rõ; không sửa nhu cầu theo chức năng bên ưa thích. Chưa có dữ liệu đáp ứng/chi phí thì chưa chọn bên thắng. Fit-Gap không tự là nghiệm thu sản phẩm đã triển khai.

### 10.3. Nhà cung cấp: ba hồ sơ riêng, điều kiện trước điểm

Có **ba hồ sơ độc lập với Fit-Gap**. Bên chưa chứng minh đủ điều kiện phải loại trước chấm. Giả lập NCC-1/NCC-3 đã chứng minh đủ, NCC-2 chưa chứng minh một điều kiện bắt buộc: chỉ NCC-1/NCC-3 được vào chấm ở lần xét này.

Ca đầu cuối theo chính sách được xác nhận đi từ nhận hồ sơ, xác minh điều kiện tới chấm và kết quả. Ca ngoại lệ phải giữ NCC-2 ngoài tập chấm, không để giá/điểm bù điều kiện. Ca quyền ai xác minh/chấm/sửa điểm cần nguồn; API nhận hồ sơ thành công không tự cấp quyền hoặc chứng minh đủ điều kiện.

Chưa có điểm/trọng số thì chưa xếp NCC-1 với NCC-3. Nếu được phép bổ sung/xét lại, giữ bằng chứng, kết luận và phiên bản từng lần; không sửa quá khứ thành đã đủ từ đầu. Không mang hồ sơ/điểm của CRM sang đây.

### 10.4. API giao hàng: nhận, xử lý và tác động tách nhau

Đối soát theo mã vận đơn và mã sự kiện. Chuỗi **giả lập bổ sung**: nguồn xác nhận thứ tự nghiệp vụ E1 → E2 → E3 cho WB001; đích nhận E1, E3, E3, E2. Có bốn receipts, ba cặp khóa duy nhất; E3 trùng, E2 tới muộn. Cuối chuỗi E2 đã có. Không suy thứ tự chỉ từ tên mã hoặc mạng nhận.

Hành trình cần giữ lịch sử, nhận diện trùng/xung đột, trạng thái và tác động theo hợp đồng. Đã thấy khóa không tự là đã xử lý xong; bản trùng cần nối tới cùng công việc để tra/tiếp tục khi lần đầu dừng giữa chừng. Không để sự kiện cũ làm lùi trạng thái chỉ vì tới sau. Cùng khóa khác nội dung cần giải quyết theo nguồn, không ghi đè tùy ý.

Chưa thấy E2 ngay sau E3 không đủ gọi thất lạc; cần tập kỳ vọng, thời hạn và đối soát nguồn–đích được xác nhận. Mã sự kiện rỗng ở bản đã nhận khác một sự kiện không tới. Không tự thêm chính sách phát thông báo cụ thể khi đề chưa cho; nếu có tác động đó trong phạm vi thật, tiêu chí và quyền gọi/replay cần được chốt và kiểm chứng tới nơi phát.

Tài khoản dịch vụ hoặc người hỗ trợ được phép nhận/tra chưa tự được quyền giả sự kiện, đổi nguồn chuẩn hoặc replay gây tác động. Kiểm tra quyền kỹ thuật này cần phạm vi/hợp đồng cụ thể; không suy từ tài khoản có quyền vào dashboard. Không gửi sự kiện hoặc thông báo thật trong bài.

## 11. Kết luận UAT và chuyển tiếp theo phạm vi đã thử

### 11.1. Báo cáo bao phủ có ý nghĩa

Đối chiếu nhu cầu/quy trình/quy tắc/quyền với ca và lần chạy. Báo rõ đường nào đạt trên bản nào, ngoại lệ nào không khớp, ca nào chưa chạy/bị chặn và phần dùng mock. Đếm 100 ca PASS không tự bù một ca duyệt sai thẩm quyền hoặc hoàn tiền trùng.

Một bảng tổng hợp **đề xuất**:

| Phần | Nội dung kết luận cần có |
|---|---|
| Đường đầu cuối | điểm đầu/cuối, kết quả và phụ thuộc đã quan sát |
| Quy tắc | tiền/chứng từ/ngưỡng, biên và chuẩn expected |
| Ngoại lệ | lỗi nguồn, bổ sung, retry, kết quả chưa biết, đồng thời liên quan |
| Quyền | vai trò, phạm vi, trạng thái, cho phép/từ chối và nơi thực thi |
| Dữ liệu/lịch sử | khóa/bản/cấp đầu/tác động không lặp và phần thiếu |
| Phép đo | mốc/tập/nguồn, phép tính và độ bao phủ |
| Vấn đề còn lại | tác động, người nhận, điều kiện giải quyết và phạm vi không kết luận |

Nếu một tiêu chí bắt buộc chưa đạt, nêu nó và phạm vi bị chặn theo cơ chế đã xác nhận; không tự hạ tiêu chí để đủ điểm. Nếu đã có quyết định đúng quyền cho một phạm vi và điều kiện đáp ứng, tiếp tục theo đó, không tạo thêm cổng hỏi lại không có nguồn.

### 11.2. Kiểm tra hồ sơ đang mở và quyền sau chuyển tiếp

Bản mới có thể áp cho hồ sơ mới, hồ sơ đang xác minh, đã trả bổ sung, đang chờ hoặc đã kết thúc theo những cách khác nhau. Cần mốc nghiệp vụ chọn bản, cách giữ/chuyển tác vụ, người nhận và lịch sử. Ngày sửa tài liệu hoặc deploy không tự là ngày hiệu lực cho mọi hồ sơ.

Kiểm tra dữ liệu/quyền đã chuyển có cùng chính sách được chọn: chủ thể/phòng/người nhận, vai trò hiệu lực, tác vụ mở và trạng thái không bị mất. Một tài khoản vào được hệ thống sau chuyển tiếp chưa chứng minh nó thấy/duyệt đúng hồ sơ. Không tự cấp admin để giải quyết việc chuyển quyền còn thiếu.

Hồ sơ đang chờ được chuyển người xử lý không được mất mốc gốc/cấp đầu nếu phép đo cần giữ. Hồ sơ đã kết thúc phải còn tra lịch sử theo quyền; replay để so sánh không tự là quyền thực thi lại. Nếu có quyết định/tác động sai thật, khắc phục theo nguồn/trạng thái/quyền, không sửa lịch sử để làm UAT khớp.

### 11.3. Bàn giao việc còn lại có người nhận

Lưu bản đặc tả, ma trận quyền, dữ liệu/ca/run, bằng chứng, issue và hướng dẫn hỗ trợ. Người tiếp nhận phải biết cách phân biệt chờ nghiệp vụ với lỗi, tìm cùng ý định/tác vụ và xử lý trong quyền. Đào tạo người dùng giúp dùng đúng nhưng không thay kiểm soát quyền ở nơi thực thi.

Không kéo dài thử vô hạn khi các kiểm tra phù hợp đã đạt và không có thay đổi/bất định liên quan mới. Phần chưa rõ cần giải quyết đúng loại: thiếu chính sách thì cần nguồn/quyết định; thiếu tích hợp thì cần bằng chứng tầng đó; sai actual thì sửa và thử lại. Tạo thêm nhiều run cùng expected mơ hồ không làm kết luận chắc hơn.

## 12. Bài tập thực hành

Các bài dùng dữ liệu giả lập, chỉ thiết kế kịch bản/ma trận và kế hoạch bằng chứng. Không đổi quyền, gửi tiền, tác vụ hoặc thông báo thật. Làm trước khi xem phần tự đối chiếu.

### Bài 1. Từ nguồn quy tắc tới đường đầu cuối

Dùng ca phiếu: tiền phải là số nguyên dương trước; tiền hợp lệ/MISSING trả bổ sung trước cấp; FULL/hợp lệ dưới 20 triệu trưởng bộ phận, từ 20 triệu giám đốc.

Các dữ kiện độc lập: 0/MISSING; 1.5/FULL; 12000000/MISSING; 19999999/FULL; 20000000/FULL; 20000001/FULL; 12000000 chỉ biết đã tải tệp.

Lập expected cho từng ca, nêu thứ tự và nơi quan sát để biết chưa tạo sai tác vụ. Viết một thẻ hành trình từ nộp tới định tuyến và một thẻ mở rộng tới quyết định duyệt; nêu chính sách nào còn thiếu ở thẻ thứ hai. Không coi Định tuyến xong là Đã duyệt hoặc Đã chi tiền.

### Bài 2. Ma trận quyền và cặp ca

Giả định **chính sách mẫu của bài tập đã được xác nhận**: NS-A chỉ bổ sung hồ sơ mình đã trả; TBP-A chỉ quyết định tác vụ trưởng bộ phận phòng A đang chờ, đủ điều kiện; TBP-B không có phạm vi A; GD xử lý tác vụ giám đốc được giao. Chưa có chính sách giám đốc duyệt thay dưới ngưỡng, tự duyệt hoặc ủy quyền. OPS chỉ được tra cứu phần được giao.

1. Lập ma trận cho NS-A/NS-B, TBP-A/TBP-B, GD và OPS với các hành động liên quan.
2. Viết cặp cho phép/từ chối cùng dữ kiện hợp lệ để kiểm tra phạm vi ngang và cấp dọc.
3. Nêu ô nào phải chờ nguồn chính sách thay vì tự cho phép chỉ vì cấp cao hơn/admin.
4. Với ca từ chối, ngoài thông báo/mã API cần quan sát gì? Vì sao chỉ ẩn nút chưa đủ?

### Bài 3. Bổ sung, dữ kiện đổi và màn hình cũ

P-A của NS-A có 12000000/MISSING, được trả bổ sung. Sau bổ sung, nguồn xác minh FULL cho đúng bộ/bản mới. Hãy viết kịch bản tới tác vụ và quyết định theo chính sách mẫu, giữ lịch sử và người thực hiện.

Biến thể riêng: tác vụ trưởng bộ phận mở khi dữ kiện 19000000/FULL; sau đó thay đổi hợp lệ thành 20000000 trước gửi quyết định. Điều kiện ai được sửa/chuyển tiếp cần được chốt. Nêu điều không được xảy ra, expected có thể kiểm chứng sau khi cơ chế được chọn và bằng chứng cần có. Không tự áp quyết định của bản cũ lên bản mới.

### Bài 4. Ngoại lệ và bằng chứng từ chối

Ba tình huống độc lập:

- W đã ghi tác vụ T1 cho I1, phản hồi không tới P; P/UI chưa biết kết quả.
- TBP-B ngoài phạm vi A theo chính sách mẫu nhận thông báo từ chối, nhưng nguồn đã ghi quyết định cho T-A.
- Ca 20000000/FULL dùng expected trưởng bộ phận, actual B1 cũng vậy và báo PASS.

Với từng tình huống, ghi điều đã biết/chưa được suy, expected đúng, actual/bằng chứng cần giữ, việc sửa và ca thử lại. Nêu vì sao không tự tạo ý định mới, không chỉ sửa chữ từ chối và không đổi ngưỡng để hợp báo cáo.

### Bài 5. Phép đo đúng nghĩa

W1 vào hàng đợi 08:00, bắt đầu 08:30; W2 vào 08:10, xác nhận chờ lúc 11:00; W3 thiếu mốc bắt đầu và chưa rõ trạng thái. Tập riêng có 12 phiếu đủ điều kiện, 10 đủ log cấp đầu gồm 9 đúng/1 sai; hai phiếu chưa biết cấp thực.

Tính các đại lượng có thể báo và phần chưa biết. Nếu cấp sau đã sửa, có xóa sai đầu không? Nếu định tuyến đúng nhưng người ngoài phạm vi quyết định được, chỉ số sai cấp có đủ phản ánh không? Có thể kết luận giảm chờ chỉ từ API phản hồi nhanh hoặc dữ liệu giả lập này không?

### Bài 6. Bốn ca độc lập

**a. Hoàn tiền.** Đơn 900000, hai ý định hoàn 300000/200000, yêu cầu thứ hai trùng. Tính expected tổng/còn lại và nêu bằng chứng tác động/ quyền cần có; không lấy ngưỡng 20 triệu áp sang hoàn tiền.

**b. Fit-Gap.** Hai CRM-A/CRM-B; CRM-A chỉ thử nguyên mẫu/mock bằng tài khoản admin, CRM-B thử người thường và ngoại lệ; chưa đủ dữ liệu đáp ứng/chi phí. Có thể so như cùng mức hoặc chọn thắng không?

**c. Nhà cung cấp.** Ba hồ sơ độc lập với CRM; NCC-1/NCC-3 chứng minh đủ, NCC-2 chưa chứng minh một điều kiện bắt buộc. Ai được chấm, có lấy giá/điểm bù không và khi chưa có điểm/trọng số có xếp hạng không?

**d. API.** Nguồn xác nhận E1→E2→E3 cho WB001, nhận E1,E3,E3,E2. Đếm receipts/khóa duy nhất, phân loại trùng/muộn/thiếu cuối, nêu bằng chứng trước khi gọi thất lạc. Quyền xem dashboard có tự là quyền replay gây tác động không?

## 13. Gợi ý tự đối chiếu

Các gợi ý áp dụng cho dữ liệu giả lập, chưa phải kết quả chạy sản phẩm. Cách thiết kế khác vẫn phù hợp nếu giữ nguồn, phạm vi/quyền và có bằng chứng tương ứng.

### 13.1. Đối chiếu Bài 1

| Dữ kiện | Expected |
|---|---|
| 0/MISSING | tiền không hợp lệ trước, chưa chọn cấp; không dùng nhánh bổ sung thay lỗi tiền |
| 1.5/FULL | không là số nguyên dương đồng, chưa chọn cấp; không làm tròn |
| 12000000/MISSING | trả bổ sung trước cấp |
| 19999999/FULL | trưởng bộ phận |
| 20000000/FULL | giám đốc |
| 20000001/FULL | giám đốc |
| 12000000/chỉ có tệp | chưa xác định FULL; theo cơ chế xác minh đã chốt |

Nguồn thực thi/tác vụ phải hỗ trợ kết luận chưa định tuyến, không chỉ UI không thấy. Với dữ kiện chưa rõ chứng từ, chờ xác minh là đề xuất cần xác nhận; không tự coi là thiếu đã xác nhận hoặc đủ.

Thẻ định tuyến kết thúc khi kết quả trả/sửa dữ liệu rõ hoặc có tác vụ đúng cấp đã được xác nhận theo phạm vi. Thẻ quyết định phải thêm chủ thể/quyền, trạng thái, dữ kiện/bản và chính sách chấp thuận/từ chối/đổi quyết định nếu có. Đề chưa cho đầy đủ các chính sách đó. Cả hai thẻ chưa tự đi tới thanh toán/chi tiền; không dùng nhãn Hoàn tất chung làm mất khác biệt.

### 13.2. Đối chiếu Bài 2

Theo chính sách mẫu được giả định xác nhận trong đề bài tập: NS-A được bổ sung hồ sơ mình đã trả; NS-B không được làm thay nếu không có quyền tương ứng. TBP-A được quyết định tác vụ trưởng bộ phận A đang chờ/đủ điều kiện, TBP-B không được phạm vi A. TBP-A không được quyết định tác vụ từ 20 triệu thuộc giám đốc. GD thực hiện tác vụ giám đốc được giao. OPS tra trong phần được giao, không tự duyệt/sửa/replay.

Cặp ca quyền ngang: cùng T-A hợp lệ/đang chờ, thử TBP-A cho phép và TBP-B từ chối. Cặp cấp dọc có thể dùng cùng tác vụ giám đốc hợp lệ/đang chờ, GD được giao cho phép và TBP-A không có quyền tương ứng bị từ chối. Không đổi dữ liệu thành tiền sai ở ca từ chối quyền vì chưa biết phép thử có tới điểm quyền không.

Giám đốc duyệt thay dưới ngưỡng, tự duyệt, ủy quyền hoặc quyền admin còn cần nguồn; không mặc định cao hơn là được làm tất cả. Ma trận đọc/tải chứng từ/sửa/duyệt/tra log cần các ô riêng theo phạm vi. Nếu chính sách chọn điều kiện khác, cập nhật cả ma trận và ca theo nguồn đó; không tự dùng actual làm chính sách.

Ca từ chối cần phản hồi đúng hợp đồng và không có đọc/ghi/tác động trái quyền ở nguồn, giữ log từ chối phù hợp. Ẩn nút chỉ là một kiểm soát tương tác; kênh khác hoặc yêu cầu cũ có thể vẫn tới nơi thực thi. Thấy lỗi trên UI mà quyết định vẫn được ghi là không đạt.

### 13.3. Đối chiếu Bài 3

Đường P-A đúng: kiểm tra tiền → xác nhận MISSING → trả bổ sung/chưa cấp; NS-A bổ sung liên kết bản mới; kiểm tra lại tiền và xác minh FULL cho đúng bộ/bản; chọn trưởng bộ phận vì 12000000; tạo/tra tác vụ liên kết; TBP-A trong phạm vi/trạng thái phù hợp quyết định theo chính sách mẫu; người gửi xem kết quả theo quyền. Giữ bản cũ/mới, chủ thể, nguồn xác minh, cấp thực/mốc và quyết định. Không chứng minh bằng một demo admin đi hết luồng.

Biến thể từ 19000000 sang 20000000 cần chính sách sửa/chuyển tiếp và mốc hiệu lực trước khi xác định thao tác cụ thể. Điều không được xảy ra là quyết định bản cũ được áp âm thầm lên bản mới không còn phù hợp, hoặc hai tác vụ/ quyết định hiệu lực trái chính sách. Cơ chế đề xuất có thể phát hiện bản cũ/yêu cầu nạp lại rồi đánh giá lại, hoặc quy trình chuyển tác vụ đã được xác nhận; không có một UI bắt buộc duy nhất từ dữ kiện bài.

Sau đánh giá theo bản tiền mới/FULL, cấp là giám đốc. Cần lịch sử dữ kiện/bản, thao tác sửa có quyền, tác vụ cũ/mới và cách xử lý đang mở, phản hồi màn hình cũ và quyết định thực. Giữ cấp đầu để phân biệt cấp đúng trên dữ kiện cũ với cấp sai trên cùng dữ kiện; không sửa lịch sử cho mọi bản giống nhau.

### 13.4. Đối chiếu Bài 4

**T1 đã có, phản hồi mất:** W biết T1; P/UI chưa xác nhận, không tự biết thất bại. Giữ I1 và tra/nối kết quả theo hợp đồng; nếu chưa chắc, giữ chưa biết và trách nhiệm đối soát. Không tự sinh I2 để tạo lại. Cần bằng chứng T1, khóa/lần gọi và trạng thái ở hai bên; ca đồng thời/lỗi sau tác động có ích để kiểm chứng cơ chế không thêm tác vụ.

**Từ chối nhưng ghi quyết định:** theo chính sách mẫu, expected không có quyết định trái quyền của TBP-B trên T-A. Actual nguồn đã ghi là lỗi thực thi quyền, dù UI nói từ chối. Giữ chủ thể/phạm vi, trạng thái, request/bản và mã quyết định/lịch sử; chưa chốt nguyên nhân nếu chưa đủ. Sửa phần kiểm tra/quyền/ghi liên quan, chạy lại ca sai quyền cùng cặp TBP-A hợp lệ và phần ảnh hưởng. Chỉ đổi chữ thông báo không giải quyết tác động trái quyền.

**PASS ở 20 triệu theo expected sai:** nguồn đúng là giám đốc khi FULL/tiền hợp lệ. Giữ ca/run B1, input/expected/actual cũ, ghi nhận chuẩn sai và tạo bản expected đúng. B1 actual trưởng bộ phận không đáp ứng nguồn. Cần sửa thực thi, chạy lại đúng biên và phần liên quan trên bản phù hợp, không đổi ngưỡng hoặc thay actual cũ. Sửa tệp ca chưa tự là sản phẩm đã sửa.

### 13.5. Đối chiếu Bài 5

W1 chờ đã kết thúc 30 phút. W2 tuổi mở 170 phút tại 11:00, chưa có chờ đã kết thúc. W3 chưa biết, không tự gán mở/0. Nếu chỉ tính trung bình phần chờ đã kết thúc ở bộ ba, đó là 30 phút trên một ca W1, cần báo W2/W3 riêng.

Sai cấp quan sát 1/10 = 10%; bao phủ 10/12 ≈ 83.33%; tỷ lệ sai cấp toàn 12 chưa xác định. Không gán hai ca thiếu log theo cấp expected. Sửa sau không xóa sai đầu, thay dữ kiện hợp lệ cần lịch sử. Quyền thực hiện sai là issue riêng: định tuyến đúng nhưng người ngoài phạm vi ghi quyết định vẫn không đạt quyền, dù tỷ lệ sai cấp không tăng.

API nhanh và bộ số giả lập chưa chứng minh chờ giảm hoặc giá trị đã đạt. Cần dữ liệu/cách so sánh phù hợp, cùng định nghĩa/mốc/nguồn và điều kiện vận hành. Mẫu số 0/thiếu log phải giữ đúng nghĩa, không tự coi 0% lỗi.

### 13.6. Đối chiếu Bài 6

**a. Hoàn tiền:** 300000 + 200000 = 500000, còn 400000 khi hai khoản đã xác nhận. Replay thứ hai không tạo khoản thứ ba. Cần chủ thể/quyền được chốt cho thao tác hoàn và liên kết đơn/ý định/lần gọi/giao dịch nguồn/trạng thái/số dư. Ngưỡng 20 triệu của phiếu không tự là chính sách hoàn tiền. Same amount không tự là cùng ý định; màn hình/response chưa thay bằng chứng tiền. Không hoàn thật trong bài.

**b. Fit-Gap:** vẫn đúng hai CRM. Điều kiện tài khoản/bản/phụ thuộc/đường thử khác nhau nên chưa so như cùng mức. Mock/ nguyên mẫu chưa chứng minh năng lực thực của CRM-A; CRM-B có ca lỗi cũng chưa tự là kém hơn nếu CRM-A chưa thử tương đương. Cần cùng tiêu chí/mức bằng chứng và dữ liệu đáp ứng/chi phí trước kết luận chọn thắng.

**c. Nhà cung cấp:** chỉ NCC-1/NCC-3 vào chấm; NCC-2 chưa chứng minh đủ nên loại trước chấm. Giá/điểm không bù điều kiện. Chưa có điểm/trọng số thì chưa xếp hai bên còn lại. Hồ sơ độc lập với CRM, xét lại nếu được phép phải giữ nguồn/phiên bản/kết luận từng lần.

**d. API:** bốn receipts, ba cặp khóa duy nhất cho WB001; E3 trùng, E2 muộn theo thứ tự nguồn; cuối chuỗi E2 đã có. Chưa thấy ngay sau E3 chưa đủ gọi mất, cần tập kỳ vọng, thời hạn và đối soát hai bên. Chưa có ngữ nghĩa trạng thái cụ thể thì không tự gán E3 là Đã giao hoặc lấy bản nhận cuối làm trạng thái mới. Quyền xem dashboard khác quyền replay/tạo tác động; cần phạm vi/hợp đồng và bằng chứng xử lý tương ứng.

## 14. Những lỗi thường gặp

| Lỗi | Cách sửa thiết kế/kiểm chứng |
|---|---|
| Đi hết màn hình là đầu cuối đạt | chốt điểm đầu/cuối và quan sát tác vụ/quyết định ở nguồn |
| Dùng admin cho mọi vai trò | dùng tài khoản/quyền/phạm vi đại diện, ghi trợ giúp thực tế |
| Có vai trò là làm được trên mọi hồ sơ/trạng thái | bổ sung hành động, đối tượng, quan hệ, hiệu lực và trạng thái |
| Cấp cao hoặc admin tự có quyền duyệt thay | lấy chính sách có nguồn; giữ ô chưa rõ để xác nhận |
| Chỉ ẩn nút rồi kết luận quyền đúng | kiểm tra nơi thực thi và không có tác động trái quyền |
| Ca quyền dùng tiền sai nên chưa tới kiểm tra quyền | dùng dữ liệu hợp lệ để cô lập chiều quyền, thêm ca kết hợp riêng |
| Tiền sai/thiếu chứng từ vẫn chọn cấp | giữ thứ tự tiền → chứng từ → cấp, quan sát tác vụ thật |
| Upload thành công thành FULL | dùng nguồn xác minh đủ nghĩa cho đúng bộ/bản |
| Đúng 20 triệu theo expected trưởng bộ phận | giữ nguồn giám đốc, sửa ca và thực thi, giữ lịch sử |
| Màn hình cũ được dùng sau đổi tiền/trạng thái/quyền | chốt hiệu lực/phiên bản và kiểm tra lại điều kiện tại thực thi |
| Timeout tự là chưa có tác động | giữ ý định, tra/đối soát theo hợp đồng, không tự gửi mới |
| Từ chối trên UI nhưng bỏ kiểm tra dữ liệu nền | quan sát trạng thái/quyết định/tác động và truy cập thực |
| Sửa quyền bằng chặn hết người dùng | chạy lại cặp hợp lệ, giữ khả năng thực hiện đúng |
| Sửa cấp sau xóa sai đầu, thiếu log điền expected | giữ lịch sử/dữ kiện/bản và phần chưa biết |
| Chờ mở thành 0, trộn mọi mốc thành một trung bình | tách chờ kết thúc/tuổi mở và định nghĩa phép đo |
| Ca mock/đã soạn/bị chặn được tính như đã chạy đạt | báo đúng trạng thái lần thử và giới hạn bằng chứng |
| Tỷ lệ PASS cao bù lỗi sai thẩm quyền hoặc hoàn trùng | giữ điều kiện bắt buộc, sửa và chạy lại đúng ca để lọt |
| Deploy/bản mới nhất tự áp mọi hồ sơ mở | xác định mốc/phạm vi/chuyển tiếp và người nhận, giữ lịch sử |

Một kết luận UAT có thể kiểm tra lại cần nói rõ ai đã thực hiện, trên hồ sơ/trạng thái/bản nào, kết quả nghiệp vụ nào đã xác nhận và ngoại lệ/quyền nào còn hở. Giữ những liên kết đó giúp chuyển tiếp công việc và xử lý phần còn lại dựa trên bằng chứng, thay vì dựa vào số màn hình đã đi qua hoặc tổng ca PASS.
