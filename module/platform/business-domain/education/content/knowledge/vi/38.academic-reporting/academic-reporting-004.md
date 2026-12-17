# Tình hình hoàn thành đánh giá và trả điểm

> **Trọng tâm bài học:** Đo riêng việc chốt kết quả, trả điểm lần đầu và tuân thủ thời hạn trên đúng tập nghĩa vụ của từng lần đăng ký. **Nguyên tắc cốt lõi:** Một con số chỉ được dùng để điều phối khi truy được mẫu số, nguồn xác nhận và phiên bản thời hạn; dữ liệu chưa biết không được biến thành việc đã hoàn thành hoặc chưa hoàn thành chắc chắn.

## Mục tiêu học tập

- Phân biệt tiến độ chốt kết quả, công bố lần đầu và hiệu lực của kết quả sau điều chỉnh.
- Xác lập tập nghĩa vụ theo lần đăng ký, thành phần bắt buộc và chính sách của chương trình áp dụng cho khóa.
- Tính tỷ lệ trả điểm, tỷ lệ đúng hạn, số đã trả trễ và số tồn đọng với đúng tập mẫu số.
- Kiểm chứng ngày biên, sự kiện công bố lặp, gia hạn và dữ liệu bổ sung muộn mà không mất lịch sử.
- Thiết kế đầu ra đối soát cùng danh sách việc có chủ xử lý, không biến báo cáo thành đường bỏ qua duyệt điểm.

## 1. Báo cáo này phải trả lời điều gì?

Trong quản lý đào tạo, “đã thi”, “đã chấm”, “đã duyệt điểm” và “người học đã xem được kết quả” là những mốc khác nhau. Nếu báo cáo gộp chúng thành một cột “hoàn thành”, phòng đào tạo có thể tưởng rằng một lớp đã trả điểm trong khi điểm vẫn nằm ở bản nháp của giảng viên.

Bài này thuộc chương **Báo cáo đào tạo** của miền nghiệp vụ **BUSINESS_DOMAIN_EDUCATION**. Trọng tâm là phân tích tình hình thực hiện đánh giá và công bố kết quả, nối dữ liệu tổ chức thi, quản lý điểm với kỳ học, lớp học phần, lần đăng ký và chương trình áp dụng cho từng khóa. Không trình bày lại kỹ thuật BA cơ bản, không xem đây là báo cáo tỷ lệ đỗ hay báo cáo xét tốt nghiệp.

Báo cáo cần giúp từng bên ra quyết định:

| Người sử dụng | Câu hỏi cần trả lời | Hành động có thể thực hiện |
|---|---|---|
| Phòng đào tạo | Còn bao nhiêu nghĩa vụ đánh giá chưa có kết quả được duyệt? | Điều phối xử lý, xác minh hồ sơ hoãn thi và các ngoại lệ |
| Trưởng bộ môn | Điểm đang tắc ở chấm, rà soát hay duyệt? | Giao người xử lý đúng công đoạn |
| Đơn vị công bố điểm | Điểm đã duyệt nhưng chưa đến được người học ở đâu? | Xử lý lịch công bố, quyền truy cập hoặc lỗi phát hành |
| Cán bộ học vụ | Trường hợp nào đã quá hạn trả điểm theo chính sách áp dụng? | Theo dõi nghĩa vụ trễ, không suy diễn từ hạn chung của cả lớp |
| Đơn vị xét điều kiện học tiếp | Kết quả nào có hiệu lực để kiểm tra tiên quyết? | Phân biệt điểm đã công bố, điểm đang phúc khảo và kết quả đã thay thế |

Một báo cáo hữu ích phải tách được ba vấn đề: **khối lượng còn lại, tuân thủ thời hạn và độ tin cậy của dữ liệu**.

> Toàn bộ cơ sở đào tạo, mã chính sách, ngày tháng và số liệu minh họa dưới đây là giả định học tập. Khi triển khai, phải thay bằng quy chế, quyết định và lịch áp dụng của chính cơ sở đào tạo; không coi ví dụ là quy định học vụ chung.

## 2. Chốt phạm vi và đơn vị đếm trước khi đặt chỉ số

### 2.1. Phân biệt các đối tượng dễ bị gộp

| Đối tượng | Ý nghĩa trong báo cáo | Sai lệch nếu dùng thay đối tượng khác |
|---|---|---|
| Học phần | Đơn vị kiến thức trong chương trình, có mã và đề cương theo phiên bản | Tổng hợp theo mã học phần có thể che một lớp chậm trả điểm |
| Lớp học phần | Một lần mở dạy học phần trong kỳ, có giảng viên và người học đăng ký | Không đồng nhất với một lần thi hoặc một bảng điểm duy nhất |
| Kỳ học | Khung quản lý mở lớp và đăng ký | Kết quả của kỳ có thể được công bố sau ngày kết thúc kỳ |
| Lần đăng ký học phần | Một lần người học đăng ký và được xác nhận học một lớp học phần | Học lại không được ghi đè lên lần đăng ký trước |
| Thành phần đánh giá | Ví dụ quá trình, thực hành, cuối kỳ, theo đề cương áp dụng | Hoàn thành điểm quá trình không có nghĩa đã hoàn thành cả học phần |
| Lần thi/lần thực hiện đánh giá | Sự kiện thực hiện cụ thể: thi chính thức, thi hoãn, thi lại nếu chính sách cho phép | Người có hai lần thi không mặc nhiên tạo hai người học trong mẫu số |
| Phiên bản kết quả | Bản nháp, bản được duyệt, bản công bố, bản điều chỉnh có quan hệ thay thế | Đếm các phiên bản như các kết quả độc lập làm tăng thành tích giả |

Đối với đồ án, bài tập hoặc đánh giá liên tục, “lần thực hiện đánh giá” không nhất thiết là một ca thi tập trung. Mô hình báo cáo vẫn cần nhận diện lần thực hiện và kết quả tương ứng.

### 2.2. Đơn vị cơ sở: nghĩa vụ đánh giá

Trong bài, **một nghĩa vụ đánh giá** là yêu cầu phải có kết quả cho:

**một lần đăng ký hợp lệ × một thành phần đánh giá bắt buộc theo phiên bản đề cương/chính sách áp dụng**.

Mỗi nghĩa vụ có mã ổn định. Các lần thực hiện và phiên bản kết quả gắn vào mã đó. Một lần thi hoãn thay cho lần thi chưa thực hiện không tự nhân đôi nghĩa vụ. Nếu chính sách quy định một kỳ đánh giá bổ sung là nghĩa vụ độc lập, phải mô hình hóa riêng và nêu rõ cách tính.

Ví dụ một lần đăng ký có hai thành phần bắt buộc, quá trình và cuối kỳ, sẽ có hai nghĩa vụ. Báo cáo theo nghĩa vụ có thể đạt 50% khi đã chốt một thành phần; báo cáo theo lần đăng ký vẫn chưa được coi là hoàn tất toàn bộ đánh giá.

Cần công bố rõ báo cáo đang đếm:

- Nghĩa vụ đánh giá, để nhận diện công đoạn tồn đọng.
- Lần đăng ký, để biết bao nhiêu hồ sơ đã đủ toàn bộ thành phần.
- Lớp học phần, để biết bao nhiêu lớp không còn nghĩa vụ chưa xử lý.
- Người học phân biệt, để biết số người chịu ảnh hưởng, không cộng dồn một người ở nhiều lớp.

Các số này phục vụ những câu hỏi khác nhau, không dùng thay nhau. Trong ví dụ tính toán ở mục 7, mọi tỷ lệ chính đều đếm **nghĩa vụ cuối kỳ**, không đếm toàn bộ đánh giá của học phần.

## 3. Gắn phạm vi với cơ sở đào tạo và phiên bản chính sách

Giả sử Cơ sở đào tạo Minh Sơn, viết tắt MS, dùng bộ quy tắc minh họa sau:

