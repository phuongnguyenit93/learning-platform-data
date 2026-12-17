# Nộp bài nhiều lần và phiên bản bài được chấm

> **Trọng tâm bài học:** Tách việc tiếp nhận bài, chọn phiên bản và khóa nội dung để chấm, để mỗi kết quả đánh giá truy nguyên được về đúng lần nộp. **Nguyên tắc cốt lõi:** Phiên bản đã được chấp nhận phải bất biến; quyền nộp, hạn, số lượt và mọi thay đổi sau công bố phải căn cứ vào chính sách có phiên bản của đúng phạm vi học vụ.

## Mục tiêu học tập

1. Phân biệt bản nháp, yêu cầu gửi, lần nộp được chấp nhận và phiên bản dùng để chấm.
2. Mô tả quy tắc hạn nộp, giới hạn số lần nộp, chọn phiên bản và khóa chấm.
3. Xử lý nộp đồng thời, gửi lại do mất phản hồi, nộp lại sau chấm và phúc khảo.
4. Chỉ ra dữ liệu, quyền hạn và dấu vết cần giữ để giải thích một kết quả đánh giá.

## 1. Vấn đề nghiệp vụ cần giải quyết

Trong một lớp học trực tuyến, người học có thể tải nháp, sửa tệp, nộp lại và thử gửi thêm khi mạng chập chờn. Giảng viên có thể đã mở một bản cũ trong lúc người học vừa hoàn tất bản mới. Nếu hệ thống chỉ lưu “tệp bài làm hiện tại”, rất khó trả lời các câu hỏi quan trọng:

- Người học đã nộp thành công hay mới tải tệp lên?
- Bản nào hợp lệ trước hạn và bản nào chỉ là lần gửi lỗi?
- Lần nộp mới có thay thế bản trước hay tạo một bản độc lập?
- Điểm đang công bố được chấm từ nội dung nào, bằng tiêu chí nào?
- Sau khi mở lại bài tập hoặc phúc khảo, có còn truy nguyên được điểm cũ không?

Trong phạm vi **BUSINESS_DOMAIN_EDUCATION**, đây là bài toán quản lý bằng chứng đánh giá và quyền lợi học tập. Nội dung tập trung vào nghiệp vụ học tập trực tuyến, không lặp lại các kỹ thuật BA cơ bản.

> Mọi chính sách và con số trong tình huống dưới đây đều là giả lập. Khi áp dụng thực tế, phải đối chiếu cơ sở đào tạo, chương trình áp dụng cho khóa, quy chế đánh giá và phiên bản chính sách đang có hiệu lực.

## 2. Phân biệt đúng các đối tượng

### 2.1. Từ học phần đến lần nộp

| Đối tượng | Ý nghĩa trong nghiệp vụ | Ví dụ |
|---|---|---|
| Học phần | Đơn vị kiến thức trong chương trình đào tạo | WEB201: Phát triển ứng dụng web |
| Lớp học phần | Đợt tổ chức giảng dạy cụ thể của học phần | WEB201-261-A |
| Kỳ học | Khoảng thời gian học vụ chứa lớp học phần | HK2026-1 |
| Lần đăng ký học phần | Một lần người học đăng ký và được xác nhận học tại một lớp | ENR-LINH-01 |
| Bài tập đánh giá | Đầu việc cần hoàn thành, có hạn nộp và cách đánh giá | BT02: Xây dựng chức năng đăng ký học |
| Bản nháp | Nội dung đang chuẩn bị, chưa được xác nhận nộp | Một tệp mới tải lên khu vực nháp |
| Yêu cầu gửi bài | Một thao tác người học yêu cầu hệ thống tiếp nhận | Nhấn “Nộp bài” hoặc gửi lại sau lỗi mạng |
| Lần nộp được chấp nhận | Một giao dịch nghiệp vụ nộp bài thành công | Lần nộp thứ hai của ENR-LINH-01 cho BT02 |
| Phiên bản bài nộp | Bộ nội dung bất biến được chốt trong một lần nộp | V2 chứa báo cáo và mã nguồn đã xác định |
| Hồ sơ chấm | Kết quả đánh giá gắn với một phiên bản bài nộp và bộ tiêu chí | Điểm, nhận xét và phiếu chấm của V2 |
| Lần thi | Một cơ hội dự thi được quản lý theo quy chế thi | Thi cuối kỳ lần 1 |

Một lần đăng ký có thể có nhiều bài tập; mỗi bài tập có thể có nhiều lần nộp. **Lần nộp bài tập không tự động trở thành lần thi.** Nếu một bài thi trực tuyến cho phép lưu câu trả lời nhiều lần, các lần lưu cũng không tự tạo thêm lần thi.

Tương tự, sinh viên học lại WEB201 ở một kỳ sau phải có lần đăng ký mới và không được dùng nhầm lịch sử nộp của lần đăng ký trước. Trường hợp công nhận tín chỉ cũng không tự tạo ra bài nộp hay điểm bài tập giả để lấp dữ liệu.

### 2.2. Khóa nghiệp vụ của bài nộp

Trong bài tập cá nhân, tối thiểu phải xác định được:

```text
Cơ sở đào tạo
  + Lớp học phần
  + Lần đăng ký học phần
  + Bài tập
  + Lần nộp / phiên bản nội dung
```

Chỉ dùng “mã sinh viên + mã học phần” là chưa đủ. Cùng sinh viên có thể học lại, đổi lớp hoặc có những lần đăng ký khác nhau.

Với bài tập nhóm, chủ thể nộp có thể là nhóm thay vì một cá nhân. Khi đó phải lưu nhóm, danh sách thành viên có hiệu lực và người thực hiện thao tác. Không suy điểm cá nhân từ danh sách thành viên hiện tại nếu danh sách đó đã thay đổi sau hạn nộp.

## 3. Tình huống xuyên suốt và chính sách áp dụng

### 3.1. Bối cảnh học vụ

Cơ sở đào tạo **An Minh** là đơn vị giả lập, có:

- Chương trình áp dụng cho khóa: **CNTT-K2025-v1**.
- Học phần: **WEB201**, được mở thành lớp **WEB201-261-A** trong **HK2026-1**.
- Người học Linh có lần đăng ký **ENR-LINH-01**, đang ở trạng thái được phép học và nộp bài.
- Bài tập **BT02** là bài cá nhân, yêu cầu một tệp báo cáo PDF và một tệp mã nguồn ZIP.
- Chính sách nộp bài: **AM-ONLINE-SUB-2026.1**.
- Bộ tiêu chí chấm: **BT02-RUBRIC-v3**, thang điểm 10.
- BT02 chiếm 20% điểm học phần theo cấu hình đánh giá được duyệt cho lớp.

Chương trình của khóa giúp xác định đúng học phần và yêu cầu đánh giá tương ứng. Quy tắc nộp nhiều lần được lấy từ chính sách của cơ sở và cấu hình bài tập đã duyệt, không suy ra từ tên chương trình.

### 3.2. Quy tắc đã được duyệt cho BT02