| Thành phần cấu hình | Giá trị giả định |
|---|---|
| Cơ sở áp dụng | MS |
| Kỳ báo cáo | HK2027-1 |
| Chương trình áp dụng | CT-DL-K2025.v2 cho khóa K2025 |
| Đề cương học phần | TK201.v3, gồm quá trình 40% và cuối kỳ 60% |
| Chính sách đánh giá | MS-DG-2027.1, hiệu lực từ 01/01/2027 cho phạm vi được quyết định áp dụng |
| Chính sách công bố/phúc khảo | MS-CBPK-2027.1 |
| Múi giờ hiển thị, so hạn | Asia/Ho_Chi_Minh, UTC+07:00 |

Trong ví dụ, MS-DG-2027.1 coi một nghĩa vụ **đã chốt kết quả lần đầu** khi có kết quả hợp lệ được phê duyệt. Kết quả không đạt vẫn có thể đã chốt. Một trường hợp vắng không phép đã được xác minh, duyệt kết quả 0 theo chính sách giả định cũng được tính là đã xử lý kết quả; điều đó không có nghĩa người học đã dự thi hoặc đạt học phần.

MS-CBPK-2027.1 quy định:

1. Mỗi nghĩa vụ có thời hạn công bố được giao từ kế hoạch đánh giá.
2. Gia hạn chỉ thay thời hạn đang có hiệu lực khi có quyết định được phê duyệt.
3. Công bố không muộn hơn thời hạn đang áp dụng được coi là đúng hạn.
4. Thời điểm trả điểm là lúc kết quả được công bố thành công và người học thuộc đối tượng được phép truy cập. Không dùng thời điểm gửi lệnh công bố.
5. Mở phúc khảo không xóa sự kiện trả điểm lần đầu. Kết quả hiện hành và tiến độ phúc khảo được theo dõi riêng.

Đây là **định nghĩa cho báo cáo minh họa**. Cơ sở khác có thể định nghĩa hoàn thành, thời hạn, hiệu lực điểm trong thời gian phúc khảo hoặc cách xử lý vắng thi khác.

Một bản ghi chỉ mang nhãn “theo quy chế hiện hành” là chưa đủ truy vết. Báo cáo cần lưu mã phiên bản, căn cứ áp dụng và hạn đã xác lập. Khi thay chính sách giữa kỳ, cần biết nhóm nào giữ quy tắc cũ, nhóm nào chuyển sang quy tắc mới, quyết định chuyển tiếp có hiệu lực từ khi nào.

Không được dùng chương trình mới nhất của học phần để suy lại nghĩa vụ của mọi khóa. Khóa K2025 và K2026 có thể dùng hai đề cương, hai tập thành phần đánh giá hoặc quy tắc học lại khác nhau.

## 4. Từ danh sách đăng ký đến tập nghĩa vụ cần báo cáo

Mẫu số không phải là toàn bộ dòng có trong bảng đăng ký. Cần xác định tại thời điểm chốt:

1. Lần đăng ký nào đã được xác nhận và thuộc phạm vi kỳ, cơ sở, chương trình?
2. Lần đăng ký nào đã hủy, rút hoặc không còn nghĩa vụ đánh giá theo quyết định có hiệu lực?
3. Thành phần nào bắt buộc theo đề cương của lần đăng ký đó?
4. Có miễn đánh giá, công nhận tín chỉ hoặc thay thế học phần được duyệt không?
5. Có nghĩa vụ được chuyển lịch, đổi lần thực hiện hoặc đang xử lý ngoại lệ không?

### Các tình huống đầu nguồn ảnh hưởng trực tiếp đến mẫu số

| Tình huống | Kiểm chứng nghiệp vụ cần có | Cách phản ánh trong báo cáo đánh giá |
|---|---|---|
| Chưa đạt tiên quyết | Dùng chương trình áp dụng cho khóa và kết quả có hiệu lực khi xét đăng ký | Không tự coi hồ sơ tạm giữ là đăng ký đã xác nhận; nếu đã xác nhận rồi mới phát hiện sai, đưa vào ngoại lệ chờ quyết định |
| Trùng lịch học/thi | So lịch đúng lần đăng ký và lần thực hiện, kèm quyết định xử lý xung đột | Trùng lịch không tự miễn nghĩa vụ hoặc tự tạo thêm kết quả |
| Hai người tranh suất cuối | Dựa vào kết quả xác nhận chỗ cuối cùng, không dựa vào số yêu cầu gửi vào | Chỉ người nhận chỗ hợp lệ tạo nghĩa vụ; người chưa được xác nhận không làm phình mẫu số |
| Danh sách chờ | Kiểm tra thời điểm được chuyển thành đăng ký chính thức | Chưa được nhận vào lớp thì chưa tính như người phải được trả điểm của lớp |
| Học lại | Xác định lần đăng ký mới và phiên bản chương trình/chính sách học lại được áp dụng | Giữ riêng lần đăng ký cũ; không ghi đè lịch sử trễ của lần trước |
| Hoãn thi | Có quyết định, lần thi thay thế và thời hạn có hiệu lực | Giữ mã nghĩa vụ nếu chỉ chuyển lần thực hiện; theo dõi hạn gốc và hạn điều chỉnh |
| Công nhận tín chỉ | Có quyết định, phạm vi học phần/thành phần được công nhận và ngày hiệu lực | Không giả lập một lần thi hoặc điểm giảng viên đã chấm; nếu nghĩa vụ được miễn, loại có căn cứ khỏi tập phải đánh giá |
| Phúc khảo | Liên kết yêu cầu với đúng kết quả, lần thi và lần đăng ký | Không tạo thêm một nghĩa vụ học phần chỉ vì có đơn phúc khảo |

Ví dụ, người học K2025 được công nhận TK201 theo quyết định phù hợp CT-DL-K2025.v2 có thể không còn nghĩa vụ cuối kỳ ở lớp đang xét. Hồ sơ chỉ mới nộp đề nghị công nhận thì chưa đủ căn cứ để loại. Nếu chỉ công nhận một thành phần, không được miễn cả học phần.

Việc phát hiện đăng ký sai điều kiện không cho phép báo cáo âm thầm xóa nghĩa vụ. Cần phản ánh trạng thái ngoại lệ và chờ quyết định từ bên có thẩm quyền. Như vậy, báo cáo không trở thành công cụ “làm sạch số” bằng cách loại các hồ sơ khó.

## 5. Tách tiến độ đánh giá, trả điểm và xử lý sau công bố

### 5.1. Hai trục trạng thái độc lập

Một trục theo dõi công việc đánh giá:

**Chưa đến đợt → chờ thực hiện → đã thực hiện/chờ kết quả → đã nhập kết quả → chờ rà soát → chờ phê duyệt → đã chốt kết quả.**

Một trục theo dõi công bố:

**Chưa đủ điều kiện công bố → đủ điều kiện/chờ công bố → công bố thành công → thu hồi hoặc thay thế nếu có quyết định.**

Không nhất thiết mọi thành phần đều đi qua một quy trình giống nhau. Bài tập có thể không có ca thi; một chính sách có thể yêu cầu hai vòng duyệt. Trạng thái báo cáo phải ánh xạ từ quy trình thực tế, không ép tất cả vào nhãn “đã thi”.

| Tình trạng thực tế | Đã chốt kết quả lần đầu? | Đã trả điểm lần đầu? | Việc còn lại |
|---|---:|---:|---|
| Có điểm nháp, chưa duyệt | Không | Không | Rà soát/phê duyệt |
| Kết quả đã duyệt, chưa công bố | Có | Không | Công bố |
| Kết quả công bố thành công | Có | Có | Theo dõi điều chỉnh nếu phát sinh |
| Gửi lệnh công bố nhưng hệ thống trả lỗi | Có, nếu phê duyệt vẫn hợp lệ | Không | Xử lý lỗi và xác nhận lại |
| Đã công bố, đang phúc khảo | Có ở tiến độ lần đầu | Có ở tiến độ lần đầu | Theo dõi tiến độ phúc khảo, hiệu lực hiện hành theo chính sách |
| Điểm công bố bị thu hồi | Lịch sử có thể đã chốt | Lịch sử đã công bố không bị xóa | Cờ thu hồi, tình trạng kết quả hiện hành và nghĩa vụ tái công bố |