| Nội dung | Quy tắc trong tình huống |
|---|---|
| Số lần nộp | Tối đa 3 lần nộp được chấp nhận cho mỗi lần đăng ký và bài tập |
| Hạn nộp chung | 14/10/2026 lúc 20:00:00.000, múi giờ Asia/Ho_Chi_Minh |
| Mốc xét hạn | Thời điểm máy chủ chấp nhận giao dịch nộp bài, gọi là `submittedAt` |
| Biên thời gian | `submittedAt <= hạn hiệu lực` được coi là trong hạn |
| Nộp muộn | Không nhận nếu không có ngoại lệ đã được phê duyệt |
| Điều kiện chấp nhận | Đủ hai tệp, đúng định dạng, đáp ứng giới hạn đã công bố và qua kiểm tra tiếp nhận bắt buộc |
| Phiên bản được chọn | Lần nộp được chấp nhận mới nhất trong phạm vi được phép |
| Thứ tự phiên bản | Theo số thứ tự chấp nhận do máy chủ cấp, không theo tên tệp hoặc đồng hồ người học |
| Thu hồi lần đã nộp | Không cho người học tự xóa hoặc rút một lần nộp đã được chấp nhận |
| Chốt để chấm | Sau khi đóng nhận bài và giải quyết các giao dịch tiếp nhận liên quan |
| Tiêu chí chấm | BT02-RUBRIC-v3 |
| Ngoại lệ cá nhân | Phải có người có thẩm quyền duyệt, nêu phạm vi, hạn mới và số lần bổ sung nếu có |

Chính sách của tình huống chỉ công nhận bài khi giao dịch chấp nhận hoàn tất. Nhấn nút trước hạn hoặc bắt đầu tải tệp trước hạn chưa đủ. Đây là lựa chọn nghiệp vụ của cơ sở giả lập, không phải quy định chung cho mọi hệ thống đào tạo.

Nếu một cơ sở dùng thời điểm máy chủ nhận yêu cầu đầy đủ thay cho thời điểm chấp nhận, phải viết lại mốc xét hạn và cách xử lý hàng đợi. Không dùng lẫn hai mốc khi giải quyết khiếu nại.

### 3.3. Xác định hạn hiệu lực

Hạn hiệu lực của một người học không nhất thiết là hạn chung. Hệ thống cần biết ngoại lệ nào áp dụng cho đúng bài tập và lần đăng ký.

Ví dụ, quyết định EX-014 cho Linh có thể cho phép thêm một lần nộp đến ngày 15/10/2026 lúc 12:00. Quyết định phải ghi rõ:

- Chỉ áp dụng cho ENR-LINH-01 và BT02.
- Ai phê duyệt, lý do, thời điểm phê duyệt.
- Hạn mới và tổng số lần được phép sau điều chỉnh.
- Có thay đổi quy tắc chọn phiên bản hoặc trừ điểm muộn hay không.
- Có yêu cầu chấm lại, duyệt lại hoặc công bố lại điểm hay không.

Không xóa hạn chung để thay bằng hạn cá nhân. Khi có nhiều ngoại lệ, phải có quy tắc ưu tiên rõ ràng; không tự lấy hạn xa nhất từ mọi quyết định.

## 4. Một lần nộp thành công gồm những gì?

### 4.1. Tải tệp lên chưa phải nộp bài

Luồng nghiệp vụ bình thường:

1. Người học mở BT02 trong đúng lớp và lần đăng ký.
2. Người học tải các tệp vào vùng chuẩn bị.
3. Hệ thống kiểm tra điều kiện tiếp nhận và hiển thị bộ tệp sắp nộp.
4. Người học xác nhận nộp.
5. Hệ thống kiểm tra lại quyền nộp, hạn hiệu lực, số lần còn lại và tính đầy đủ của bộ tệp.
6. Hệ thống chốt một phiên bản bất biến, cấp mã lần nộp và ghi nhận thành công.
7. Người học nhận được biên nhận có mã lần nộp, thời điểm, danh sách tệp và số lần còn lại.

Việc kiểm tra ở bước 3 hỗ trợ người học sửa lỗi sớm. Quyết định cuối cùng vẫn phải được kiểm tra tại bước chấp nhận, vì trong thời gian đó người học có thể hết hạn, hết lượt hoặc mất quyền nộp do thay đổi học vụ.

Nếu đã nhận được biên nhận nhưng phần tải lại giao diện bị lỗi, bài vẫn đã nộp. Nếu chỉ nhìn thấy thanh tải tệp đạt 100% mà chưa có giao dịch được chấp nhận, chưa được báo “Nộp thành công”.

### 4.2. Một phiên bản là trọn bộ nội dung

Với BT02, V2 phải chỉ rõ cả PDF và ZIP thuộc V2. Không được để hồ sơ chấm trỏ đến “báo cáo mới nhất” và “mã nguồn mới nhất”, vì hai tệp đó có thể đến từ hai lần nộp khác nhau.

Một bản chốt nội dung nên có:

- Mã phiên bản và mã lần nộp.
- Danh mục tệp: tên hiển thị, định danh lưu trữ bất biến, loại và kích thước.
- Dấu kiểm tra toàn vẹn nội dung, chẳng hạn giá trị băm.
- Nội dung văn bản hoặc câu trả lời trực tiếp, nếu có.
- Thời điểm chấp nhận, người nộp và phạm vi học vụ.
- Phiên bản chính sách áp dụng và ngoại lệ liên quan.

Giá trị băm giúp phát hiện nội dung thay đổi; nó không thay thế việc lưu tệp và kiểm soát truy cập. Đổi tên tệp thành “final”, “final2” hay “bản cuối” không xác định thứ tự nghiệp vụ.

Nếu người học chỉ muốn đổi một tệp, giao diện có thể hỗ trợ giữ lại tệp cũ. Tuy nhiên, khi xác nhận nộp, hệ thống vẫn phải tạo danh mục đầy đủ cho phiên bản mới. Không tự ghép tệp cũ nếu người học chưa được biết rõ bộ nội dung sẽ nộp.

### 4.3. Quy tắc đếm lượt

Trong chính sách AM-ONLINE-SUB-2026.1:

| Sự kiện | Có dùng một lượt nộp không? | Có thể là bản được chấm không? |
|---|---|---|
| Lưu nháp | Không | Không |
| Tải một tệp thành công | Không | Không |
| Thiếu tệp ZIP nên bị từ chối | Không | Không |
| Nộp trọn bộ và được chấp nhận | Có | Có, nếu được chọn |
| Gửi lại cùng yêu cầu do mất phản hồi | Không thêm lượt | Vẫn là phiên bản của lần đã chấp nhận |
| Gửi yêu cầu mới sau khi đã hết 3 lượt | Không được nhận thêm | Không |
| Được duyệt thêm một lượt và nộp thành công | Có, trong hạn mức đã điều chỉnh | Theo quyết định ngoại lệ và quy tắc chọn bản |

Một yêu cầu hợp lệ nhưng có nội dung giống hệt bản trước có thể vẫn tiêu tốn lượt nếu đó là một lần nộp mới do người học chủ động xác nhận. Trong tình huống này, giao diện cảnh báo trùng nội dung trước khi xác nhận, nhưng không tự coi hai thao tác độc lập là cùng một giao dịch.

Ngược lại, gửi lại cùng mã yêu cầu vì chưa nhận được phản hồi phải trả về kết quả cũ. Cùng nội dung và cùng yêu cầu là hai tiêu chí khác nhau.

## 5. Chọn phiên bản được chấm

### 5.1. Không để quy tắc chọn bản ở dạng ngầm định

Các cơ sở hoặc bài tập có thể chọn những cách khác nhau:

| Cách chọn | Ý nghĩa | Điểm phải làm rõ |
|---|---|---|
| Bản hợp lệ mới nhất | Lần nộp được chấp nhận sau cùng được dùng | Bản mới có thay bản cũ ngay không; khi nào khóa |
| Người học chọn bản chính thức | Người học chỉ định một bản trong các bản đã nộp | Hạn chọn; nếu không chọn thì dùng bản nào |
| Bản đầu tiên hợp lệ | Chỉ bản đầu được chọn | Các lần sau dùng để tham khảo hay có cơ chế thay thế |
| Điểm cao nhất trong các lần được chấm | Có thể phải chấm nhiều bản | Cách xử lý điểm bằng nhau, thiếu điểm và trọng số |
| Bản do hội đồng xác nhận | Một quyết định có thẩm quyền xác lập bản | Lý do, thẩm quyền và dấu vết quyết định |

BT02 dùng **bản hợp lệ mới nhất**. Do đó:

- Một lần gửi bị từ chối không thay thế phiên bản hợp lệ trước đó.
- Không lấy bản có tên tệp mới nhất hoặc thời gian sửa tệp trên máy người học.
- Không tự chọn bản có điểm cao nhất.
- Giảng viên không tùy ý lấy bản dễ chấm hơn hoặc bản mình đã tải về trước.
- Nếu bản mới được chấp nhận có chất lượng thấp hơn, nó vẫn là bản được chọn theo quy tắc đã công bố.

“Bản hợp lệ” ở đây là hợp lệ để tiếp nhận. Nó không có nghĩa bài làm chắc chắn đúng nội dung, đạt yêu cầu học thuật hoặc không có vi phạm liêm chính học thuật.

### 5.2. Từ bản đang được chọn đến bản đã khóa

Cần phân biệt hai thông tin:

1. **Bản hiện đang được chọn:** có thể đổi khi còn thời gian và lượt nộp.
2. **Bản đã khóa để chấm:** định danh nội dung cụ thể cho một đợt đánh giá.

Ví dụ trước hạn, V1 đang được chọn. Khi V2 được chấp nhận, V2 trở thành bản đang được chọn. Sau khi đóng nhận bài và xử lý xong các tình huống còn treo, hệ thống tạo bản ghi khóa chấm:

```text
Đợt đánh giá: BT02-EVAL-01
Lần đăng ký: ENR-LINH-01
Phiên bản được khóa: V3
Căn cứ chọn: LatestAccepted
Chính sách: AM-ONLINE-SUB-2026.1
Bộ tiêu chí: BT02-RUBRIC-v3
Thời điểm khóa: 14/10/2026 20:05, Asia/Ho_Chi_Minh
```

Hồ sơ chấm phải trỏ tới V3 cụ thể, không trỏ tới một đường dẫn thay đổi theo “bản mới nhất”. Mọi nhận xét trên trang, tệp chú thích và điểm thành phần cũng phải gắn với nội dung đó.

Giảng viên có thể xem trước V1 hoặc V2 khi bài còn mở. Trong tình huống này, xem trước không tạo ra điểm chính thức. Nếu có hỗ trợ chấm nháp sớm, hệ thống phải phát hiện bản đang chọn đã đổi và không cho công bố nhầm điểm của bản cũ.

### 5.3. Điểm bài tập và điểm học phần

Điểm BT02 được duyệt là kết quả của hồ sơ chấm gắn với phiên bản đã khóa. Điểm học phần sử dụng kết quả BT02 theo cấu hình đánh giá của đúng lớp và chương trình áp dụng.

Chẳng hạn BT02 có điểm 8,0 và trọng số 20%, phần đóng góp là 1,6 điểm trước các quy tắc tổng hợp, làm tròn khác của cơ sở. Đây chưa phải điểm học phần hoàn chỉnh.

Nếu điểm BT02 thay đổi sau phúc khảo, cần có luồng cập nhật kết quả liên quan. Không sửa trực tiếp điểm học phần rồi để hồ sơ bài tập còn điểm cũ; cũng không coi mỗi lần nộp bài là một dòng kết quả học phần mới.

## 6. Trạng thái và điều kiện chuyển

Nên tách trạng thái tiếp nhận khỏi trạng thái chấm.

### 6.1. Trạng thái tiếp nhận

```mermaid
flowchart TD
    A["Chuẩn bị bộ nội dung"] --> B["Xác nhận nộp với mã yêu cầu"]
    B --> C{"Mã yêu cầu đã được ghi nhận?"}
    C -->|Có, cùng nội dung| D["Trả trạng thái hoặc biên nhận cũ"]
    C -->|Có, khác nội dung| E["Báo xung đột, giữ nguyên bản cũ"]
    C -->|Chưa| F{"Đủ quyền, trong hạn, còn lượt và đủ nội dung?"}
    F -->|Không| G["Từ chối, không tăng lượt và không đổi bản chọn"]
    F -->|Có| H["Chấp nhận thống nhất, cấp Vn và dùng một lượt"]
    H --> I["Trả biên nhận và chọn Vn theo chính sách BT02"]
    I --> J{"Đã đóng nhận và xử lý xong giao dịch liên quan?"}
    J -->|Chưa| K["Giữ trạng thái bản đang được chọn"]
    K -->|Có yêu cầu mới| B
    K -->|Đã đủ điều kiện khóa| J
    J -->|Rồi| L["Khóa Vn cho một đợt đánh giá"]
```

Nhánh trả biên nhận cũ không đi qua bước nhận lần nộp mới. Bước chấp nhận thống nhất gồm cả xét hạn mức và ghi nhận lượt, nên hai cửa sổ không thể cùng tiêu lượt cuối của BT02. Điều kiện khóa được kiểm tra lại khi đóng nhận bài, không đòi hỏi người học phải nộp thêm.

Phiên bản được chấp nhận là bất biến. Các nhãn “đang được chọn”, “không còn được chọn” hoặc “được khóa để chấm” là quan hệ lựa chọn, không phải quyền sửa nội dung phiên bản.

Nếu cơ sở có kiểm tra bất đồng bộ, có thể thêm “đã tiếp nhận, đang kiểm tra”. Khi đó phải quy định riêng:

- Mốc nào dùng xét hạn.
- Có giữ tạm lượt nộp hay không.
- Khi kiểm tra thất bại thì giải phóng lượt thế nào.
- Bản hợp lệ trước đó có tiếp tục được chọn hay không.
- Khi nào được phép khóa chấm nếu còn yêu cầu đang kiểm tra.

Không hiển thị trạng thái đang kiểm tra như thể đã được chấp nhận. Chính sách đồng bộ của BT02 không tự bao phủ biến thể này.

### 6.2. Trạng thái hồ sơ chấm

```text
Đã khóa phiên bản
    -> Đang chấm
    -> Chờ duyệt
    -> Đã công bố
```

Sau công bố có thể phát sinh yêu cầu phúc khảo hoặc điều chỉnh được phê duyệt. Đó là một luồng có lịch sử, không đưa hồ sơ quay về nháp bằng cách xóa kết quả đã công bố.

| Hành động | Điều kiện nghiệp vụ chính |
|---|---|
| Chấp nhận lần nộp | Đúng chủ thể, được quyền nộp, trong hạn, còn lượt, nội dung đáp ứng điều kiện tiếp nhận |
| Chọn bản mới | Bản đã được chấp nhận và phù hợp chính sách chọn bản |
| Khóa để chấm | Đã đóng phạm vi nhận bài tương ứng, không còn giao dịch có thể làm đổi kết quả chọn |
| Ghi điểm | Đúng người được phân công và đúng phiên bản đã khóa |
| Công bố | Hoàn tất kiểm tra, phê duyệt theo cấu hình của cơ sở |
| Mở lại nhận bài | Có quyết định hợp lệ, xác định phạm vi và ảnh hưởng đến đánh giá |
| Điều chỉnh điểm | Có căn cứ, thẩm quyền và quan hệ với kết quả trước đó |

## 7. Sản phẩm mẫu: hồ sơ nộp và khóa chấm BT02 của Linh

Đây là ví dụ đầu-cuối dùng đúng bối cảnh An Minh, CNTT-K2025-v1, WEB201-261-A, HK2026-1, ENR-LINH-01 và AM-ONLINE-SUB-2026.1 ở mục 3. Sản phẩm cần bàn giao là lịch sử tiếp nhận, biên nhận bản cuối và hồ sơ khóa chấm, không chỉ một đường dẫn tệp hiện hành.