“Đã trả điểm lần đầu” là chỉ số lịch sử. “Đang có kết quả hợp lệ cho người học sử dụng” là chỉ số hiện trạng. Một bản công bố bị thu hồi có thể làm chỉ số hiện trạng giảm nhưng không được xóa dấu vết lần công bố trước.

### Sơ đồ từ nguồn đánh giá đến báo cáo có thể xử lý

```mermaid
flowchart TD
    A["Chọn cơ sở, kỳ, chương trình và mốc chốt"] --> B["Chọn lần đăng ký và thành phần bắt buộc"]
    B --> C["Xác lập nghĩa vụ cùng quyết định miễn hoặc thay thế"]
    C --> D["Nhận phiên bản kết quả và sự kiện công bố"]
    D --> E{"Đủ nguồn, hạn và quan hệ phiên bản?"}
    E -->|Chưa đủ| F["Ghi ngoại lệ dữ liệu và chủ xác minh"]
    E -->|Đã đủ| G["Chọn kết quả duyệt và công bố lần đầu"]
    G --> H["Tính tập đến hạn, đúng hạn, trễ và tồn đọng"]
    H --> I["Đối soát khối lượng và mẫu số"]
    I --> J{"Các nhóm khớp và truy vết được?"}
    J -->|Không| F
    F -->|Có bổ sung hợp lệ| D
    J -->|Có| K["Giữ bản nguồn, chính sách và mã báo cáo"]
    K --> L["Bàn giao chỉ số cùng danh sách công việc"]
    L --> M{"Có dữ liệu mới sau bản chốt?"}
    M -->|Có| N["Lập bản cập nhật hoặc điều chỉnh, giữ bản cũ"]
    N --> D
    M -->|Không| O["Tiếp tục theo dõi đúng công đoạn"]
```

Sơ đồ không trao quyền duyệt hoặc công bố điểm cho người xem báo cáo. Khi thiếu nguồn, có thể phát hành phần đã xác minh kèm cảnh báo theo quy trình, nhưng không tô toàn bộ phạm vi là đã hoàn tất.

### 5.2. Không đồng nhất với đạt chuẩn học tập

Cần phân biệt:

- **Hoàn thành xử lý đánh giá:** đã có kết quả được duyệt theo định nghĩa báo cáo.
- **Thực sự tham gia đánh giá:** có minh chứng dự thi/nộp bài phù hợp.
- **Đạt thành phần hoặc học phần:** thỏa điều kiện học thuật và cách tính điểm.
- **Đủ kết quả để xét học tiếp/tốt nghiệp:** thỏa quy định của chương trình và cơ sở.

Không dùng tỷ lệ đã chốt điểm để tuyên bố tỷ lệ đạt. Không coi điểm 0 là thiếu dữ liệu; cũng không tự chuyển mọi ô trống thành 0. Vắng có phép, vắng chưa xác minh, hoãn thi và chưa nhập điểm cần những mã trạng thái riêng.

### 5.3. Phúc khảo và điều chỉnh

Một yêu cầu phúc khảo cần có hạn tiếp nhận, hạn xử lý, người chịu trách nhiệm và kết quả giải quyết theo phiên bản chính sách. Những hạn này độc lập với hạn trả điểm lần đầu.

Báo cáo nên có hai nhóm chỉ số:

- Tiến độ đánh giá/công bố lần đầu.
- Hồ sơ phúc khảo/điều chỉnh đang mở, đã giải quyết, quá hạn và tình trạng công bố kết quả sau điều chỉnh.

Không đếm người học hai lần trong tỷ lệ trả điểm chỉ vì đã công bố cả bản đầu và bản sau phúc khảo. Khi kết quả mới có hiệu lực, cần biết nó thay thế bản nào; khi phúc khảo không đổi điểm, hồ sơ vẫn cần trạng thái kết thúc rõ ràng.

## 6. Hợp đồng dữ liệu cho chỉ số

Để mỗi con số có thể giải thích được, bản chi tiết tối thiểu cần các nhóm trường sau:

| Nhóm | Trường/ngữ nghĩa cần có |
|---|---|
| Phạm vi đào tạo | Cơ sở, đơn vị quản lý lớp, kỳ, khóa, chương trình áp dụng, phiên bản đề cương |
| Định danh | Mã học phần, lớp học phần, lần đăng ký, nghĩa vụ, thành phần, lần thực hiện |
| Quy tắc | Mã chính sách, căn cứ áp dụng, thời hạn gốc, thời hạn có hiệu lực, quyết định gia hạn/miễn |
| Tiến độ | Trạng thái đánh giá, kết quả được duyệt, mốc duyệt lần đầu, trạng thái công bố |
| Công bố | Mốc công bố thành công lần đầu, mốc công bố phiên bản hiện hành, phạm vi người được xem |
| Sau công bố | Phiên bản kết quả, liên kết thay thế/thu hồi, hồ sơ phúc khảo, trạng thái hiệu lực |
| Truy vết | Thời điểm sự kiện, thời điểm hệ thống nhận sự kiện, nguồn dữ liệu, thời điểm chốt báo cáo |
| Xử lý tồn đọng | Đơn vị/người phụ trách hiện tại, nguyên nhân, bước kế tiếp, hạn xử lý |

Các khóa định danh phải đủ để tránh nối nhiều phiên bản điểm với nhiều lần thi thành tích Descartes. Trước khi tổng hợp, rút về **một dòng cho mỗi nghĩa vụ** theo quy tắc phiên bản; không dùng phép loại trùng tùy tiện để che một phép nối sai.

Báo cáo cần nêu hai thời điểm:

- **Có hiệu lực tại:** trạng thái nghiệp vụ tại mốc được hỏi.
- **Dữ liệu đã biết đến:** những sự kiện hệ thống đã nhận trước mốc dựng báo cáo.

Ví dụ, quyết định gia hạn có hiệu lực từ 17/04 nhưng đến 21/04 mới được nhập. Bản báo cáo phát hành ngày 20/04 không thể được mô tả là đã biết quyết định đó. Nếu dựng lại sau ngày 21/04, phải ghi rõ đây là bản hồi dựng có dữ liệu bổ sung hoặc bản điều chỉnh, không âm thầm thay bản đã gửi.

Trạng thái “không rõ” phải hiện thành hàng ngoại lệ hoặc số lượng chưa xác định. Không tự đưa tất cả vào nhóm đúng hạn hoặc loại ra để tăng tỷ lệ. Thiếu hạn công bố thì chưa kết luận tuân thủ SLA, dù vẫn xác định được đã công bố hay chưa.

## 7. Sản phẩm mẫu: báo cáo Minh Sơn từ tập nghĩa vụ đến việc cần xử lý

### 7.1. Các tập hợp cần định nghĩa

Với thời điểm chốt T và phạm vi đã chọn:

- **E:** tập nghĩa vụ thuộc phạm vi và còn nghĩa vụ theo các quyết định có hiệu lực tại T.
- **A:** nghĩa vụ trong E đã có kết quả được phê duyệt lần đầu không muộn hơn T.
- **P:** nghĩa vụ trong E đã công bố thành công lần đầu không muộn hơn T.
- **D:** nghĩa vụ trong E có thời hạn công bố xác định và thời hạn đó nhỏ hơn T, tức đã qua mốc hạn.
- **O:** nghĩa vụ trong D đã công bố lần đầu không muộn hơn thời hạn áp dụng cho nghĩa vụ đó.
- **B:** nghĩa vụ đã đến hạn nhưng chưa công bố, tức D trừ P.
- **L:** nghĩa vụ đã công bố lần đầu sau thời hạn áp dụng, trong tập D.

Trong các tỷ lệ dưới đây, nhóm “đã đến hạn” dùng tập D đã qua mốc hạn. Nếu T trùng đúng thời hạn, nghĩa vụ vừa chạm hạn chưa được đưa vào D; công bố đúng tại hạn vẫn là đúng hạn. Giao diện có thể hiển thị riêng nhóm vừa chạm hạn để tránh gắn cờ quá hạn sớm.

Mọi so sánh thời gian dùng cùng múi giờ/quy ước. Với báo cáo tuân thủ, hạn áp dụng phải được xác định từ quyết định có hiệu lực, không lấy một cột “hạn mới nhất” không có lịch sử. Gia hạn được duyệt sau khi đã vi phạm có xóa vi phạm trước đó hay không là câu hỏi chính sách riêng, không do phép tính tự quyết định.

| Chỉ số | Công thức | Ý nghĩa và giới hạn |
|---|---|---|
| Hoàn thành xử lý đánh giá lần đầu | số A / số E | Không phải tỷ lệ đạt học phần |
| Đã trả điểm lần đầu | số P / số E | Cho biết tiến độ của toàn bộ phạm vi, kể cả chưa đến hạn |
| Đã trả điểm trong nhóm đến hạn | số (P giao D) / số D | Không phân biệt đúng hạn/trễ trong số đã trả |
| Trả điểm đúng hạn | số O / số D | Bao gồm cả nghĩa vụ chưa trả trong mẫu số đến hạn |
| Tồn đọng quá hạn | số B | Khối lượng đã đến hạn nhưng chưa trả |
| Đã trả trễ | số L | Không còn trong tồn đọng, nhưng vẫn vi phạm thời hạn |
| Còn phải trả | số (E trừ P) | Gồm tồn đọng quá hạn và việc chưa đến hạn |

Nếu mẫu số bằng 0, hiển thị **không áp dụng/chưa có nghĩa vụ đến hạn**, không hiển thị 100%. Một tỷ lệ khác như “đúng hạn trong số đã trả” được phép dùng, nhưng phải ghi đúng mẫu số; nó không thay thế tỷ lệ đúng hạn trên toàn bộ nghĩa vụ đã đến hạn.

### 7.2. Dữ liệu minh họa

Báo cáo cuối kỳ cho hai lớp A, B của TK201, cùng phạm vi chính sách giả định ở mục 3. Chốt **20/04/2027 lúc 12:00, UTC+07:00**. Mỗi dòng là một nghĩa vụ cuối kỳ của một lần đăng ký đã xác nhận. Không có trường hợp thiếu thời hạn trong bộ dữ liệu này.

| Mã | Lớp | Hạn công bố có hiệu lực | Trạng thái tại mốc chốt | Công bố lần đầu |
|---|---|---|---|---|
| NV01 | A | 18/04, 17:00 | Kết quả đã duyệt | 17/04, 10:00 |
| NV02 | A | 18/04, 17:00 | Kết quả đã duyệt | 19/04, 09:00 |
| NV03 | A | 18/04, 17:00 | Đã chấm, chờ rà soát; chưa duyệt | Chưa |
| NV04 | A | 18/04, 17:00 | Đã duyệt; chờ công bố | Chưa |
| NV05 | A | 25/04, 17:00 | Hoãn thi được duyệt; chưa chốt kết quả | Chưa |
| NV06 | B | 22/04, 17:00 | Chờ thi; chưa chốt kết quả | Chưa |
| NV07 | B | 18/04, 17:00 | Vắng không phép, kết quả 0 đã duyệt theo chính sách giả định | 18/04, 15:00 |
| NV08 | B | 18/04, 17:00 | Đã duyệt và công bố; phúc khảo đang mở, chưa thay kết quả | 17/04, 14:00 |

Hạn gốc NV05 là 18/04 lúc 17:00. Quyết định gia hạn đã được duyệt và ghi nhận ngày 17/04, chuyển hạn sang 25/04 lúc 17:00 trước khi hạn gốc kết thúc. Vì vậy, ở bản chốt này NV05 chưa quá hạn.

Ngoài tám dòng trên có ba hồ sơ **không nằm trong E**:

- Một người đang ở danh sách chờ, chưa có lần đăng ký xác nhận.
- Một lần đăng ký đã được hủy có hiệu lực trước mốc chốt.
- Một người được công nhận toàn bộ tín chỉ TK201, có quyết định miễn nghĩa vụ đánh giá trước mốc chốt.

Ba hồ sơ này chỉ giải thích đối soát đầu vào, không cộng vào tám nghĩa vụ. Không có mã thực của người học trong ví dụ.

### 7.3. Kết quả tự đối chiếu

- E có **8** nghĩa vụ.
- A gồm NV01, NV02, NV04, NV07, NV08: **5/8 = 62,5%** đã chốt kết quả lần đầu.
- P gồm NV01, NV02, NV07, NV08: **4/8 = 50%** đã trả điểm lần đầu.
- D gồm NV01, NV02, NV03, NV04, NV07, NV08: **6** nghĩa vụ đã đến hạn.
- Đã trả trong nhóm đến hạn: **4/6 ≈ 66,7%**.
- O gồm NV01, NV07, NV08: tỷ lệ đúng hạn **3/6 = 50%**.
- B gồm NV03, NV04: **2** nghĩa vụ tồn đọng quá hạn.
- L chỉ có NV02: **1** nghĩa vụ đã trả trễ, trễ 16 giờ.
- Còn phải trả: NV03, NV04, NV05, NV06, tổng **4**; trong đó 2 quá hạn và 2 chưa đến hạn.
- Hồ sơ phúc khảo đang mở: **1**, gắn NV08. Không cộng thêm vào E và không trừ khỏi chỉ số trả điểm lần đầu.

NV03 và NV04 cùng chưa trả nhưng cần hai hành động khác nhau: NV03 đang tắc ở rà soát/phê duyệt, NV04 đang tắc ở công bố. Tại mốc chốt, mỗi nghĩa vụ này quá hạn 43 giờ. NV05 không bị đánh dấu trễ theo hạn gốc đã được thay hợp lệ.

Nếu chỉ tính trong số đã trả, tỷ lệ đúng hạn là 3/4 = 75%. Con số này đúng với nhãn “đúng hạn trong số đã trả”, nhưng không được trình bày là tỷ lệ tuân thủ của cả nhóm đã đến hạn: nó bỏ sót hai nghĩa vụ chưa trả.

### 7.4. Tổng hợp lên lớp

| Lớp | Số E | Đã chốt lần đầu | Đã trả lần đầu | Đến hạn | Đúng hạn | Tồn đọng quá hạn |
|---|---:|---:|---:|---:|---:|---:|
| A | 5 | 3 | 2 | 4 | 1 | 2 |
| B | 3 | 2 | 2 | 2 | 2 | 0 |
| Tổng | 8 | 5 | 4 | 6 | 3 | 2 |

Không lấy trung bình 25% của lớp A và 100% của lớp B để ra tỷ lệ đúng hạn toàn phạm vi. Phải cộng tử số và mẫu số: (1 + 2) / (4 + 2) = 50%.

Trong báo cáo “lớp đã hoàn tất trả điểm toàn bộ nghĩa vụ cuối kỳ”, cả A và B đều chưa hoàn tất vì mỗi lớp còn ít nhất một nghĩa vụ chưa trả. Tuy vậy, B không có tồn đọng quá hạn. “Chưa hoàn tất toàn bộ” và “không tuân thủ thời hạn” không đồng nghĩa.

### 7.5. Phiếu đầu ra và điều kiện bàn giao báo cáo

Trong nhánh minh họa này, các nguồn bắt buộc đã xác nhận hoàn tất dữ liệu được biết đến lúc 20/04/2027 12:00 +07:00. Cán bộ chọn đúng phạm vi, xác lập tám nghĩa vụ, chọn bản duyệt và sự kiện công bố, kiểm tra các đẳng thức ở mục 9 rồi lập phiếu dưới đây. Mã báo cáo và bản nguồn là định danh giả định bổ sung để minh họa khả năng tái dựng, không phải tệp đã thực sự phát hành.