### 7.1. Dòng thời gian

Các tình huống sau cùng thuộc ENR-LINH-01 và BT02; các mốc đều theo Asia/Ho_Chi_Minh.

| Thời điểm | Sự kiện | Kết quả |
|---|---|---|
| 13/10, 10:00 | Nộp đủ PDF và ZIP | Chấp nhận V1, đã dùng 1/3 lượt |
| 14/10, 19:45 | Gửi bộ tệp thiếu ZIP | Từ chối; vẫn dùng 1/3 lượt, V1 còn được chọn |
| 14/10, 19:50 | Nộp bộ nội dung đã sửa | Chấp nhận V2, đã dùng 2/3 lượt |
| 14/10, 19:58 | Nộp tiếp bộ nội dung hoàn chỉnh, máy chủ chấp nhận nhưng phản hồi bị mất | Chấp nhận V3, đã dùng 3/3 lượt |
| 14/10, 19:58:20 | Gửi lại đúng mã yêu cầu của lần V3 | Trả biên nhận V3, không tạo V4 |
| 14/10, 19:59:20 | Gửi một yêu cầu mới | Từ chối vì hết lượt, V3 vẫn được chọn |
| 14/10, 20:00:00.001 | Thử yêu cầu mới khi không có ngoại lệ | Không được nhận thêm; đã quá hạn và đã hết lượt |
| 14/10, 20:05 | Chốt hồ sơ chấm | BT02-EVAL-01 khóa V3 |

Kết luận:

- Có 3 lần nộp được chấp nhận, không phải 7 lần.
- V3 là phiên bản được chấm.
- Yêu cầu thiếu ZIP không làm mất V1.
- Phản hồi bị mất không làm mất lần nộp đã thành công.
- Gửi lại đúng yêu cầu không tăng lượt.
- Các yêu cầu bị từ chối phải có lý do và dấu vết, nhưng không trở thành phiên bản đủ điều kiện chấm.

Nếu Linh nói “em đã bấm nộp trước 20:00”, người xử lý cần đối chiếu giao dịch và mốc thời gian theo chính sách, không chỉ ảnh chụp đồng hồ cá nhân. Nếu có sự cố hạ tầng được xác nhận, cơ sở có thể giải quyết bằng ngoại lệ có thẩm quyền; không sửa ngược thời điểm chấp nhận để làm như bài đã vào đúng hạn.

### 7.2. Bộ đầu ra hoàn chỉnh để nghiệm thu

Mẫu dưới đây biểu diễn các tham chiếu nội dung bất biến bằng tên định danh minh họa, không phải liên kết tải tệp. Mỗi tham chiếu phải truy xuất được nội dung và bằng chứng toàn vẹn trong hồ sơ lưu trữ thật.

| Trường hồ sơ | Giá trị sau khi kết thúc chuỗi sự kiện |
|---|---|
| Phạm vi | An Minh / CNTT-K2025-v1 / HK2026-1 / WEB201-261-A / ENR-LINH-01 / BT02 |
| Chính sách hiệu lực | AM-ONLINE-SUB-2026.1; không có ngoại lệ trong chuỗi này |
| Lịch sử được chấp nhận | V1: 13/10/2026 10:00; V2: 14/10/2026 19:50; V3: 14/10/2026 19:58; cùng múi giờ Asia/Ho_Chi_Minh |
| Danh mục nội dung V3 | Báo cáo PDF tham chiếu BT02-V3-PDF và mã nguồn ZIP tham chiếu BT02-V3-ZIP; không ghép tệp của V1/V2 |
| Biên nhận V3 | Đã chấp nhận lúc 19:58 ngày 14/10/2026; dùng 3/3 lượt, còn 0; V3 đang được chọn |
| Yêu cầu gửi lại lúc 19:58:20 | Liên kết cùng mã yêu cầu đã tạo V3; trả lại biên nhận V3, không tạo phiên bản |
| Các yêu cầu bị từ chối | 19:45 thiếu ZIP; 19:59:20 hết lượt; 20:00:00.001 quá hạn và hết lượt; giữ lý do, không tăng lượt |
| Quyết định khóa | BT02-EVAL-01; khóa V3 lúc 20:05 ngày 14/10/2026; LatestAccepted; AM-ONLINE-SUB-2026.1; BT02-RUBRIC-v3 |
| Bàn giao chấm | Giảng viên được phân công chỉ chấm bộ PDF + ZIP của V3; nhận xét gắn với V3; chưa có điểm công bố trong chuỗi sự kiện này |

Các tiêu chí nghiệm thu của bộ hồ sơ:

- **Cho trước** V1 đã được chấp nhận, **khi** yêu cầu thiếu ZIP bị từ chối, **thì** V1 vẫn được chọn và tổng lượt vẫn là 1.
- **Cho trước** V3 đã được chấp nhận nhưng mất phản hồi, **khi** gửi lại cùng yêu cầu và nội dung, **thì** nhận lại cùng biên nhận V3, tổng lượt vẫn là 3.
- **Cho trước** đã đóng nhận bài và giải quyết xong giao dịch liên quan, **khi** khóa BT02-EVAL-01, **thì** hồ sơ chấm tham chiếu V3 và BT02-RUBRIC-v3, không tham chiếu động tới “bản mới nhất”.

### 7.3. Vì sao thiết kế như vậy?

1. **Khóa theo lần đăng ký và bài tập:** Cùng học phần có thể được học lại ở lớp khác; ENR-LINH-01 ngăn hồ sơ nộp và hạn mức bị trộn với lần học sau.
2. **Chốt trọn bộ nội dung:** PDF và ZIP phải cùng thuộc V3 để giảng viên không đánh giá một bài ghép từ hai lần nộp mà người học chưa từng xác nhận.
3. **Tách biên nhận khỏi phản hồi giao diện:** Mất mạng chỉ làm mất thông báo, không làm mất giao dịch đã chấp nhận; mã yêu cầu giúp người học lấy lại bằng chứng mà không mất lượt thứ tư.
4. **Tách bản đang chọn khỏi hồ sơ khóa:** Giảng viên có thể xem sớm V1, nhưng chỉ V3 đã khóa mới là căn cứ của BT02-EVAL-01; điểm xem trước không được công bố nhầm.

Nhánh ngoại lệ đã xuất hiện ngay trong chuỗi: yêu cầu thiếu ZIP không thay thế V1. Ngoại lệ mở lại sau công bố, nếu được duyệt riêng như EX-014 ở mục 9, tạo một đợt đánh giá mới chứ không sửa bộ hồ sơ khóa trên.

## 8. Những tình huống dễ làm sai quyền lợi người học

### 8.1. Hai cửa sổ cùng tranh lượt cuối

Nam đã dùng 2/3 lượt. Hai cửa sổ A và B gửi hai yêu cầu mới gần như cùng lúc.

Nếu mỗi cửa sổ đều đọc “còn một lượt” rồi tự chấp nhận, hệ thống có thể nhận thành 4/3 lượt. Do đó, kiểm tra hạn mức và ghi nhận lần nộp phải là một quyết định thống nhất đối với cùng chủ thể và bài tập.

Kết quả đúng trong chính sách này:

- Chỉ một yêu cầu được chấp nhận là lần thứ ba.
- Yêu cầu còn lại bị từ chối vì hạn mức đã hết.
- Quyết định thắng dựa trên thứ tự chấp nhận được hệ thống xác lập, không dựa trên cửa sổ mở trước.
- Cả hai giao diện phải tải lại số lượt và phiên bản hiện hành.
- Không ghi nhận đã nhận cả hai rồi âm thầm xóa một bản.