| Thành phần RPT-MS-0420-v1 | Đầu ra hoàn chỉnh cần đối chiếu |
|---|---|
| Phạm vi | MS; HK2027-1; K2025; CT-DL-K2025.v2; TK201.v3; cuối kỳ; lớp A và B |
| Quy tắc | MS-DG-2027.1 và MS-CBPK-2027.1, kèm căn cứ gia hạn NV05; giữ cả hạn gốc và hạn được duyệt |
| Hai mốc và bản nguồn | Có hiệu lực tại 20/04/2027 12:00 +07:00; dữ liệu biết đến cùng mốc; SNAP-MS-1200 |
| Tiến độ toàn phạm vi | E = 8; A = 5; P = 4; đã chốt 62,5%; đã trả lần đầu 50% |
| Tuân thủ | D = 6; O = 3; đúng hạn 50%; đã trả trong nhóm đến hạn 4/6; đúng hạn trong số đã trả 3/4 |
| Việc còn lại | Chưa trả 4; B = 2 quá hạn là NV03/NV04; NV05/NV06 chưa đến hạn; L = 1 là NV02 |
| Đối soát | 8 = 4 + 4; 4 = 2 + 2; 6 = 3 + 1 + 2; tổng lớp A/B khớp tổng toàn phạm vi |
| Hành động NV03 | Chờ rà soát/phê duyệt, quá hạn 43 giờ; giao bộ môn và người có thẩm quyền theo phân công, không tự công bố điểm nháp |
| Hành động NV04 | Đã duyệt nhưng chưa công bố, quá hạn 43 giờ; giao đầu mối công bố xác minh luồng phát hành và quyền xem |
| Luồng tách biệt | PK của NV08 vẫn mở; không tăng E hoặc P, cần mốc/hạn riêng để tính tiến độ phúc khảo |
| Giới hạn sử dụng | Không kết luận tỷ lệ đạt học phần; không dùng báo cáo thay quyết định duyệt hoặc sửa điểm |
| Dấu vết bàn giao | Lưu phiếu và bản nguồn, đơn vị kiểm tra, người nhận và phiên bản chính sách; chỉ người có nhiệm vụ mới nhận chi tiết gắn người học |

Sau kiểm tra và chấp thuận phát hành theo quy trình của MS, đầu mối nhận báo cáo dùng đúng RPT-MS-0420-v1 để theo dõi việc. Việc giao NV03/NV04 không tự thay đổi chỉ số; chỉ căn cứ nghiệp vụ mới được xác nhận mới làm thay đổi bản báo cáo tiếp theo.

**Ba lựa chọn thiết kế và lý do:**

1. **Giữ chỉ số lịch sử riêng với công việc hiện tại.** NV02 đã trả trễ nên không còn trong B, nhưng vẫn ở L; không thể giảm vi phạm bằng cách gộp hai nhóm thành “đã xong”.
2. **Cố định đơn vị đếm và cộng tử/mẫu khi tổng hợp.** Tám dòng là tám nghĩa vụ cuối kỳ, không phải tám lần thi hoặc tám người phân biệt. Cộng O và D của hai lớp mới giữ đúng tỷ lệ 50%.
3. **Đính kèm danh sách xử lý và bản nguồn.** NV03 và NV04 có cùng tuổi quá hạn nhưng tắc ở hai công đoạn; mã nghĩa vụ, đơn vị phụ trách và SNAP-MS-1200 giúp giao đúng việc và tái hiện số đã bàn giao.

**Nhánh biên và thay đổi sau bàn giao:**

- Nếu NV04 công bố thành công 13:00 và nguồn đã xác nhận tại lần chốt 14:00, lập RPT-MS-0420-v2: P = 5, B = 1, L = 2, D = 6, O = 3; đúng hạn vẫn 50%. Giữ v1 và giải thích chỉ một việc trễ đã được trả xong, không sửa lịch sử thành đúng hạn.
- Nếu lúc chốt thực tế nguồn lớp B chưa đồng bộ, không dùng bảng này như thể B đã xác nhận đầy đủ. Đánh dấu phạm vi thiếu nguồn và điều chưa thể kết luận, mở việc xác minh; không đưa B vào nhóm không có tồn đọng chỉ vì không nhận được dòng lỗi.
- Nếu nhận sau mốc một quyết định liên quan hạn NV03, giữ v1. Phải xác minh hiệu lực, phạm vi và quy tắc xử lý gia hạn muộn của MS trước khi lập bản hồi dựng/điều chỉnh, không tự xóa vi phạm chỉ vì hạn mới nằm sau T.

## 8. Thiết kế màn hình theo quyết định, không chỉ theo biểu đồ

Một bố cục báo cáo nên gồm bốn lớp thông tin.

### Lớp 1: phạm vi và độ mới dữ liệu

Hiển thị rõ cơ sở, kỳ, khóa/chương trình, học phần/lớp, thành phần đánh giá, chính sách, mốc chốt và lần đồng bộ gần nhất. Nếu chọn nhiều phiên bản chính sách, phải tách nhóm hoặc cảnh báo đang tổng hợp khác quy tắc.

Kỳ được chọn là **kỳ của lần đăng ký**, trừ khi báo cáo được định nghĩa khác. Bộ lọc “ngày công bố trong tháng” là một góc nhìn khác, không tự biến điểm của kỳ trước thành nghĩa vụ kỳ hiện tại.

### Lớp 2: các con số chính

Trong bộ dữ liệu minh họa:

- 8 nghĩa vụ phải theo dõi.
- 5 đã chốt kết quả lần đầu.
- 4 đã trả điểm lần đầu.
- 6 đã đến hạn; 3 đúng hạn.
- 2 tồn đọng quá hạn; 1 đã trả trễ.
- 1 phúc khảo đang mở.

Mỗi thẻ có đơn vị đếm và mẫu số. Không dùng màu xanh cho tỷ lệ cao nhưng thiếu dữ liệu ở một phần lớn lớp học phần.

### Lớp 3: phân rã nguyên nhân

Phân nhóm tồn đọng theo đơn vị phụ trách hiện tại và công đoạn: chưa chấm, chờ rà soát, chờ duyệt, chờ công bố, lỗi phát hành, thiếu quyết định ngoại lệ. Có thể phân tuổi tồn đọng, nhưng phải công bố dùng giờ thực hay ngày làm việc.

Nếu SLA dùng ngày làm việc, cần lịch làm việc/ngày nghỉ theo cơ sở và phiên bản lịch. Không tính bằng cách trừ ngày rồi bỏ cuối tuần một cách mặc định.

### Lớp 4: danh sách có thể xử lý

Từ con số “2 quá hạn”, người dùng được mở đúng NV03 và NV04, thấy hạn, nguyên nhân, đơn vị xử lý, căn cứ và hành động kế tiếp. Hành động công bố hoặc sửa điểm phải đi qua quyền và quy trình phê duyệt tương ứng; màn hình báo cáo không được trở thành đường tắt bỏ duyệt.

Thông báo nhắc việc cần gửi đúng bên chịu trách nhiệm, không mặc nhiên quy mọi chậm trễ cho giảng viên. Đã duyệt mà dịch vụ công bố lỗi là một nguyên nhân khác với chưa chấm bài.

## 9. Đối soát và các lỗi làm báo cáo sai

### 9.1. Đối soát khối lượng

Với dữ liệu mục 7, các đẳng thức phải đúng:

- 8 phải trả = 4 đã trả + 4 chưa trả.
- 4 chưa trả = 2 quá hạn + 2 chưa đến hạn.
- 6 đến hạn = 3 đúng hạn + 1 đã trả trễ + 2 chưa trả quá hạn.
- 5 đã chốt = 4 đã công bố + 1 đã duyệt đang chờ công bố.

Đẳng thức cuối chỉ đúng trong bộ dữ liệu này vì không có thu hồi, công bố sai luồng hoặc trạng thái chưa rõ. Trong dữ liệu thực, cần định nghĩa các nhóm bổ sung và đối soát đầy đủ thay vì ép số bằng nhau.

Nếu có nghĩa vụ chưa xác định hạn, đẳng thức về tuân thủ phải có nhóm “chưa xác định hạn”; không trộn vào “chưa đến hạn”.

### 9.2. Các kiểm tra nghiệp vụ quan trọng