Đây là tranh chấp **lượt nộp**, không phải tranh suất lớp học phần. Hai nghiệp vụ đều cần quyết định nhất quán nhưng không dùng chung số dư hay đối tượng quản lý.

### 8.2. Mất mạng và gửi lại

Mỗi thao tác xác nhận nộp cần có mã yêu cầu để nhận diện việc gửi lại cùng một giao dịch.

- Nếu lần đầu đã thành công, trả lại cùng mã lần nộp và biên nhận.
- Nếu chưa thành công, trả trạng thái có thể xác định, không tự báo thành công.
- Nếu vẫn đang xử lý, cho phép kiểm tra trạng thái thay vì yêu cầu người học tạo một lần nộp mới.
- Nếu người học thay nội dung nhưng dùng lại mã yêu cầu cũ, phải báo xung đột, không thay nội dung của phiên bản đã chấp nhận.

Một yêu cầu gửi lại sau hạn vẫn có thể nhận lại biên nhận của lần đã được chấp nhận trước hạn. Việc đó không phải chấp nhận một bài mới sau hạn.

### 8.3. Đổi nội dung qua liên kết bên ngoài

Bài tập cho phép nộp đường dẫn tới kho mã hoặc tài liệu trực tuyến có nguy cơ nội dung thay đổi sau khi nộp.

Cần quy định một trong các cách có thể kiểm chứng:

- Lưu bản chụp nội dung khi nộp.
- Chốt mã phiên bản hoặc commit và bảo đảm giảng viên có thể truy cập nội dung đó.
- Yêu cầu gói tệp bất biến thay cho liên kết động.

Một URL trỏ tới nhánh chính có thể đổi nội dung không đủ để chứng minh bản đã nộp. Nếu nguồn bị xóa, đổi quyền hoặc ngừng hoạt động, phải có phương án theo chính sách; không tùy tiện lấy nội dung đang còn truy cập được để thay thế.

### 8.4. Lỗi phát hiện sau khi tiếp nhận

Một phiên bản có thể đã được chấp nhận nhưng sau đó phát hiện tệp không đọc được hoặc có vấn đề học thuật. Cần tách:

- **Lỗi tiếp nhận:** quyết định có nhận bài hay không theo điều kiện kỹ thuật đã công bố.
- **Kết quả đánh giá:** nội dung thiếu yêu cầu, làm sai hoặc không đạt tiêu chí.
- **Vụ việc liêm chính học thuật:** cần quy trình xác minh, quyết định và quyền giải trình.

Không tự đổi một bản đã chấm thành “chưa từng nộp” để né xử lý. Nếu phải vô hiệu hóa một lần nộp vì căn cứ được duyệt, phải giữ bản ghi gốc, quyết định và quy tắc chọn bản thay thế. Trong chính sách BT02, việc quay về bản cũ sau vô hiệu hóa chưa được cho phép mặc định.

### 8.5. Gửi bài bằng kênh thay thế

Một tệp gửi qua email, tin nhắn hoặc hệ thống hỗ trợ không tự trở thành lần nộp chính thức.

Nếu cơ sở cho phép tiếp nhận thay thế do sự cố hoặc nhu cầu hỗ trợ tiếp cận, người có thẩm quyền phải xác nhận:

- Kênh tiếp nhận và bằng chứng thời gian.
- Nội dung cụ thể được ghi nhận.
- Người nhập thay và chủ thể được hưởng quyền nộp.
- Cách tính lượt, xét hạn và chọn phiên bản.
- Cách thông báo biên nhận cho người học.

Không để giảng viên tự tải một tệp ngoài hệ thống rồi chấm mà không tạo hồ sơ liên kết với lớp, bài tập và lần đăng ký.

## 9. Mở lại, chấm lại và phúc khảo

### 9.1. Mở lại nhận bài sau khi đã có điểm

Giả sử V3 đã được chấm và công bố. Linh được quyết định EX-014 cho thêm một lượt đến 15/10 lúc 12:00.

Luồng cần mô tả rõ:

1. Ghi nhận EX-014, giữ nguyên chính sách gốc và phạm vi ngoại lệ.
2. Điều chỉnh hạn mức từ 3 lên 4 cho đúng ENR-LINH-01 và BT02.
3. Nếu Linh nộp thành công, tạo V4; không sửa nội dung V3.
4. Chốt một đợt đánh giá mới, ví dụ BT02-EVAL-02, khóa V4.
5. Chấm và duyệt kết quả mới.
6. Chỉ khi được công bố, kết quả mới thay thế kết quả cũ theo quyết định đã duyệt.
7. Giữ lại V3, kết quả cũ và quan hệ thay thế để tra cứu.

Trong thời gian chờ kết quả mới, giao diện phải nói rõ điểm nào đang có hiệu lực. Không âm thầm làm biến mất điểm cũ ngay khi người học tải nháp V4 lên.

Nếu EX-014 chỉ gia hạn mà không tăng lượt, Linh đã dùng đủ 3 lượt vẫn không được nộp thêm. Gia hạn và bổ sung lượt là hai quyền khác nhau.

### 9.2. Chấm lại cùng phiên bản

Chấm lại do sai sót chấm hoặc thay đổi người chấm vẫn có thể dùng V3. Khi đó cần một lần đánh giá mới hoặc bản sửa đổi hồ sơ chấm có lịch sử:

- Nội dung bài nộp vẫn là V3.
- Lý do chấm lại và người cho phép.
- Bộ tiêu chí áp dụng; nếu thay tiêu chí phải có căn cứ riêng.
- Điểm cũ, điểm đề xuất, điểm được duyệt và thời điểm có hiệu lực.
- Những kết quả tổng hợp cần cập nhật sau duyệt.

Không buộc người học nộp lại chỉ để sửa lỗi cộng điểm của giảng viên.

### 9.3. Phúc khảo

Phúc khảo là yêu cầu xem xét kết quả theo chính sách của cơ sở. Người học có thể bổ sung giải trình hoặc chỉ ra chỗ bị chấm thiếu, nhưng phần giải trình không được tự ghép vào V3 để coi như đã có trong bài ban đầu.

Hồ sơ phúc khảo phải liên kết với:

- Kết quả bị đề nghị xem xét.
- Phiên bản bài đã chấm.
- Phiếu chấm, nhận xét và tiêu chí tương ứng.
- Nội dung đề nghị, thời điểm và quyết định xử lý.
- Kết quả sau xử lý và quan hệ với điểm trước đó.

Nếu cơ sở cho phép làm lại bài sau phúc khảo, đó là một quyết định khác có phạm vi nộp mới. Không dùng nhãn “phúc khảo” để mở quyền sửa nội dung không được phê duyệt.

## 10. Dữ liệu, quyền hạn và dấu vết cần có

### 10.1. Hồ sơ tối thiểu

| Nhóm dữ liệu | Thông tin cần truy nguyên |
|---|---|
| Phạm vi học vụ | Cơ sở, khóa/chương trình áp dụng, kỳ học, học phần, lớp, lần đăng ký |
| Cấu hình bài tập | Mã bài, loại cá nhân/nhóm, thành phần bắt buộc, hạn và hạn mức |
| Căn cứ chính sách | Mã phiên bản chính sách, cấu hình đã duyệt, ngoại lệ hiệu lực |
| Yêu cầu nộp | Mã yêu cầu, người thao tác, kết quả, lý do từ chối nếu có |
| Phiên bản nội dung | Mã lần nộp, thứ tự, thời điểm chấp nhận, bộ tệp bất biến |
| Quyết định chọn bản | Phiên bản được chọn, quy tắc, thời điểm, phạm vi hoặc đợt đánh giá |
| Hồ sơ chấm | Phiên bản đã khóa, bộ tiêu chí, người chấm, điểm và nhận xét |
| Phê duyệt/công bố | Người duyệt, thời điểm công bố, phiên bản kết quả có hiệu lực |
| Thay đổi sau công bố | Yêu cầu, quyết định, kết quả cũ/mới, quan hệ thay thế |