| Kiểm tra | Tín hiệu bất thường | Cách xử lý |
|---|---|---|
| Công bố phải dựa trên kết quả được duyệt | Có mốc công bố nhưng không có bản duyệt tương ứng | Gắn lỗi dữ liệu/quy trình, không tự sửa trạng thái thành hợp lệ |
| Phạm vi trả điểm | Hệ thống báo phát hành thành công nhưng người học hợp lệ không được xem | Xác minh phạm vi quyền truy cập; chưa kết luận đã trả thành công theo định nghĩa |
| Quan hệ lần đăng ký | Một kết quả gắn vào hai lần học lại | Xác minh khóa nghiệp vụ, không chỉ loại trùng số dòng |
| Thành phần bắt buộc | Lớp thiếu nghĩa vụ cuối kỳ sau khi đổi đề cương | Đối chiếu phiên bản áp dụng và quyết định chuyển tiếp |
| Hoãn/thi lại | Một nghĩa vụ bị đếm cho cả lịch cũ và lịch thay thế | Giữ quan hệ thay thế lần thực hiện |
| Công nhận tín chỉ | Hồ sơ chờ duyệt đã bị loại khỏi mẫu số | Khôi phục phân loại đúng, chờ quyết định có hiệu lực |
| Gia hạn | Hạn thay đổi nhưng thiếu người duyệt/căn cứ | Đưa vào ngoại lệ, không tự coi là đúng hạn |
| Phúc khảo | Hai bản công bố được tính thành hai nghĩa vụ đã trả | Đếm theo nghĩa vụ; theo dõi riêng phiên bản và hồ sơ |
| Đồng bộ | Sự kiện gửi lặp tạo hai mốc trả điểm độc lập | Hợp nhất theo định danh sự kiện, giữ truy vết |
| Độ mới | Một lớp chưa đồng bộ nhưng báo cáo hiện 0 tồn đọng | Hiển thị chưa đủ dữ liệu, không biểu diễn là hoàn thành |

Dữ liệu đến sai thứ tự cần được đánh giá theo thời gian nghiệp vụ và quan hệ phiên bản. Không chọn bản hiện hành chỉ bằng thời điểm cập nhật lớn nhất; một bản nháp nhập sau không đương nhiên thay bản đã phê duyệt.

## 10. Bộ tình huống kiểm chứng hành vi báo cáo

Các tình huống dưới đây là kiểm chứng yêu cầu báo cáo, không phải vòng QA học thuật hay hoạt động công bố nội dung.

1. **Đúng tại thời hạn:** một nghĩa vụ có hạn 17:00, công bố thành công 17:00 cùng ngày. Theo quy tắc giả định “không muộn hơn”, nó đúng hạn; 17:00:01 là trễ nếu hệ thống lưu tới giây.
2. **Duyệt nhưng chưa trả:** NV04 phải nằm trong số đã chốt và đồng thời nằm trong tồn đọng quá hạn, không bị bỏ khỏi một trong hai.
3. **Học lại:** người học có hai lần đăng ký, lần cũ đã trả điểm và lần mới chưa trả. Khi lọc kỳ của lần mới, không được dùng điểm cũ để đánh dấu hoàn tất.
4. **Hoãn được duyệt trước hạn:** NV05 dùng hạn 25/04 cho tuân thủ tại mốc chốt; vẫn xem được hạn gốc và quyết định gia hạn.
5. **Danh sách chờ và suất cuối:** một chỗ được cấp cho một trong hai yêu cầu. Chỉ lần đăng ký được xác nhận tạo nghĩa vụ; gửi yêu cầu hoặc được thông báo còn chỗ chưa đủ điều kiện.
6. **Trùng lịch:** người học có xung đột lịch nhưng chưa có quyết định hoãn. Báo cáo giữ nghĩa vụ, chỉ gắn ngoại lệ; không tự gia hạn hoặc gán điểm 0.
7. **Công nhận tín chỉ:** quyết định chỉ miễn một thành phần. Thành phần còn lại vẫn nằm trong mẫu số phải hoàn thành.
8. **Phúc khảo không đổi điểm:** số trả điểm lần đầu không tăng; hồ sơ phúc khảo chuyển sang đã giải quyết sau khi đủ các mốc theo chính sách.
9. **Thu hồi sau công bố:** chỉ số lịch sử trả điểm lần đầu giữ dấu vết; chỉ số hiện trạng báo không có kết quả đang được phép sử dụng nếu quyết định thu hồi quy định như vậy.
10. **Không có nghĩa vụ đến hạn:** vẫn có thể hiển thị tiến độ trên toàn bộ E; tỷ lệ tuân thủ hạn phải là không áp dụng, không phải 100%.
11. **Đổi chương trình giữa các khóa:** cùng mã TK201 nhưng hai phiên bản đề cương khác thành phần. Báo cáo tạo nghĩa vụ theo đúng chương trình áp dụng, không sao chép tập nghĩa vụ của khóa kia.
12. **Dữ liệu bổ sung muộn:** một quyết định được nhập sau lần chốt. Bản đã phát hành giữ nguyên dấu vết; bản điều chỉnh có mã phiên bản và giải thích chênh lệch.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả | Cách sửa cụ thể |
|---|---|---|
| Gọi tỷ lệ 5/8 là đã trả điểm | Đồng nhất kết quả duyệt với người học đã truy cập được; NV04 bị bỏ khỏi việc công bố | Giữ riêng A/P, kiểm chứng sự kiện công bố thành công và phạm vi quyền xem |
| Chỉ dùng số đã trả làm mẫu số tuân thủ | Chỉ số 75% che hai nghĩa vụ còn quá hạn trong bộ chính | Công bố O/D = 3/6 cho tuân thủ; nếu dùng 3/4 phải ghi rõ “trong số đã trả” |
| Đếm mỗi lần thi hoặc mỗi bản phúc khảo như nghĩa vụ mới | Mẫu số hoặc tử số tăng giả khi có thi hoãn, điều chỉnh hoặc gửi lặp | Đếm trên mã nghĩa vụ ổn định, giữ quan hệ lần thực hiện và phiên bản; chỉ thêm nghĩa vụ khi chính sách thực sự quy định độc lập |
| Cho mọi ô trống là điểm 0 hoặc việc chưa hoàn thành chắc chắn | Trộn kết quả không đạt với dữ liệu chưa biết, có thể giao việc hoặc kết luận sai | Kiểm tra trạng thái nguồn; chỉ dùng 0 đã duyệt như kết quả chính thức, phần thiếu căn cứ phải có hàng ngoại lệ |
| Lấy hạn mới nhất hoặc coi đúng tại hạn là quá hạn | Xóa vi phạm không có căn cứ hoặc gắn cờ sớm khi T bằng hạn | Chọn quyết định hạn có hiệu lực, kiểm phép so “không muộn hơn”; tại đúng hạn chưa đưa vào D theo quy tắc của bài |
| Lấy trung bình tỷ lệ lớp để ra toàn trường | Lớp có mẫu số nhỏ nhận trọng số quá lớn, làm tổng không khớp số nghĩa vụ | Cộng tử/mẫu theo cùng định nghĩa và phạm vi; đối soát phần thiếu hạn hoặc thiếu nguồn trước khi kết luận tổng |
| Ghi đè bản đã bàn giao khi có nguồn đến muộn | Không giải thích được lúc ra quyết định đã biết dữ kiện nào | Giữ mốc hiệu lực, mốc biết dữ liệu và bản nguồn; phát hành bản thay thế/hồi dựng có quan hệ với bản cũ và lý do chênh lệch |

## Bài thực hành

Bốn bài là bốn bộ dữ kiện độc lập; không cộng sự kiện hoặc nghĩa vụ của bài này sang bài khác. Mọi chính sách và mã dưới đây chỉ phục vụ học tập.

### Bài 1. Từ báo cáo Minh Sơn đến hai công việc ưu tiên

Dùng nguyên bộ dữ liệu và chính sách giả định ở mục 7, không bổ sung người học hoặc gộp ca khác:

1. Tại mốc 20/04 lúc 12:00, giải thích vì sao 62,5% đã chốt kết quả không đồng nghĩa 62,5% đã trả điểm.
2. Viết danh sách hai việc cần ưu tiên, chỉ rõ mã nghĩa vụ, công đoạn và bên cần nhận việc.
3. Thiết kế nhãn cho ba tỷ lệ: tiến độ trả điểm toàn phạm vi, đúng hạn trên nghĩa vụ đến hạn, đúng hạn trong số đã trả.
4. Giả sử **chỉ** có sự kiện mới: NV04 công bố thành công ngày 20/04 lúc 13:00. Chốt lại lúc 14:00 cùng ngày, không có thay đổi khác. Tính lại số đã trả, tồn đọng quá hạn, đã trả trễ và tỷ lệ đúng hạn.
5. Nêu trường dữ liệu còn cần để tính thời gian xử lý phúc khảo NV08. Không tự bịa hạn phúc khảo từ hạn trả điểm lần đầu.

### Bài 2. Tại đúng hạn và ngay sau hạn

Bộ độc lập Q2 gồm bốn nghĩa vụ, mọi nguồn đã xác nhận đầy đủ; dùng quy tắc không muộn hơn và D chỉ chứa hạn nhỏ hơn T. Hạn và công bố dưới đây cùng ngày, cùng múi giờ. Không gia hạn, không thu hồi, không phúc khảo.

| Nghĩa vụ | Hạn | Tình trạng được duyệt | Công bố thành công lần đầu |
|---|---|---|---|
| Q2-01 | 16:00 | Đã duyệt | 15:00 |
| Q2-02 | 16:00 | Đã duyệt | Chưa |
| Q2-03 | 17:00 | Chưa duyệt | Chưa |
| Q2-04 | 18:00 | Đã duyệt | 16:00 |

Yêu cầu: tại T = 17:00 tính E, A, P, D, O, B, L và hai tỷ lệ P/E, O/D. Sau đó chỉ đổi T sang 17:01, không thêm sự kiện: chỉ rõ nhóm nào thay đổi và giải thích vì sao Q2-03 chưa quá hạn ở mốc đầu.

### Bài 3. Hai thời điểm của một sự kiện đến muộn

Bộ độc lập Q3 có ba nghĩa vụ N1/N2/N3, cùng hạn công bố 15:00, không gia hạn, mọi kết quả đã duyệt trước hạn. Theo các sự kiện hệ thống biết đến 16:00, N1 đã công bố 14:00, N2 đã công bố 15:30, N3 chưa có bằng chứng công bố; báo cáo Q3-v1 chốt tại 16:00 ghi rõ mốc biết dữ liệu này. Lúc 17:00 nhận được sự kiện đáng tin cậy xác nhận N3 thực tế đã công bố thành công lúc 14:30; đó là sự kiện mới bổ sung, không phải thay đổi quy tắc. Nguồn xác nhận không còn sự kiện khác thiếu.

Yêu cầu: tính P, D, O, B, L của v1 trên dữ liệu đã biết; tính lại khi hồi dựng trạng thái có hiệu lực tại 16:00 với dữ liệu đã biết đến 17:00. Nêu hai mốc, quan hệ phiên bản và điều không được ghi đè; không mô tả v1 như thể lúc 16:00 đã biết sự kiện của N3.

### Bài 4. Thiết kế đối soát học lại, gửi lặp và công nhận đang chờ

Bộ độc lập Q4 chốt T = 12:00, lọc kỳ HK1, một thành phần cuối kỳ theo chương trình áp dụng; hạn của các nghĩa vụ trong HK1 đều 11:00, không gia hạn. Toàn bộ nguồn bắt buộc đã xác nhận đầy đủ, không còn sự kiện chưa rõ.

- R-OLD là lần đăng ký HK0 của cùng người học với R-NEW, đã trả điểm lúc 10:00.
- R-NEW là lần học lại HK1, đã có kết quả duyệt 10:00; lệnh công bố 11:30 bị lỗi, chưa có công bố thành công.
- R-02 là đăng ký HK1, có kết quả duyệt và công bố lần đầu 10:30; kết quả sau phúc khảo được duyệt, công bố thay thế 11:50 và hồ sơ phúc khảo đã đóng. Thông báo 11:50 đến hai lần với cùng mã sự kiện.
- R-WAIT mới ở danh sách chờ HK1, chưa xác nhận đăng ký.
- R-04 là đăng ký HK1 đã xác nhận, chưa có kết quả duyệt; chỉ mới nộp đề nghị công nhận tín chỉ, chưa có quyết định miễn nghĩa vụ.

Yêu cầu: lập tập nghĩa vụ và các tập A/P/D/O/B/L cho báo cáo HK1, nêu hai công việc ưu tiên. Viết ba tiêu chí Given–When–Then phủ việc lấy nhầm điểm học lại cũ, nhận lặp sự kiện phúc khảo và loại R-04 khỏi mẫu số quá sớm. Không tự bổ sung ngày công bố thành công của R-NEW.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Đối chiếu năm yêu cầu của bộ Minh Sơn:

1. A có NV04 đã được duyệt nhưng chưa công bố; 5 nghĩa vụ đã chốt, chỉ 4 đã trả.
2. NV03 cần rà soát/phê duyệt kết quả với bộ môn và người có thẩm quyền; NV04 cần bộ phận phụ trách công bố xác minh và phát hành. Cả hai đã quá hạn, nhưng bước xử lý khác nhau.
3. Ba nhãn tương ứng có mẫu số 8, 6 và 4; kết quả ban đầu lần lượt là 50%, 50% và 75%. Không bỏ mẫu số khỏi phần giải thích.
4. Đã trả thành 5/8 = 62,5%; tồn đọng quá hạn còn NV03, tức 1; đã trả trễ thành 2, gồm NV02 và NV04. D vẫn là 6 và O vẫn là 3, nên tỷ lệ đúng hạn vẫn 50%. Trả xong việc trễ làm giảm tồn đọng, không biến nó thành đúng hạn.
5. Cần ít nhất mốc tiếp nhận hợp lệ, hạn xử lý theo MS-CBPK-2027.1, lịch tính hạn nếu dùng ngày làm việc, trạng thái xử lý, mốc quyết định và mốc công bố kết quả giải quyết theo định nghĩa chỉ số được chọn.

**Bài 2.** Tại 17:00: E = 4; A = 3 (01/02/04); P = 2 (01/04); D = 2 (01/02); O = 1 (01); B = 1 (02); L = 0. P/E = 50%, O/D = 50%. Q2-03 có hạn bằng T nên chưa thuộc D, chưa quá hạn theo quy tắc đã cho; Q2-04 đã trả trước hạn nhưng chưa thuộc nhóm đến hạn nên không nằm trong O của báo cáo tại mốc đó. Tại 17:01: D = 3, B = 2 (02/03), O vẫn 1, L vẫn 0; đúng hạn trên D thành 1/3, các tập E/A/P không đổi. Qua mốc hạn làm mẫu số tuân thủ đổi dù không phát sinh kết quả mới.

**Bài 3.** Q3-v1 trên dữ liệu biết đến 16:00 có P = 2, D = 3, O = 1 (N1), B = 1 (N3), L = 1 (N2), tỷ lệ đúng hạn 1/3. Bản Q3-v2 hồi dựng cùng mốc hiệu lực 16:00 nhưng biết dữ liệu đến 17:00 có P = 3, D = 3, O = 2 (N1/N3), B = 0, L = 1; đúng hạn 2/3. Bổ sung sự kiện làm thay kết luận về N3 chứ không biến N2 từ trễ thành đúng. Giữ v1 cùng bản nguồn, ghi v2 là hồi dựng/điều chỉnh và liên kết sự kiện N3, thời gian phát sinh 14:30, nhận 17:00, người xác minh và lý do chênh lệch. Không thay nhãn “đã biết đến 16:00” của v1 bằng dữ liệu đến sau.

**Bài 4.** Tập E của HK1 là R-NEW/R-02/R-04, tổng 3; R-OLD thuộc kỳ khác, R-WAIT chưa đăng ký chính thức. A = {R-NEW, R-02}; P = {R-02}; D = E; O = {R-02}; B = {R-NEW, R-04}; L rỗng. Tiến độ trả lần đầu và tuân thủ đều 1/3. R-NEW cần đầu mối công bố xử lý lỗi và xác nhận thành công; R-04 cần đơn vị đánh giá/đầu mối công nhận xử lý theo trạng thái thật, chưa được tự miễn nghĩa vụ. Ba tiêu chí mẫu:

1. **Given** R-OLD đã trả còn R-NEW chưa trả, **When** lọc HK1, **Then** chỉ nghĩa vụ của R-NEW được tính và vẫn ở B; không dùng điểm kỳ HK0 để gắn hoàn tất.
2. **Given** R-02 đã trả lần đầu 10:30, **When** nhận hai thông báo cùng mã công bố phúc khảo 11:50, **Then** R-02 vẫn chỉ đóng góp một nghĩa vụ vào E/P/O; phiên bản hiện hành có liên kết thay thế và không tạo phúc khảo mở giả.
3. **Given** R-04 mới nộp đề nghị công nhận, **When** tính mẫu số HK1, **Then** R-04 vẫn thuộc E/D/B; chỉ quyết định miễn có hiệu lực và phạm vi phù hợp mới được dùng để đánh giá lại mẫu số.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một nghĩa vụ đã có điểm 0 chính thức có thể đã chốt đánh giá, trong khi ô điểm trống chưa đủ căn cứ để kết luận tương tự?
2. Một nghĩa vụ đã được trả trễ nằm ở nhóm tồn đọng quá hạn hay nhóm đã trả trễ? Vì sao cần giữ cả hai chỉ số?
3. Tại sao không lấy trung bình tỷ lệ đúng hạn của hai lớp để suy tỷ lệ chung?
4. Vì sao mở phúc khảo hoặc nhận bản công bố thay thế không tự tạo nghĩa vụ đánh giá mới?
5. Chưa có nghĩa vụ đến hạn thì tỷ lệ tuân thủ nên hiển thị gì, và vì sao không gán 100%?
6. Hai báo cáo có cùng mốc hiệu lực nhưng khác mốc biết dữ liệu có thể cho kết quả khác không? Cần giữ gì để giải thích?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Điểm 0 đã được duyệt là kết quả có căn cứ và có thể phản ánh không đạt; ô trống có thể do chưa làm, hoãn hoặc chưa đồng bộ. Phải đọc đúng trạng thái nguồn và chính sách, không suy từ có/không có số.
2. Khi đã trả trễ, nghĩa vụ rời B nhưng ở L. B đo việc cần giải quyết, L giữ thông tin tuân thủ; gộp chúng sẽ khiến trả muộn làm mất dấu vi phạm.
3. Hai lớp có thể có số nghĩa vụ đến hạn khác nhau. Phải cộng O và D rồi chia, sau khi bảo đảm định nghĩa và độ đầy đủ nguồn tương thích, để mỗi nghĩa vụ có cùng trọng số.
4. Phúc khảo thay hoặc xác nhận kết quả của cùng lần đăng ký/thành phần; các phiên bản và lần gửi không phải các nghĩa vụ mới. Chỉ khi chính sách thực sự tạo yêu cầu độc lập mới có đơn vị đếm bổ sung.
5. Hiển thị không áp dụng/chưa có nghĩa vụ đến hạn và giữ mẫu số 0. Không có phép kiểm tuân thủ nào để chứng minh 100%, dù vẫn đo được tiến độ P/E nếu E khác 0.
6. Có, khi nhận chứng cứ muộn. Cần giữ bản nguồn, thời gian phát sinh/tiếp nhận, phiên bản chính sách, bản báo cáo cũ và lý do bản hồi dựng hoặc điều chỉnh; không mô tả dữ liệu đến sau như đã được biết trước.

</details>

## Checklist nghiệm thu / rà soát

- [ ] Báo cáo xác định cơ sở, kỳ của lần đăng ký, chương trình/khóa, đề cương và chính sách có hiệu lực.
- [ ] Đơn vị đếm là nghĩa vụ, lần đăng ký, lớp hay người phân biệt được ghi rõ ở từng chỉ số.
- [ ] Danh sách chờ, hủy đăng ký và miễn nghĩa vụ được loại đúng phạm vi quyết định, không dựa vào yêu cầu đang chờ.
- [ ] Mỗi nghĩa vụ giữ riêng lần thực hiện, bản duyệt và sự kiện công bố, không nhân bản do thi hoãn hoặc phúc khảo.
- [ ] Đã chốt kết quả, đã trả lần đầu và kết quả hiện hành là ba thông tin riêng có căn cứ.
- [ ] Hạn gốc, gia hạn, múi giờ và quy tắc tại đúng hạn được đối chiếu trước khi phân loại D/O/B/L.
- [ ] Điểm trống, hạn thiếu và nguồn chưa đồng bộ có trạng thái chất lượng dữ liệu riêng, không tự biến thành 0 hoặc hoàn tất.
- [ ] Tử số, mẫu số và các nhóm rời nhau đủ để kiểm các đẳng thức; mẫu số 0 không hiển thị 100%.
- [ ] Tổng lên lớp hoặc đơn vị dùng tổng tử/mẫu, không trung bình các tỷ lệ khác trọng số.
- [ ] Danh sách tồn đọng chỉ đúng nghĩa vụ, công đoạn, chủ xử lý và bước kế tiếp; không cấp quyền công bố qua báo cáo.
- [ ] Nhận lặp hoặc bản thay thế không tăng số trả lần đầu; hồ sơ phúc khảo có mốc/hạn theo dõi riêng.
- [ ] Bản đã bàn giao giữ hai mốc thời gian, bản nguồn và lịch sử; chứng cứ muộn được xử lý bằng phiên bản có lý do.

## 12. Kết luận

Báo cáo hoàn thành đánh giá và trả điểm không phải là đếm ô điểm đã có dữ liệu. Nó cần một tập nghĩa vụ xác định theo lần đăng ký, thành phần bắt buộc, chương trình của khóa và quyết định học vụ có hiệu lực.

Ba nguyên tắc cốt lõi:

- Tách **đã chốt kết quả**, **đã trả điểm** và **kết quả hiện hành có hiệu lực**.
- Đo đúng hạn trên tập đã đến hạn; giữ riêng việc còn tồn và việc đã trả nhưng trễ.
- Mỗi tỷ lệ phải truy xuống được nghĩa vụ, chính sách, thời hạn, phiên bản kết quả và bước xử lý tiếp theo.

Khi những yếu tố này rõ ràng, báo cáo mới giúp cơ sở đào tạo xử lý chậm trễ thực sự mà không làm mất dấu các trường hợp hoãn thi, học lại, phúc khảo hoặc công nhận tín chỉ.

## Tài liệu tham khảo

Các mã và thời hạn Minh Sơn là giả định riêng của bài. Khi áp dụng thật, cần tra văn bản sửa đổi, điều khoản chuyển tiếp và quy chế của cơ sở cho đúng khóa và chương trình; các chuẩn kỹ thuật bên dưới không quy định hạn trả điểm học vụ.

1. **Bộ Giáo dục và Đào tạo, Thông tư 56/2026/TT-BGDĐT, Ban hành Quy chế đào tạo trình độ đại học.** Tra khung đào tạo, đánh giá kết quả và trách nhiệm quy định của cơ sở trước khi xác lập nghĩa vụ, quy trình duyệt/công bố cho từng chương trình; không dùng một tỷ lệ báo cáo thay kết luận học thuật. [Hồ sơ văn bản chính thức](https://vanban.chinhphu.vn/?classid=1&docid=219044&orggroupid=4&pageid=27160).
2. **W3C, PROV-Overview: An Overview of the PROV Family of Documents.** Tra mô hình nguồn gốc dữ liệu, hoạt động, chủ thể và quan hệ dẫn xuất/phiên bản để thiết kế dấu vết từ SNAP-MS-1200 đến bản báo cáo; đây là định hướng truy vết, không tự xác lập thẩm quyền sửa điểm. [Tổng quan chính thức W3C](https://www.w3.org/TR/prov-overview/).
3. **IETF, RFC 3339, Date and Time on the Internet: Timestamps.** Tra cách biểu diễn thời điểm và độ lệch UTC để tránh so hai mốc không cùng quy ước; quy tắc ngày làm việc, khoảng hạn và gia hạn vẫn phải lấy từ chính sách học vụ riêng. [RFC Editor](https://www.rfc-editor.org/rfc/rfc3339).