Lưu định danh phiên bản chính sách thôi chưa đủ nếu nội dung chính sách vẫn có thể bị sửa đè. Cần truy xuất được chính xác cấu hình đã áp dụng khi quyết định được tạo ra.

### 10.2. Phân quyền

- **Người học:** xem lịch sử và biên nhận của mình; nộp theo quyền; không sửa phiên bản đã chấp nhận.
- **Giảng viên được phân công:** xem nội dung thuộc phạm vi lớp, chấm đúng phiên bản; không tự sửa thời điểm nộp.
- **Người quản lý học vụ được ủy quyền:** phê duyệt ngoại lệ trong phạm vi được giao.
- **Người duyệt điểm hoặc hội đồng:** duyệt và điều chỉnh theo quy trình của cơ sở.
- **Nhân sự vận hành kỹ thuật:** khắc phục sự cố nhưng không mặc nhiên có quyền quyết định bản nào được chấm hoặc điểm nào hợp lệ.

Dấu vết cần trả lời được ai đã làm gì, khi nào, trên đối tượng nào, theo căn cứ nào và trước/sau ra sao. Chỉ thu thập thông tin kỹ thuật cần thiết; việc lưu giữ, tải xuống, ẩn danh và xóa dữ liệu phải theo chính sách cụ thể của cơ sở.

### 10.3. Thông tin người học cần nhìn thấy

Một màn hình rõ ràng nên hiển thị:

- Hạn hiệu lực với ngày, giờ và múi giờ.
- Số lượt đã dùng và số lượt còn lại.
- Quy tắc chọn phiên bản.
- Mã, thời điểm và danh mục nội dung của từng lần nộp.
- Bản đang được chọn hoặc đã khóa để chấm.
- Lý do từ chối bằng ngôn ngữ có thể hành động.
- Điểm và nhận xét đang thuộc phiên bản nào.
- Ngoại lệ nào đang có hiệu lực và kênh yêu cầu hỗ trợ.

Ví dụ phản hồi: “Đã nhận V3 lúc 19:58 ngày 14/10/2026. Bạn đã dùng 3/3 lượt. V3 hiện là bản được chọn để chấm.”

Không dùng thông báo “Lưu thành công” cho cả lưu nháp lẫn nộp chính thức.

## 11. Các bất biến để kiểm chứng nghiệp vụ

Các bất biến sau áp dụng cho tình huống đã định nghĩa:

1. Không có lần nộp được chấp nhận nào thiếu định danh lần đăng ký và bài tập.
2. Nội dung một phiên bản đã chấp nhận không bị thay thế tại chỗ.
3. Số lần nộp được chấp nhận không vượt hạn mức hiệu lực, kể cả khi gửi đồng thời.
4. Một yêu cầu gửi lại không sinh thêm lần nộp.
5. Một yêu cầu bị từ chối không làm mất bản hợp lệ trước đó.
6. Mỗi đợt đánh giá có đúng một phiên bản được khóa cho một chủ thể nộp của BT02.
7. Hồ sơ chấm và nhận xét luôn chỉ ra phiên bản nội dung cụ thể.
8. Một kết quả đã công bố không bị ghi đè mất lịch sử.
9. Ngoại lệ chỉ tác động đến phạm vi và quyền đã được duyệt.
10. Phúc khảo không sửa nội dung bài nộp gốc.
11. Người học lại có lịch sử nộp tách theo lần đăng ký mới.
12. Quyết định trong hạn, hết lượt hoặc chọn bản phải giải thích được bằng chính sách có phiên bản.

### Các ca kiểm chứng trọng yếu

| Ca | Dữ kiện | Kết quả mong đợi |
|---|---|---|
| Thiếu thành phần | Có PDF, thiếu ZIP | Từ chối, không tăng lượt |
| Đúng biên hạn | Được chấp nhận lúc 20:00:00.000, còn lượt | Trong hạn |
| Qua biên hạn | Xác nhận chấp nhận mới chỉ có thể xảy ra lúc 20:00:00.001, không ngoại lệ | Không được chấp nhận |
| Tranh lượt cuối | Còn một lượt, hai yêu cầu khác nhau | Đúng một lần nộp mới được chấp nhận |
| Gửi lại sau hạn | Cùng mã yêu cầu đã thành công trước hạn | Trả biên nhận cũ, không nhận thêm lượt |
| Nội dung thay đổi nhưng dùng mã cũ | Yêu cầu đã gắn với V2 | Báo xung đột, V2 không đổi |
| Bản mới lỗi | V1 hợp lệ, yêu cầu sau bị từ chối | V1 tiếp tục được chọn |
| Xem trước rồi có bản mới | Giảng viên mở V1, sau đó V2 được chấp nhận trước khóa | Không công bố nhầm chấm nháp V1 |
| Gia hạn không thêm lượt | Đã dùng 3/3, chỉ được gia hạn | Vẫn không được nộp mới |
| Phúc khảo | Có kết quả công bố của V3 | Xem xét trên V3 và hồ sơ liên quan, giữ nguyên nội dung |
| Học lại | Có ENR mới ở lớp kỳ sau | Không tự mang lần nộp cũ sang |

Các ca biên thời gian phải dùng độ chính xác thực tế của hệ thống. Không so sánh một bên theo phút, một bên theo mili giây rồi kết luận khác nhau.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Báo nộp thành công khi thanh tải tệp đạt 100% | Nhầm lưu nháp với tiếp nhận; người học tưởng đã có bằng chứng trước hạn | Chỉ báo thành công khi có giao dịch chấp nhận và biên nhận. Sai: “Đã tải PDF = đã nộp”; đúng: “Đã nhận V2 cùng PDF + ZIP, mã và thời điểm rõ ràng” |
| Mỗi lần bấm gửi đều trừ một lượt | Không phân biệt yêu cầu mới, gửi lại và bị từ chối; người học mất quyền do lỗi mạng | Chỉ tăng lượt lúc chấp nhận lần mới; gửi lại cùng mã trả kết quả cũ; thiếu ZIP không tăng lượt theo BT02 |
| Chấm báo cáo mới nhất cùng ZIP tải về từ hôm trước | Chỉ lưu tệp hiện hành, không chốt danh mục; điểm không phản ánh một lần nộp thực tế | Khóa cả danh mục V3, nhận xét và điểm đều trỏ V3; không trộn BT02-V2-ZIP vào V3 |
| Hai cửa sổ đều được dùng lượt thứ ba | Kiểm tra lượt và ghi nhận rời nhau; vượt hạn mức 3/3 | Xét và ghi nhận lượt như một quyết định thống nhất; yêu cầu thắng nhận V3, yêu cầu còn lại nhận lý do hết lượt |
| Gia hạn tự động cho phép nộp lần thứ tư | Gộp quyền thời gian với quyền số lượt; vượt phạm vi quyết định | Lưu riêng hạn hiệu lực và tổng lượt hiệu lực; chỉ gia hạn thì người đã dùng 3/3 vẫn không được nộp mới |
| Cho báo cáo sửa trong phúc khảo thay bản đã chấm | Nhầm giải trình với nộp lại; mất căn cứ xem xét điểm gốc | Giữ báo cáo sửa trong hồ sơ phúc khảo, giữ V3 bất biến; chỉ tạo V4 nếu có quyết định cho nộp mới |
| Tra lịch sử bằng sinh viên + học phần rồi dùng bài kỳ trước | Thiếu lớp và lần đăng ký; học lại hoặc công nhận tín chỉ bị biến thành bài nộp giả | Ràng buộc đúng ENR của lớp kỳ hiện tại; lần học lại tách lịch sử, công nhận tín chỉ giữ căn cứ công nhận riêng |

## Bài thực hành

Các bài độc lập, đều dùng chính sách BT02 ở mục 3 trừ ngoại lệ được nêu rõ. Không cộng dồn lượt hoặc điểm giữa các bài.

### Bài 1. Phân loại thao tác và đếm lượt

Mai có ENR-MAI-01 trong WEB201-261-A, ban đầu chưa nộp BT02. Trước hạn, Mai lần lượt: lưu nháp; tải đủ PDF + ZIP vào vùng chuẩn bị; xác nhận REQ-M1 được chấp nhận tạo V1; gửi lại REQ-M1 cùng nội dung vì mất phản hồi; xác nhận REQ-M2 thiếu ZIP và bị từ chối; xác nhận REQ-M3 có bộ nội dung giống V1, được cảnh báo trùng nhưng vẫn chủ động nộp và được chấp nhận tạo V2.

Đầu ra: Lập bảng sáu sự kiện với mức tăng lượt, tổng lượt sau sự kiện, có tạo phiên bản hay không; xác định bản đang chọn và số lượt còn lại. Giải thích vì sao REQ-M1 gửi lại khác REQ-M3 dù nội dung giống nhau.

### Bài 2. Kiểm chứng biên hạn

An có ENR-AN-01 và Bình có ENR-BINH-01, mỗi người đã dùng 1/3 lượt, vẫn có quyền nộp và chuẩn bị đủ tệp. Không ai có ngoại lệ. Hệ thống có độ chính xác mili giây. Yêu cầu mới của An hoàn tất chấp nhận lúc 14/10/2026 20:00:00.000. Với Bình, thời điểm sớm nhất có thể hoàn tất chấp nhận yêu cầu mới là 20:00:00.001 cùng ngày. Sau đó Bình gửi lại mã yêu cầu đã tạo V1 trước hạn, đúng nội dung ban đầu.

Đầu ra: Ghi kết quả cho ba yêu cầu, tổng lượt của từng người và bằng chứng thời gian phải lưu. Phân biệt yêu cầu mới qua hạn với truy xuất lại kết quả của giao dịch cũ.

### Bài 3. Mở lại sau công bố mà không mất lịch sử

Vy có ENR-VY-01, đã nộp 3/3 lượt; V3 đã được chấm, công bố 7,0 với BT02-RUBRIC-v3 trong BT02-EVAL-VY-01. Quyết định EX-VY-A chỉ gia hạn đến 15/10/2026 12:00, không thêm lượt. Sau đó người có thẩm quyền duyệt EX-VY-B thay thế EX-VY-A, giữ cùng hạn, tăng tổng lượt lên 4 và cho phép đánh giá lại trên bản mới nhất, chỉ thay điểm cũ sau duyệt/công bố. Vy nộp trọn bộ V4 được chấp nhận lúc 11:00 ngày 15/10; đợt nhận mở lại đóng lúc 12:00, không còn giao dịch treo.

Đầu ra: Quyết định Vy có được nộp sau từng ngoại lệ; lập chuỗi tiếp nhận V4 → khóa → chấm → duyệt → công bố, chỉ ra khi nào điểm 7,0 còn hiệu lực và các liên kết phải giữ với hồ sơ cũ. Không tự giả định điểm V4.

### Bài 4. Tranh lượt cuối, mất phản hồi và phúc khảo

Dùng toàn bộ chính sách BT02 đã nêu. Hà cũng học lớp WEB201-261-A, có lần đăng ký ENR-HA-01 và đã có hai lần nộp được chấp nhận: V1 và V2. Không có ngoại lệ.

Ngày 14/10/2026 xảy ra các sự kiện sau:

1. Cửa sổ A gửi yêu cầu REQ-A với bộ nội dung mới. Máy chủ chấp nhận lúc 19:59:59.800 và cấp V3.
2. Cửa sổ B gửi yêu cầu REQ-B với bộ nội dung khác. Khi kiểm tra để chấp nhận lúc 19:59:59.850, hạn mức đã được REQ-A sử dụng hết.
3. Phản hồi REQ-A bị mất. Lúc 20:01, Hà gửi lại REQ-A với đúng nội dung ban đầu.
4. Lúc 20:05, hệ thống khóa bản để chấm.
5. Sau công bố điểm, Hà yêu cầu phúc khảo và đính kèm một báo cáo đã sửa.

Hãy xác định:

- Có bao nhiêu lần nộp được chấp nhận? REQ-B có tạo V4 không?
- Lần gửi lại lúc 20:01 phải được xử lý thế nào?
- Phiên bản nào được khóa để chấm?
- Có được dùng báo cáo sửa trong phúc khảo thay cho báo cáo đã chấm không?
- Cần giữ những bằng chứng nào để giải thích quyết định?

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Bảng kết quả:

| Sự kiện | Tăng lượt | Tổng lượt đã dùng | Phiên bản mới |
|---|---|---|---|
| Lưu nháp | 0 | 0 | Không |
| Tải đủ tệp vào vùng chuẩn bị | 0 | 0 | Không |
| REQ-M1 được chấp nhận | 1 | 1 | V1 |
| Gửi lại REQ-M1 | 0 | 1 | Không, trả V1 |
| REQ-M2 bị từ chối | 0 | 1 | Không |
| REQ-M3 được chấp nhận | 1 | 2 | V2 |

V2 đang được chọn, còn 1 lượt. REQ-M1 gửi lại là cùng giao dịch; REQ-M3 là giao dịch mới được chủ động xác nhận nên vẫn dùng lượt theo chính sách, dù giá trị băm nội dung có thể giống V1.

**Bài 2.** An được nhận V2, dùng 2/3 lượt vì mốc chấp nhận bằng hạn được tính trong hạn. Bình không được nhận lần mới, vẫn dùng 1/3; không tạo V2 vì thời điểm chấp nhận sẽ vượt hạn. Gửi lại yêu cầu đã tạo V1 của Bình trả biên nhận V1, vẫn 1/3 vì không phải tiếp nhận lần mới. Lưu mã yêu cầu, kết quả, thời điểm máy chủ theo cùng múi giờ/độ chính xác, hạn hiệu lực, chính sách và biên nhận V1 để giải thích ba quyết định.

**Bài 3.** EX-VY-A không cho nộp thêm vì 3/3 lượt đã dùng hết. Sau EX-VY-B, Vy có tổng 4 lượt và hạn mới nên V4 lúc 11:00 được nhận, dùng 4/4. Sau 12:00 và xử lý xong giao dịch, tạo BT02-EVAL-VY-02 khóa V4, chấm bằng BT02-RUBRIC-v3, duyệt rồi công bố kết quả theo quyết định; không suy ra điểm số V4. Điểm 7,0 của V3 còn hiệu lực trong khi chờ, chỉ được thay khi kết quả mới được duyệt/công bố. Giữ cả EX-VY-A và quan hệ bị thay thế bởi EX-VY-B, biên nhận V4, bản khóa V3/V4, phiếu chấm cũ/mới và quan hệ thay thế kết quả để không mất căn cứ điểm ban đầu.

**Bài 4.** Đối chiếu năm yêu cầu trong đề:

1. Có tổng cộng **3 lần nộp được chấp nhận**. REQ-B bị từ chối do hết lượt và không tạo V4.
2. REQ-A gửi lại phải trả biên nhận của V3. Không được từ chối truy xuất kết quả cũ chỉ vì hiện tại đã quá hạn; cũng không tạo một lần nộp mới.
3. V3 được khóa theo quy tắc bản được chấp nhận mới nhất vì REQ-B không phải bản được tiếp nhận.
4. Báo cáo sửa đính kèm là tài liệu của yêu cầu phúc khảo, không thay nội dung V3. Muốn nhận bài làm mới phải có quyết định cho nộp mới theo quy trình riêng.
5. Cần giữ lịch sử V1–V3, mã yêu cầu, thời điểm và kết quả tiếp nhận, bằng chứng toàn vẹn nội dung, chính sách áp dụng, quyết định khóa V3, bộ tiêu chí, hồ sơ chấm, kết quả công bố và hồ sơ phúc khảo. Bộ bằng chứng này nối được quyết định tiếp nhận tới nội dung và điểm bị đề nghị xem xét.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao giá trị băm tệp không thay thế được mã yêu cầu nộp bài?
2. Với bài nhóm, vì sao phải chốt danh sách thành viên có hiệu lực thay vì lấy danh sách hiện tại khi tính điểm?
3. “Bản hợp lệ mới nhất” khác “bản có điểm cao nhất” ở căn cứ lựa chọn nào?
4. Nếu cơ sở khác dùng thời điểm nhận yêu cầu đầy đủ để xét hạn, có thể dùng nguyên quy tắc BT02 mà không chỉnh sửa không? Vì sao?
5. Công nhận tín chỉ có nên tạo một bài nộp và điểm bài tập giả để bảng điểm học phần đủ dữ liệu không?
6. Nếu kiểm tra tệp bất đồng bộ, vì sao “đang kiểm tra” không nên được hiển thị như “đã chấp nhận”?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Giá trị băm xác định sự toàn vẹn/đồng nhất nội dung; mã yêu cầu xác định giao dịch. Hai lần nộp mới có thể có cùng nội dung, còn gửi lại một giao dịch phải trả lại cùng kết quả mà không tạo lượt mới.
2. Thành viên có thể gia nhập hoặc rời nhóm sau hạn. Chốt tập thành viên có hiệu lực làm căn cứ phân bổ kết quả giúp không chuyển điểm cho người không thuộc nhóm tại thời điểm được chính sách quy định; vẫn cần lưu người thực hiện thao tác nộp.
3. Bản mới nhất dựa vào thứ tự chấp nhận; điểm cao nhất dựa vào các kết quả chấm đủ điều kiện so sánh. BT02 dùng cách thứ nhất nên một bản nộp mới chất lượng kém vẫn thay bản cũ trước khóa, không tự ưu tiên điểm tốt hơn.
4. Không. Mốc xét hạn và xử lý hàng đợi đã khác; phải mô tả lại khi nào yêu cầu được xem là đầy đủ, trạng thái chờ và ảnh hưởng đến khóa chấm để không bác hoặc nhận sai quyền lợi của người học.
5. Không. Kết quả công nhận có căn cứ và quyết định riêng, không chứng minh người học đã làm BT02 ở lớp hiện tại. Tạo bài nộp giả sẽ làm sai lịch sử đánh giá và lẫn công nhận tín chỉ với thực học.
6. Kết quả kiểm tra có thể thất bại nên chưa thể cam kết đã nhận bài. Cần chính sách riêng cho mốc xét hạn, giữ/giải phóng lượt, bản được chọn và điều kiện khóa khi còn yêu cầu treo; chính sách đồng bộ BT02 không tự giải quyết các điểm đó.

</details>

## Checklist nghiệm thu

- [ ] Mỗi biên nhận xác định đúng cơ sở, lớp học phần, lần đăng ký và bài tập; dữ liệu học lại không trộn lần đăng ký cũ.
- [ ] Bản nháp, tải tệp, yêu cầu gửi và lần được chấp nhận có nhãn riêng; chỉ trường hợp cuối mới tăng lượt theo BT02.
- [ ] Mỗi lần được chấp nhận chốt đủ PDF + ZIP với tham chiếu nội dung bất biến và bằng chứng toàn vẹn, không chỉ lưu tên tệp.
- [ ] Kiểm thử đúng biên hạn và sau biên bằng cùng múi giờ, độ chính xác và mốc chấp nhận đã công bố.
- [ ] Kiểm thử hai yêu cầu khác nhau tranh lượt cuối cho kết quả đúng một lần mới được nhận, không xóa ngầm bản còn lại.
- [ ] Gửi lại cùng mã/cùng nội dung trả kết quả cũ; cùng mã/khác nội dung báo xung đột; cả hai không tăng lượt.
- [ ] Yêu cầu bị từ chối có lý do và dấu vết, không xóa bản hợp lệ đang được chọn.
- [ ] Hồ sơ khóa chỉ được tạo khi đóng nhận và xử lý xong giao dịch liên quan; điểm, nhận xét và bộ tiêu chí gắn đúng bản khóa.
- [ ] Ngoại lệ lưu riêng hạn, hạn mức, người duyệt, phạm vi và phiên bản chính sách của chương trình theo khóa/cơ sở; gia hạn không tự thêm lượt.
- [ ] Chấm lại, mở lại và phúc khảo giữ nội dung gốc, điểm cũ, quyết định và quan hệ thay thế; chỉ kết quả được công bố mới thay kết quả đang hiệu lực.
- [ ] Phân quyền chỉ cho người được giao xem/chấm đúng lớp và bản khóa; người học chỉ thấy hồ sơ thuộc quyền mình, không lộ bài của người khác.

## Kết luận

Quản lý nộp bài nhiều lần cần nối liền ba quyết định: **bài nào được nhận, bản nào được chọn và nội dung nào thực sự được chấm**.

Một thiết kế nghiệp vụ đáng tin cậy giữ được nội dung bất biến của mỗi lần nộp, áp dụng đúng chính sách có phiên bản, xử lý nhất quán lượt cuối và việc gửi lại, đồng thời truy nguyên được mọi thay đổi sau công bố. Khi đó, người học và cơ sở đào tạo có thể cùng kiểm chứng vì sao một phiên bản được dùng làm căn cứ đánh giá.

## Tài liệu tham khảo

Các nguồn sau dùng để đối chiếu khái niệm và lựa chọn cấu hình sản phẩm, không biến tùy chọn của một LMS thành quy chế bắt buộc của cơ sở. Khi triển khai phải đối chiếu đúng phiên bản tài liệu và chính sách đang có hiệu lực; BT02 vẫn là tình huống giả lập của bài.

1. **Moodle Documentation — Assignment settings, Assignment activity** — [Trang tài liệu chính thức Moodle](https://docs.moodle.org/).
   Tra cứu cấu hình tiếp nhận, nộp lại, số lượt và quy trình chấm của hoạt động Assignment để phân biệt quyền nộp lại với trạng thái chấm.
2. **Canvas Instructor Guide — Assignments, submission attempts và SpeedGrader** — [Cộng đồng và tài liệu chính thức Canvas](https://community.canvaslms.com/).
   Tra cứu cách xem lịch sử lần nộp và nội dung được chọn để đánh giá; đối chiếu nhu cầu hiển thị rõ bản đang xem thay vì chỉ tên tệp.
3. **1EdTech — LTI Assignment and Grade Services 2.0, các phần Scores và Results** — [Trang chính thức 1EdTech](https://www.1edtech.org/).
   Tra cứu mô hình trao đổi điểm/kết quả khi tích hợp công cụ đánh giá với LMS; cần giữ liên kết nội bộ với phiên bản đã chấm vì việc trao đổi điểm không thay thế hồ sơ bằng chứng nộp bài.
