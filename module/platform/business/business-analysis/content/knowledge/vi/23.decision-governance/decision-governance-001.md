# Thiết lập chủ sở hữu, người rà soát và người phê duyệt quyết định

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- xác định một quyết định nghiệp vụ đủ cụ thể để giao trách nhiệm;
- phân biệt chủ sở hữu quyết định, người soạn mô hình, người rà soát, người phê duyệt thay đổi và người thực hiện một ca nghiệp vụ;
- chọn người theo quyền hạn, hiểu biết và khả năng theo dõi kết quả, thay vì chỉ theo chức danh;
- lập hồ sơ quyết định và ma trận trách nhiệm có phạm vi, đầu ra và bằng chứng rõ ràng;
- xử lý ý kiến trái chiều, vắng mặt, ủy quyền và bàn giao mà không tạo quyền phê duyệt ngầm;
- gắn trách nhiệm với kiểm thử, thời gian chờ và tỷ lệ sai cấp sau thay đổi.

Một bảng quyết định có thể đúng cú pháp nhưng vẫn khó vận hành nếu không ai chịu trách nhiệm về ý nghĩa quy tắc. BA cần trả lời được: ai xác nhận nội dung đúng, ai được phép cho quy tắc có hiệu lực, ai theo dõi kết quả và ai được tìm đến khi có trường hợp chưa rõ.

Trong bài, các chức danh, mã hồ sơ, ma trận và cơ chế quản trị là đề xuất cho tình huống giả lập. Chúng không mặc nhiên là cơ cấu quyền hạn của một doanh nghiệp thật. Quyền ký, quyền ủy nhiệm và tiêu chí độc lập cần được tổ chức xác lập trước khi áp dụng.

## 2. Giao quyền cho một quyết định có ranh giới rõ

### 2.1. Quyết định nào đang được quản trị?

Một quyết định nghiệp vụ nhận dữ kiện để tạo ra một kết luận có ý nghĩa đối với hành động tiếp theo. Ví dụ:

- “Số tiền trên phiếu có hợp lệ không?”;
- “Phiếu cần bổ sung hay xác minh chứng từ?”;
- “Phiếu đủ điều kiện thuộc cấp duyệt nào?”;
- “Yêu cầu hoàn tiền đã được xử lý trước đó chưa?”.

“Quản lý tài chính” quá rộng để giao một người rà soát cho mọi nội dung. “Sửa ô C7 của bảng” lại quá hẹp để thể hiện trách nhiệm với ý nghĩa quyết định. Hãy đặt tên theo câu hỏi và kết quả mà người sử dụng cần.

Định nghĩa công khai của IIBA coi business rule là chỉ dẫn cụ thể, có thể áp dụng và kiểm thử, thuộc sự kiểm soát của phía nghiệp vụ. Điều này hỗ trợ cách làm: người triển khai có thể diễn đạt quy tắc thành mô hình, nhưng quyền thay đổi ý nghĩa phải được xác định ở phía nghiệp vụ. Xem [IIBA BABOK glossary](https://www.iiba.org/career-resources/a-business-analysis-professionals-foundation-for-success/babok/glossary/).

### 2.2. Những ranh giới cần ghi trước khi chỉ định người

| Nội dung | Câu hỏi cần trả lời |
|---|---|
| Câu hỏi quyết định | Kết luận cụ thể nào phải được tạo ra? |
| Đầu vào | Số tiền, chứng từ hay dữ liệu nào là căn cứ? |
| Đầu ra | Mã hợp lệ, mã bổ sung, cấp duyệt hay trạng thái nào? |
| Miền áp dụng | Loại phiếu, đơn vị, kênh và thời kỳ nào? |
| Nguồn quy tắc | Văn bản hoặc xác nhận nào có thẩm quyền đối với nội dung này? |
| Điều không thuộc phạm vi | Chọn cấp có đồng nghĩa phê duyệt hoặc thanh toán không? |
| Bên sử dụng | Quy trình, người vận hành hoặc hệ thống nào dùng đầu ra? |
| Hậu quả khi sai | Phiếu đi sai cấp, thanh toán lặp hay không thể đối soát? |

Nếu chưa có ranh giới, việc ghi “chị A là owner” chỉ tạo một đầu mối liên lạc. Chưa thể biết chị A có quyền quyết định một thay đổi về ngưỡng hay chỉ giữ tài liệu.

## 3. Phân biệt các vai trò

### 3.1. Chủ sở hữu quyết định

Chủ sở hữu quyết định chịu trách nhiệm duy trì ý nghĩa, phạm vi và chất lượng sử dụng của quyết định trong vòng đời đã được giao. Trách nhiệm đề xuất gồm:

- giữ liên kết tới nguồn quy tắc và người có thẩm quyền;
- xác định mục tiêu, dữ liệu cần có và tiêu chí đúng;
- điều phối giải quyết điểm mơ hồ, xung đột và yêu cầu thay đổi;
- bảo đảm có người soạn, người rà soát và người được quyền phê duyệt;
- theo dõi lỗi, chỉ số và phản hồi của người dùng;
- khởi tạo rà soát lại khi nguồn quy tắc, tổ chức hoặc hệ thống phụ thuộc thay đổi;
- bàn giao trách nhiệm khi đổi người hoặc ngừng sử dụng quyết định.

Chủ sở hữu không nhất thiết tự viết FEEL, tự chạy kiểm thử hoặc có toàn quyền ký mọi thay đổi. Phạm vi được tự quyết và phạm vi phải trình người khác cần ghi rõ. Người giữ repository hoặc tài khoản quản trị công cụ không tự trở thành chủ sở hữu nghiệp vụ.

### 3.2. Người soạn đặc tả hoặc mô hình

BA hoặc người được giao soạn chuyển quy tắc thành định nghĩa, mô hình, bảng quyết định và ca chấp nhận có thể đọc được. Họ cần:

- làm rõ thuật ngữ và điểm biên;
- ghi nguồn, giả định và câu hỏi còn mở;
- chỉ ra tác động đến quy trình, dữ liệu và hệ thống;
- giữ truy vết giữa yêu cầu, logic và ca kiểm thử;
- cập nhật bản sửa theo ý kiến đã được giải quyết.

Việc BA diễn đạt rõ một ngưỡng không chứng minh BA có quyền chọn ngưỡng. Khi nguồn chỉ nói “từ 20 triệu”, BA có thể làm rõ rằng đúng `20000000` thuộc nhóm này; không tự đổi thành `25000000` để giảm tải hàng đợi.

### 3.3. Người rà soát

Người rà soát kiểm tra một phạm vi đã được giao và trả kết luận kèm bằng chứng. Có thể cần nhiều loại rà soát:

| Phạm vi | Nội dung cần xem |
|---|---|
| Nghiệp vụ | đúng nguồn quy tắc, đủ tình huống, rõ đơn vị và hành động |
| Mô hình quyết định | điều kiện không hở hoặc chồng ngoài dự kiến, đúng hit policy, đúng thứ tự điều kiện |
| Dữ liệu và tích hợp | đầu vào có thể cung cấp, mã trạng thái và đơn vị khớp giữa các hệ thống |
| Kiểm thử chấp nhận | ca biên, dữ liệu thiếu, trường hợp bị chặn và đầu ra mong đợi |
| Vận hành | người xử lý được xác định, log và chỉ số đủ để theo dõi |

Không yêu cầu một người ký “đã rà soát” cho toàn bộ các phạm vi nếu họ không có chuyên môn hoặc dữ liệu để xác nhận. Ví dụ, chuyên gia chứng từ xác nhận ý nghĩa `FULL`, còn người phụ trách tích hợp xác nhận bản tin có gửi đúng trạng thái đó hay không.

Kết quả rà soát nên là “đạt trong phạm vi X”, “cần sửa các mục Y” hoặc “chưa đủ bằng chứng”. Nhận xét chung “ổn” không cho biết đã xét điểm biên, dữ liệu thiếu hay nguồn quy tắc chưa.

### 3.4. Người phê duyệt quyết định hoặc thay đổi quy tắc

Trong bài này, người phê duyệt quản trị là người được tổ chức giao quyền cho một nội dung hoặc phiên bản quy tắc có hiệu lực trong phạm vi cụ thể. Họ cần:

- có căn cứ về quyền hạn;
- hiểu tác động và các điểm còn chưa giải quyết;
- xem kết quả rà soát, xác nhận chấp nhận nội dung và phạm vi áp dụng;
- xác nhận điều kiện, mốc hiệu lực hoặc lý do chưa duyệt;
- để lại bằng chứng gắn với đúng phiên bản.

Phê duyệt nội dung quy tắc không tự cho phép triển khai phần mềm. Quy trình phát hành có thể có người cho phép triển khai riêng. Ngược lại, người được quyền triển khai không tự có quyền thay đổi chính sách.

### 3.5. Người xử lý một phiếu cụ thể

Người xử lý từng phiếu áp dụng quy tắc đã có hiệu lực với dữ liệu của phiếu đó. Trong tình huống giả lập:

- trưởng bộ phận duyệt phiếu hợp lệ, đủ chứng từ dưới `20000000` đồng;
- giám đốc duyệt phiếu hợp lệ, đủ chứng từ từ `20000000` đồng.

Hai chức danh này mô tả cấp xử lý phiếu. Dữ kiện trên không nói họ có quyền sửa ngưỡng, duyệt phiên bản DMN hoặc cho phép triển khai. Muốn giao thêm các quyền đó, cần một căn cứ riêng.

### 3.6. Bảng phân biệt nhanh

| Vai trò | Câu hỏi họ trả lời | Bằng chứng điển hình |
|---|---|---|
| Chủ sở hữu | Quyết định này phục vụ mục tiêu nào, do ai duy trì và khi nào cần xem lại? | hồ sơ quyết định, danh mục vấn đề, báo cáo theo dõi |
| Người soạn | Quy tắc được diễn đạt và kiểm thử như thế nào? | đặc tả, bảng quyết định, truy vết, bộ ca |
| Người rà soát | Trong phạm vi được giao, nội dung đã đúng và đủ chưa? | nhận xét, kết luận rà soát, kết quả đối chiếu |
| Người phê duyệt quản trị | Phiên bản này có được phép có hiệu lực trong phạm vi đã nêu không? | xác nhận phê duyệt gắn phiên bản và mốc hiệu lực |
| Người cho phép triển khai | Bản phát hành có đủ điều kiện kỹ thuật để đưa vào môi trường không? | hồ sơ phát hành theo quy trình của tổ chức |
| Cấp duyệt phiếu | Với một phiếu cụ thể, có chấp thuận theo thẩm quyền đã giao không? | kết quả xử lý phiếu và dấu vết nghiệp vụ |

Một người có thể giữ nhiều vai trò nếu tổ chức cho phép, nhưng các hành động và quyền vẫn cần phân biệt trong hồ sơ.

## 4. Chọn người và xác lập quyền

### 4.1. Chọn chủ sở hữu theo khả năng chịu trách nhiệm

Chủ sở hữu phù hợp cần có đủ mối liên hệ với mục tiêu và vận hành để giải quyết vấn đề khi quy tắc sai hoặc không còn phù hợp. Các tiêu chí đề xuất:

1. Có trách nhiệm với kết quả nghiệp vụ mà quyết định tác động.
2. Có khả năng tiếp cận nguồn quy tắc và người có thẩm quyền.
3. Có thời gian hoặc đầu mối hỗ trợ để duy trì hồ sơ và xử lý phản hồi.
4. Có thể điều phối bên dữ liệu, hệ thống và quy trình liên quan.
5. Hiểu ranh giới quyền của mình, biết khi nào phải trình cấp khác.

Không chọn chỉ vì người đó hiểu DMN nhất hoặc là người đang giữ tệp. Một chuyên gia có thể là người rà soát rất tốt nhưng không có quyền điều phối hoạt động sau khi dự án kết thúc.

### 4.2. Chọn người rà soát theo câu hỏi cần được xác nhận

Lập danh sách câu hỏi trước khi chọn người:

- Ai xác nhận thế nào là số tiền nguyên dương và đơn vị đồng?
- Ai xác nhận chứng từ nào đủ, thiếu hoặc cần xác minh?
- Ai xác nhận đúng ngưỡng `20000000` thuộc giám đốc?
- Ai kiểm tra mô hình không chọn cấp cho phiếu bị trả bổ sung?
- Ai kiểm tra log cho phép nhận diện cấp định tuyến lần đầu?
- Ai xác nhận ứng dụng dùng đúng phiên bản quy tắc?

Mỗi câu hỏi cần một người hoặc một vai trò có năng lực và phạm vi. Nếu không có người phù hợp, ghi thiếu năng lực rà soát và tìm nguồn hỗ trợ; không biến ô trống thành “không cần rà soát”.

### 4.3. Xác lập người phê duyệt từ căn cứ quyền hạn

Quyền phê duyệt cần nêu:

| Thành phần | Ví dụ cần điền |
|---|---|
| Đối tượng | quy tắc tiếp nhận và định tuyến phiếu |
| Phạm vi | loại phiếu, đơn vị hoặc kênh đã được giao |
| Loại thay đổi | sửa mô tả, thay đổi logic, thay đổi ngưỡng hoặc mở rộng phạm vi |
| Căn cứ | văn bản phân quyền hoặc xác nhận của người có quyền giao |
| Giới hạn | không tự thay chính sách nguồn ngoài thẩm quyền |
| Người thay thế | chỉ định và điều kiện được thay theo quy định |
| Hiệu lực | thời điểm bắt đầu, kết thúc hoặc điều kiện chấm dứt quyền |
| Bằng chứng | nơi lưu và cách truy xuất xác nhận |

Nếu chưa có căn cứ cho người duyệt thay đổi ngưỡng, hồ sơ cần ghi “chưa xác lập thẩm quyền cho loại thay đổi này”. Người đang bận hoặc im lặng không tạo ra quyền cho người khác ký thay.

### 4.4. Phân biệt người sở hữu nguồn và người sở hữu mô hình

Một nhóm có thể sở hữu mô hình dùng lại một chính sách do nhóm khác quản lý. Chủ sở hữu mô hình phải bảo đảm logic khớp nguồn; họ không tự được sửa nguồn.

Ví dụ giả lập: chủ quy trình tiếp nhận phiếu quản trị quyết định định tuyến, nhưng ngưỡng duyệt nằm trong bộ quy tắc được cấp có thẩm quyền giao riêng. Thay đổi cách hiển thị thông báo có thể thuộc phạm vi chủ quy trình; thay `20000000` thành số khác cần người có quyền đối với ngưỡng. Cách chia này chỉ được dùng sau khi phạm vi thật đã được xác nhận.

## 5. Lập hồ sơ quyết định và danh sách người giữ vai trò

### 5.1. Mẫu hồ sơ

```text
Mã quyết định:
Tên và câu hỏi cần trả lời:
Mục tiêu nghiệp vụ:
Phạm vi và điều không thuộc phạm vi:
Đầu vào, đơn vị, nguồn dữ liệu:
Đầu ra và ý nghĩa:
Nguồn quy tắc, phiên bản, mốc hiệu lực:
Chủ sở hữu theo vai trò:
Người hiện giữ vai trò và mốc nhận trách nhiệm:
Người soạn/mô hình hóa:
Người rà soát theo từng phạm vi:
Người phê duyệt từng loại thay đổi:
Căn cứ quyền phê duyệt và giới hạn:
Người thay thế, điều kiện thay thế:
Nơi lưu nhận xét, kiểm thử và xác nhận:
Hệ thống/quy trình sử dụng:
Chỉ số, nguồn đo và người theo dõi:
Điều kiện cần rà soát lại:
Đầu mối xử lý sự cố và xung đột:
```

Danh sách vai trò cần gắn tới người thực tế hoặc một nhóm có người đại diện được chỉ định. Ghi “phòng nghiệp vụ” mà không có đầu mối tiếp nhận thường khiến yêu cầu rà soát không có người xử lý. Cũng không nên chỉ ghi tên cá nhân mà thiếu chức năng, vì khi đổi người sẽ mất cơ sở xác định người thay.

Mốc nhận trách nhiệm giúp biết ai đang giữ vai trò tại thời điểm một phiên bản được duyệt. Người mới không tự chịu trách nhiệm cho việc phê duyệt trước đó, nhưng cần nhận đủ hồ sơ để duy trì và xử lý vấn đề đang mở.

### 5.2. Ví dụ danh mục cho tình huống phiếu

| Mã giả lập | Câu hỏi | Chủ sở hữu theo vai trò đề xuất | Rà soát trọng tâm |
|---|---|---|---|
| DEC-AMOUNT | số tiền có là số nguyên dương không? | chủ quy trình tiếp nhận phiếu | định nghĩa tiền, đơn vị và đầu vào thiếu/sai kiểu |
| DEC-DOCS | đủ chứng từ, thiếu hay cần xác minh? | chủ quy trình tiếp nhận phiếu | danh mục chứng từ và ý nghĩa trạng thái |
| DEC-LEVEL | phiếu đủ điều kiện thuộc cấp nào? | chủ quy trình định tuyến phiếu | ngưỡng, điểm biên và điều kiện gọi |

Ba quyết định có thể cùng một chủ sở hữu nếu phạm vi thực tế cho phép. Vẫn giữ mã riêng để biết lỗi số tiền, lỗi chứng từ hay lỗi cấp cần được sửa ở đâu. Không nhất thiết dựng ba hội đồng phê duyệt khác nhau chỉ vì đã phân rã mô hình.

Chưa có tên người thật trong dữ liệu học tập, nên bảng là mẫu phân công theo vai trò. Trước khi vận hành thật, cần điền người giữ vai trò, căn cứ quyền và thời gian nhận trách nhiệm; bài học không tự bổ nhiệm ai vào tổ chức của người đọc.

## 6. Dùng ma trận trách nhiệm mà không làm mờ quyền duyệt

### 6.1. RACI hỗ trợ điều gì?

RACI thường dùng để phân biệt người thực hiện (Responsible), người chịu trách nhiệm về kết quả của hoạt động (Accountable), người được tham vấn (Consulted) và người được thông báo (Informed). Ma trận cần có hoạt động đủ cụ thể; mỗi hàng nên có một đầu mối chịu trách nhiệm cuối cùng theo quy ước đã thống nhất. Tham khảo cách dùng tại [University of Leeds — RACI process](https://deliveringresults.leeds.ac.uk/delivering-results-themes/people/stakeholders-2/raci-process/).

RACI không tự chứa căn cứ phân quyền. Chữ `A` không tạo quyền ký nếu tổ chức chưa giao quyền đó. Ma trận cũng không tự xác định chất lượng một nhận xét rà soát. Vì vậy cần đi cùng hồ sơ vai trò, tiêu chí hoàn tất và bằng chứng.

Trong ví dụ dưới đây, mỗi hàng có đúng một `A`. `A/R` nghĩa cùng một vai trò vừa chịu trách nhiệm kết quả vừa thực hiện hoạt động đó, khi được tổ chức cho phép. Mã này không hợp thức hóa việc tự rà soát hay tự phê duyệt nếu phạm vi yêu cầu tách người.

### 6.2. Ma trận mẫu

Các cột: `O` — chủ sở hữu; `BA` — người soạn; `RV` — người rà soát được chỉ định; `AP` — người có quyền duyệt quy tắc; `OPS` — đầu mối vận hành và đo lường. Đây là vai trò giả lập, chưa thay cho phân công cá nhân.

| Hoạt động | O | BA | RV | AP | OPS | Bằng chứng hoàn tất |
|---|---|---|---|---|---|---|
| Chốt câu hỏi, phạm vi và nguồn | A | R | C | C | C | hồ sơ quyết định có ranh giới |
| Soạn logic và ca chấp nhận | A | R | C | I | C | bản mô hình gắn nguồn và phiên bản |
| Rà soát trong phạm vi được giao | C | C | A/R | I | C | kết luận, nhận xét và bằng chứng rà soát |
| Giải quyết nhận xét, hoàn thiện hồ sơ | A | R | C | C | C | danh mục ý kiến đã có cách xử lý |
| Cho phép quy tắc có hiệu lực trong phạm vi đã giao | R | C | C | A | I | xác nhận phê duyệt đúng phiên bản |
| Theo dõi sai cấp, chờ và phản hồi | A | C | C | I | R | báo cáo đo, lỗi và hành động theo dõi |
| Bàn giao chủ sở hữu | A/R | C | I | C | C | hồ sơ bàn giao được tiếp nhận theo quy định |

Trong hàng rà soát, `A` chỉ áp dụng cho chất lượng và kết luận của hoạt động rà soát. Người rà soát không vì thế trở thành người có quyền phê duyệt chính sách. Trong hàng cho quy tắc có hiệu lực, `AP` là người chịu trách nhiệm hành động phê duyệt; chủ sở hữu vẫn giữ trách nhiệm duy trì quyết định sau đó.

Nếu có nhiều người rà soát, tách hàng theo phạm vi hoặc chỉ định người điều phối kết luận và giữ kết luận riêng của từng chuyên môn. Không ghi bốn người cùng `A` rồi kỳ vọng trách nhiệm sẽ tự được chia.

Quyền triển khai phần mềm chưa được thể hiện trong ma trận mẫu vì bài tập đang thiết lập quản trị nội dung quyết định. Nếu cùng hồ sơ có phát hành phần mềm, bổ sung hoạt động và người có thẩm quyền của quy trình phát hành; không mặc nhiên dùng `AP` cho cả hai quyền.

## 7. Tạo luồng bàn giao có đầu ra kiểm chứng được

### 7.1. Từ đề xuất đến hồ sơ sẵn sàng trình duyệt

Luồng đề xuất:

```mermaid
flowchart LR
    A[Đề xuất và xác định chủ sở hữu] --> B[Soạn logic và ca chấp nhận]
    B --> C[Rà soát theo phạm vi]
    C --> D{Đã xử lý điểm chặn?}
    D -- Chưa --> B
    D -- Rồi --> E[Người có thẩm quyền xét phiên bản cụ thể]
    E --> F{Kết luận}
    F -- Cần sửa --> B
    F -- Chưa duyệt --> G[Giữ trạng thái chưa có hiệu lực]
    F -- Được duyệt --> H[Ghi phạm vi và mốc hiệu lực]
    H --> I[Theo dõi và tiếp nhận vấn đề]
```

Sơ đồ này mô tả cơ chế quản trị giả lập, không phải BPMN hoặc quy trình bắt buộc theo DMN. Việc triển khai lên hệ thống nằm trong quy trình phát hành tương ứng.

### 7.2. Gói hồ sơ chuyển cho người rà soát

Một gói đủ dùng nên có:

- câu hỏi quyết định, phạm vi và đầu ra;
- nguồn quy tắc và những điều đang được coi là giả định;
- phiên bản mô hình đang xem, chênh lệch nếu là sửa đổi;
- danh sách dữ liệu đầu vào và định nghĩa mã trạng thái;
- ca chấp nhận, nhất là biên và trường hợp bị chặn;
- câu hỏi mà từng người được yêu cầu xác nhận;
- thời hạn phản hồi đã được thống nhất và nơi lưu nhận xét.

Người rà soát có thể trả “chưa đủ điều kiện rà soát” nếu thiếu nguồn hay thiếu dữ liệu cần thiết. Không đo hiệu quả của họ bằng thời gian chờ từ lúc một hồ sơ chưa đủ đã được gửi đến mà không ghi nhận lý do thiếu.

### 7.3. Gói hồ sơ chuyển cho người phê duyệt

Ngoài nội dung trên, cần có:

- kết luận rà soát theo từng phạm vi;
- các ý kiến trái chiều, cách xử lý và điểm còn mở;
- tác động dự kiến đến người dùng, dữ liệu, hệ thống và chỉ số;
- phạm vi và mốc hiệu lực được đề nghị;
- căn cứ cho quyền của người đang được yêu cầu duyệt;
- kế hoạch theo dõi hoặc điều kiện phải kiểm tra trước khi có hiệu lực.

Kết quả phê duyệt cần gắn với một phiên bản nhận diện được. Sau khi duyệt, nếu sửa nội dung làm thay đổi hành vi hoặc phạm vi, phải quay lại cách phân loại và thẩm quyền đã thống nhất; không dùng chữ ký của bản cũ như bằng chứng cho mọi bản sau.

### 7.4. Kết luận rà soát và kết luận phê duyệt

| Kết luận | Ý nghĩa đề xuất | Được phép làm tiếp |
|---|---|---|
| Rà soát đạt trong phạm vi | đã kiểm tra các câu hỏi được giao | tổng hợp vào gói trình duyệt |
| Rà soát cần sửa | còn vấn đề được mô tả | sửa, lưu cách giải quyết, rà lại phần bị ảnh hưởng |
| Chưa đủ bằng chứng | thiếu nguồn hoặc thông tin để kết luận | bổ sung bằng chứng; không ghi là đã đạt |
| Duyệt phiên bản và phạm vi cụ thể | người có quyền đã cho phép theo điều kiện ghi nhận | thực hiện bước tiếp theo theo quy trình đã giao |
| Duyệt có điều kiện | chỉ được có hiệu lực sau khi điều kiện cụ thể hoàn tất, nếu cơ chế này được tổ chức cho phép | lưu điều kiện và người xác nhận; chưa coi là đủ điều kiện trước khi hoàn tất |
| Chưa duyệt hoặc từ chối | phiên bản chưa được phép có hiệu lực | giữ trạng thái phù hợp, xử lý lý do theo quy trình |

Không coi im lặng là đồng ý khi chưa có cơ chế rõ ràng được người có thẩm quyền cho phép. Một email không trả lời không chứng minh người nhận đã rà soát hoặc phê duyệt.

## 8. Thực hành phân công cho quyết định tiếp nhận và định tuyến phiếu

### 8.1. Quy tắc và ranh giới của tình huống giả lập

Dùng dữ kiện học tập sau:

1. Trước tiên kiểm tra số tiền là số nguyên dương, đơn vị đồng.
2. Nếu số tiền hợp lệ nhưng phiếu thiếu chứng từ, trả lại bổ sung trước khi chọn cấp duyệt.
3. Với phiếu hợp lệ và đủ chứng từ, trưởng bộ phận duyệt dưới `20000000` đồng; giám đốc duyệt từ `20000000` đồng.
4. Đo thời gian chờ và tỷ lệ sai cấp.

Phạm vi bài tập là thiết lập ai duy trì, rà soát và phê duyệt việc diễn đạt các quy tắc trên. Chưa có quy tắc cho một người cụ thể được ký thay, phê duyệt cuối cùng, thanh toán hoặc bỏ qua chứng từ. Không tự thêm các quyền đó vào ma trận.

### 8.2. Phân công theo câu hỏi cần xác nhận

| Nội dung | Người thực hiện/đầu mối đề xuất | Ai cần xác nhận hoặc quyết định? |
|---|---|---|
| Định nghĩa số nguyên dương, đơn vị đồng | BA soạn; chủ sở hữu điều phối | chuyên gia nghiệp vụ về dữ liệu tiền rà soát, người có quyền duyệt quy tắc xác nhận trong phạm vi |
| Ý nghĩa đủ hoặc thiếu chứng từ | BA ghi rõ trạng thái và hành động | đầu mối quản lý chứng từ rà soát nguồn và danh mục |
| Thứ tự kiểm tra | BA mô hình hóa | người rà soát nghiệp vụ và mô hình xác nhận không chọn cấp trước khi tiếp nhận đạt |
| Ngưỡng dưới/từ 20 triệu | BA diễn đạt điểm biên | người rà soát đối chiếu nguồn; người có thẩm quyền đối với quy tắc duyệt phiên bản |
| Ánh xạ cấp sang người đang giữ vị trí | đầu mối vận hành theo cơ chế đã được giao | người quản lý phân công nhân sự xác nhận; không suy từ riêng bảng ngưỡng |
| Log cấp lần đầu và thời điểm chờ | đầu mối vận hành phối hợp đội dữ liệu | chủ sở hữu thống nhất định nghĩa đo, người phụ trách dữ liệu rà soát khả năng cung cấp |
| Lỗi hoặc trường hợp không rõ | đầu mối tiếp nhận vấn đề | chủ sở hữu phân loại, chuyển đúng người có quyền giải quyết |

“Người có quyền duyệt quy tắc” trong bảng cần được điền bằng vai trò và người cụ thể của tổ chức. Không tự điền “giám đốc” chỉ vì giám đốc là cấp duyệt của phiếu từ 20 triệu.

### 8.3. Bộ ca chấp nhận mà người rà soát cần nhìn thấy

| Ca giả lập | Số tiền | Chứng từ | Kết quả mong đợi |
|---|---:|---|---|
| T01 | `0` | đủ | sai số tiền, chưa chọn cấp |
| T02 | `-100` | thiếu | sai số tiền trước; chưa dùng chứng từ để chọn cấp |
| T03 | `12500000.50` | đủ | số tiền không nguyên, chưa chọn cấp |
| T04 | `null` | đủ | thiếu giá trị tiền, chưa chọn cấp |
| T05 | `12000000` | thiếu | trả bổ sung chứng từ, chưa chọn cấp |
| T06 | `19999999` | đủ | trưởng bộ phận |
| T07 | `20000000` | đủ | giám đốc |
| T08 | `20000001` | đủ | giám đốc |

Nếu có thêm trạng thái chứng từ chưa biết, cần bổ sung cách xử lý được chủ sở hữu và người có thẩm quyền thống nhất. Phương án đề xuất là cần xác minh, chưa chọn cấp; không coi chưa biết là đủ.

Bảng này là ca chấp nhận đề xuất để các vai trò rà soát. Nó không chứng minh một hệ thống đã chạy đúng. Hồ sơ triển khai cần ghi kết quả thực tế, môi trường, phiên bản và người xác nhận theo quy trình của dự án.

### 8.4. Ví dụ gói trình duyệt

```text
Mã hồ sơ: GOV-ROUTE-01 (giả lập)
Đối tượng: bộ quyết định tiếp nhận và chọn cấp cho phiếu trong phạm vi học tập
Phiên bản đề nghị: v1.0
Nguồn: dữ kiện quy tắc giả lập được cung cấp trong bài
Chủ sở hữu đề xuất: chủ quy trình tiếp nhận và định tuyến phiếu
Người soạn: BA được phân công
Rà soát:
  - nghiệp vụ tiền/chứng từ;
  - logic mô hình và ca biên;
  - dữ liệu đầu vào, log cấp lần đầu và mốc thời gian.
Người có quyền duyệt: cần được xác lập theo phân quyền của tổ chức
Nội dung xin duyệt: logic, phạm vi, đầu ra và điều kiện có hiệu lực của v1.0
Không bao gồm: quyền thanh toán, quyền ký thay hay triển khai tự động
Điểm chặn trước khi dùng thật:
  - điền người giữ từng vai trò và căn cứ quyền;
  - xác nhận hệ thống áp dụng đúng điều kiện tiền → chứng từ → cấp;
  - có bằng chứng rà soát và kiểm thử phù hợp;
  - hoàn tất các điều kiện của quy trình phát hành nếu có phần mềm.
```

Hồ sơ trên cố ý để mở người duyệt vì tình huống không cung cấp cơ cấu quyền thật. Trong công việc, BA cần làm rõ với đầu mối có quyền phân công; không tự kết luận “ai cũng đã đồng ý” từ việc có mặt trong cuộc họp.

## 9. Xử lý bất đồng, kiêm nhiệm và thay thế

### 9.1. Khi người rà soát và chủ sở hữu không thống nhất

Giả sử người vận hành muốn đưa phiếu đúng `20000000` về trưởng bộ phận để bớt chờ. Người rà soát đối chiếu nguồn và kết luận phải là giám đốc.

Cách xử lý đề xuất:

1. Ghi nhận ý kiến và lý do, gắn tới điểm biên đang tranh luận.
2. Tách hai vấn đề: logic v1.0 có khớp quy tắc đã cho không, và có nên đề xuất thay đổi chính sách trong tương lai không.
3. Giữ v1.0 theo nguồn hiện tại; không sửa lén ngưỡng để đáp ứng mục tiêu giảm chờ.
4. Nếu muốn thay ngưỡng, tạo đề xuất thay đổi riêng, phân tích tác động và xác định người có quyền đối với thay đổi đó.
5. Lưu kết luận, người có quyền kết luận, phiên bản và dữ liệu làm căn cứ.

Chủ sở hữu điều phối giải quyết, nhưng không tự được phủ quyết nguồn quy tắc ngoài phạm vi quyền. Người rà soát cũng không tự thay ngưỡng chỉ vì đã phát hiện vấn đề.

### 9.2. Khi hai nguồn quy tắc mâu thuẫn

Nếu hai tài liệu đang được viện dẫn có ngưỡng khác nhau, trước hết xác minh phạm vi và hiệu lực. Có thể chúng áp dụng cho loại phiếu, đơn vị hoặc thời kỳ khác nhau. Nếu vẫn mâu thuẫn:

- ghi rõ hai nguồn và ví dụ đầu ra khác nhau;
- xác định ai có quyền giải thích hoặc thay thế nguồn;
- ghi trạng thái chưa giải quyết cho phần bị ảnh hưởng;
- dùng cơ chế xử lý tạm thời đã được cho phép, nếu có;
- không để người viết mô hình tự chọn tài liệu thuận tiện hơn.

Không có quy tắc chung rằng tài liệu mới nhất theo ngày lưu tệp luôn có thẩm quyền cao nhất. Cần xem hiệu lực và quyền ban hành theo cơ chế của tổ chức.

### 9.3. Khi một người giữ nhiều vai trò

Nhóm nhỏ có thể để chủ sở hữu đồng thời soạn đặc tả. Điều đó không tự tạo lỗi, nhưng cần xem mức ảnh hưởng và yêu cầu phân quyền. Cơ chế đề xuất:

- ghi rõ cá nhân đang thực hiện hành động với vai trò nào;
- chỉ định người khác rà soát phần có ảnh hưởng đáng kể nếu điều kiện của tổ chức yêu cầu hoặc nhóm thống nhất áp dụng;
- không dùng cùng một xác nhận để vừa thay cho rà soát độc lập vừa thay cho phê duyệt;
- lưu giới hạn của việc kiêm nhiệm và người đã cho phép cách tổ chức đó.

Không tuyên bố mọi tổ chức bắt buộc phải có ba người khác nhau. Cũng không mặc nhiên để một người soạn, tự rà soát và tự duyệt chỉ vì công cụ cho phép. Cách bố trí phải phù hợp quyền đã được giao và bằng chứng cần có.

### 9.4. Khi người phê duyệt vắng mặt

Cần xác lập trước người thay thế và phạm vi thay thế. Hồ sơ đề xuất nêu:

- người giao và người nhận quyền;
- loại quyết định, giới hạn và khoảng thời gian;
- điều kiện kích hoạt, cách nhận biết quyền đang hiệu lực;
- cách lưu hành động đã thực hiện và kết thúc quyền thay thế.

Một lịch nghỉ hoặc tin nhắn “nhờ xem giúp” không nhất thiết là ủy quyền phê duyệt. Nếu chưa có người thay hợp lệ, chuyển đến đầu mối có quyền phân công để xử lý. Không coi quá hạn phản hồi là được duyệt.

### 9.5. Khi bàn giao chủ sở hữu

Bàn giao gồm ít nhất:

| Thành phần | Cần chuyển giao |
|---|---|
| Danh mục đang quản trị | quyết định, phiên bản còn hiệu lực, phạm vi và hệ thống dùng |
| Căn cứ | nguồn quy tắc, phân quyền, xác nhận và mốc hiệu lực |
| Công việc đang mở | nhận xét, đề xuất thay đổi, lỗi và ngoại lệ chưa giải quyết |
| Bằng chứng | kết luận rà soát, kết quả kiểm thử, lịch sử phê duyệt |
| Vận hành | chỉ số, log, người tiếp nhận phản hồi và cách xử lý sự cố |
| Trách nhiệm | mốc bàn giao, người tiếp nhận và căn cứ bổ nhiệm/thay đổi vai trò |

Người cũ chuẩn bị bàn giao không tự có quyền bổ nhiệm người mới nếu quyền đó thuộc một đầu mối khác. Cần phân biệt hoạt động chuyển hồ sơ với hành động giao quyền sở hữu.

## 10. Thể hiện nguồn thẩm quyền trên mô hình DMN

DMN có khái niệm Knowledge Source để chỉ nguồn thẩm quyền cho một Decision hoặc Business Knowledge Model; Authority Requirement thể hiện sự phụ thuộc vào nguồn hướng dẫn hoặc tri thức đó. Nguồn có thể là tài liệu chính sách hoặc đầu mối chuyên môn, tùy cách mô hình hóa. Đặc tả không biến các quan hệ này thành cơ chế chạy quy trình phê duyệt. Xem phần 6.2.2.3 của [OMG DMN 1.3](https://www.omg.org/spec/DMN/1.3/PDF).

Ví dụ áp dụng:

- DEC-LEVEL liên kết tới nguồn quy tắc ngưỡng duyệt;
- hồ sơ quyết định ghi ai chịu trách nhiệm duy trì và giải thích nguồn;
- bảng vai trò ghi ai rà soát, ai được quyền duyệt phiên bản;
- hệ thống quản lý quyền kiểm soát ai được sửa, xác nhận hoặc phát hành theo phân công đã có.

Một hình nối nguồn tới quyết định không cấp quyền ký cho một tài khoản. Một tài khoản có quyền sửa tệp cũng không vì thế có thẩm quyền nghiệp vụ. BA cần giữ liên kết giữa mô hình, hồ sơ phân công và cách hệ thống thực thi quyền; ba thứ phải khớp nhưng có chức năng khác nhau.

Không bắt buộc nhét toàn bộ ma trận nhân sự vào DRD. Có thể dùng mã quyết định ổn định để tham chiếu hồ sơ quản trị bên ngoài mô hình. Khi thay người, cập nhật hồ sơ vai trò và đánh giá xem mô hình hoặc nguồn thẩm quyền có cần sửa không.

## 11. Gắn trách nhiệm với chỉ số và phản hồi

### 11.1. Phân biệt hai loại thời gian chờ

Trong quản trị quyết định có ít nhất hai dòng công việc:

1. Hồ sơ quy tắc chờ người rà soát hoặc người phê duyệt quản trị.
2. Phiếu nghiệp vụ chờ cấp xử lý sau khi đã đủ điều kiện.

Không trộn hai loại thời gian vào cùng một chỉ số. Ví dụ, “hồ sơ mô hình chờ rà soát ba ngày” không phải “phiếu chi chờ giám đốc ba ngày”. Mỗi chỉ số phải có đối tượng, điểm bắt đầu, điểm kết thúc, trạng thái còn mở và người theo dõi rõ ràng.

Nếu nhóm muốn cam kết phản hồi trong một số ngày làm việc, đó là thỏa thuận cần xác nhận với người giữ vai trò. BA không tự gán thời hạn trong ma trận rồi coi là cam kết đã được chấp nhận.

### 11.2. Thời gian chờ của phiếu nghiệp vụ

Định nghĩa đề xuất cho tình huống:

```text
Thời gian chờ đã kết thúc = bắt đầu xử lý tại cấp duyệt − vào hàng đợi cấp duyệt
Tuổi hàng đợi đang mở = mốc báo cáo − vào hàng đợi cấp duyệt
```

Hàng đợi cấp duyệt chỉ bắt đầu sau khi phiếu hợp lệ và đủ chứng từ. Bắt đầu xử lý khác thời điểm phê duyệt xong. Nếu thiếu log, giữ trạng thái chưa xác định; không thay bằng thời gian chờ bằng không.

Ví dụ giả lập, cùng ngày và múi giờ, mốc báo cáo 11:00:

| Phiếu | Số tiền/chứng từ | Vào hàng đợi | Bắt đầu xử lý | Cấp lần đầu |
|---|---|---|---|---|
| M1 | `15000000`, đủ | 08:00 | 08:30 | trưởng bộ phận |
| M2 | `20000000`, đủ | 08:10 | 08:50 | trưởng bộ phận |
| M3 | `25000000`, đủ | 08:10 | còn mở | giám đốc |
| M4 | `19000000`, đủ | 08:20 | 09:00 | trưởng bộ phận |

M1 chờ `30` phút, M2 `40` phút, M4 `40` phút. M3 có tuổi hàng đợi `170` phút tại 11:00; thời gian chờ đã kết thúc chưa có. Không cho M3 giá trị `0` để tính trung bình.

Chủ sở hữu xác nhận định nghĩa đo; đầu mối vận hành hoặc dữ liệu cung cấp log; người rà soát kiểm tra cách tính theo phạm vi được giao. Chỉ số cao là tín hiệu cần phân tích, chưa đủ để kết luận lỗi do một cá nhân hoặc do chính ngưỡng duyệt.

### 11.3. Tỷ lệ sai cấp và mẫu số

Định nghĩa đề xuất:

```text
Tỷ lệ sai cấp lần đầu =
  số phiếu hợp lệ, đủ chứng từ bị định tuyến sai ngay lần đầu
  / số phiếu hợp lệ, đủ chứng từ được định tuyến lần đầu × 100%
```

Trong M1–M4, chỉ M2 sai: đúng `20000000` phải đến giám đốc. Tỷ lệ là `1 / 4 × 100% = 25%`. Dù M2 được chuyển lại đúng cấp sau đó, cấp lần đầu vẫn là sai để phục vụ đo lường.

Giả sử có thêm một phiếu `12000000` nhưng thiếu chứng từ bị đưa vào trưởng bộ phận. Đây là vi phạm điều kiện tiếp nhận cần theo dõi riêng, không cộng vào mẫu số bốn phiếu đủ điều kiện để làm loãng hoặc thay đổi chỉ số sai cấp. Chủ sở hữu cần điều phối xử lý cả hai nhóm lỗi.

Nếu cấp lần đầu của một phiếu đủ điều kiện bị thiếu log, chưa thể gọi là đúng. Khi đó báo số phiếu có bằng chứng, số phiếu chưa xác định và độ bao phủ; chỉ tính tỷ lệ quan sát được trên tập có đủ log và ghi rõ giới hạn. Nếu mẫu số bằng không, trả trạng thái chưa có dữ liệu đo, không công bố `0%`.

### 11.4. Quy trách nhiệm để sửa đúng chỗ

Một ca sai cấp có thể xuất phát từ:

- nguồn quy tắc bị diễn đạt sai;
- mô hình dùng `>` thay vì `>=`;
- hệ thống đang gọi phiên bản cũ;
- số tiền bị gửi sai đơn vị;
- ánh xạ vai trò sang người xử lý đã hết hiệu lực;
- người vận hành chuyển khác kết quả mà không có căn cứ;
- log thiếu khiến việc đối soát chưa đúng.

Chủ sở hữu tiếp nhận và phân loại, tìm bằng chứng rồi chuyển phần sửa cho người đúng trách nhiệm. Không tự kết luận BA, lập trình viên hoặc người duyệt phiếu chịu lỗi chỉ từ một tỷ lệ tổng hợp.

Nếu cần sửa logic, người soạn và người rà soát xử lý theo quy trình; người có quyền duyệt xác nhận thay đổi trong phạm vi. Nếu cần đổi chính sách nguồn, phải tới người có quyền với chính sách. Nếu chỉ là thiếu log, có thể cần sửa hợp đồng dữ liệu và xác minh lại phép đo.

Chưa có dữ liệu trước/sau trong bài nên không thể tuyên bố phân công vai trò đã giảm chờ hoặc giảm sai cấp bao nhiêu phần trăm. Muốn đánh giá giá trị sau thay đổi cần đường cơ sở, khoảng đo và tập dữ liệu so sánh phù hợp.

## 12. Mở rộng cách phân công sang các tình huống độc lập

Các ví dụ dưới đây minh họa ranh giới vai trò, không gộp dữ liệu hoặc thẩm quyền giữa các bài thực hành.

| Tình huống giả lập | Chủ sở hữu cần duy trì điều gì? | Người rà soát cần kiểm tra gì? | Ranh giới phê duyệt cần làm rõ |
|---|---|---|---|
| Đơn `900000`, hoàn `300000` và `200000`, yêu cầu thứ hai gửi trùng | quy tắc nhận diện yêu cầu đã ghi nhận và ảnh chụp đối soát | bản trùng không thành lần hoàn thứ ba; số dư sau hai lần hoàn gốc là `400000` | duyệt quy tắc chống lặp khác với duyệt một giao dịch hoàn hoặc ghi sổ |
| Fit-Gap hai phương án CRM | yêu cầu và căn cứ phân loại phù hợp/chênh lệch của từng phương án | bằng chứng và trạng thái chưa biết, không suy tính năng từ cảm nhận | xác nhận kết quả đánh giá khác với quyền chọn mua hoặc ký hợp đồng |
| Ba hồ sơ nhà cung cấp độc lập với CRM | điều kiện vào vòng chấm và lý do loại | loại bên chưa chứng minh đủ điều kiện trước khi chấm; không gán điểm để lấp dữ liệu thiếu | duyệt tiêu chí, duyệt kết quả chấm và quyết định lựa chọn có thể là các quyền khác nhau |
| API giao hàng theo mã vận đơn và mã sự kiện | hợp đồng thứ tự, khóa đối soát và cách khôi phục | sự kiện đến muộn, gửi trùng hoặc nghi thất lạc; nguồn kỳ vọng và log nhận | duyệt cách phân loại không tự cho phép sửa trạng thái giao hàng ngoài phạm vi đã giao |

Một nhà cung cấp có thể hỗ trợ soạn hoặc rà soát kỹ thuật nhưng không tự trở thành chủ sở hữu quyết định nghiệp vụ. Đội nội bộ vẫn cần xác định ai nhận trách nhiệm sau khi bàn giao sản phẩm và ai giữ quyền thay đổi tiêu chí.

## 13. Bài tập

### Bài 1 — Nhận diện vai trò

Trong một nhóm giả lập:

- BA viết bảng ngưỡng và ca chấp nhận;
- chuyên gia chứng từ xác nhận thế nào là `FULL`;
- chủ quy trình chịu trách nhiệm theo dõi lỗi và duy trì hồ sơ;
- một người được tổ chức giao quyền duyệt quy tắc trong phạm vi cụ thể;
- trưởng bộ phận và giám đốc xử lý từng phiếu theo ngưỡng.

Gán từng người vào vai trò phù hợp. Nêu hai việc không thể suy ra chỉ từ việc giám đốc duyệt phiếu từ 20 triệu.

### Bài 2 — Điền một hồ sơ quyết định

Chọn DEC-LEVEL và lập hồ sơ ngắn gồm:

1. câu hỏi, đầu vào, đầu ra và điều kiện gọi;
2. chủ sở hữu, người soạn, người rà soát theo phạm vi;
3. người có quyền duyệt và căn cứ cần tìm;
4. ba ca biên `19999999`, `20000000`, `20000001`;
5. việc phải làm khi chứng từ thiếu hoặc số tiền không phải số nguyên dương.

Không tự dùng chức danh cấp duyệt phiếu làm căn cứ quyền duyệt thay đổi quy tắc.

### Bài 3 — Sửa một ma trận có vấn đề

Nhóm ghi:

```text
Hoạt động: "Quản lý toàn bộ quyết định"
BA: A
Chủ sở hữu: A
Người rà soát: A
Giám đốc: A
Bằng chứng: "đã trao đổi trong cuộc họp"
```

Chỉ ra ít nhất bốn điểm cần làm rõ. Tách thành các hoạt động có đầu ra, một đầu mối chịu trách nhiệm kết quả cho mỗi hàng và đúng người có thẩm quyền phê duyệt.

### Bài 4 — Bất đồng về ngưỡng và người duyệt vắng mặt

Người vận hành muốn chuyển phiếu đúng `20000000` về trưởng bộ phận để giảm chờ. Người phê duyệt quản trị đang nghỉ và không có thông tin về người được ủy quyền.

Mô tả cách chủ sở hữu xử lý mà vẫn giữ quy tắc đang có. Nêu bằng chứng cần có nếu sau này thay đổi ngưỡng hoặc giao người duyệt thay.

### Bài 5 — Đo và phân loại trách nhiệm

Dùng bảng M1–M4:

1. tính thời gian chờ đã kết thúc của M1, M2, M4 và tuổi hàng đợi M3;
2. tính tỷ lệ sai cấp lần đầu;
3. xử lý riêng phiếu `12000000` thiếu chứng từ bị chọn cấp;
4. phân công ai chốt định nghĩa đo, ai cung cấp log, ai rà soát phép đo và ai điều phối sửa nguyên nhân;
5. nêu vì sao chưa thể tuyên bố đã cải thiện một tỷ lệ phần trăm cụ thể.

## 14. Tự đối chiếu đáp án

### Đáp án Bài 1

BA là người soạn. Chuyên gia chứng từ là người rà soát trong phạm vi chứng từ. Chủ quy trình giữ vai trò chủ sở hữu theo phân công giả lập. Người được giao quyền duyệt quy tắc là người phê duyệt quản trị. Trưởng bộ phận và giám đốc là các cấp xử lý phiếu.

Không suy ra giám đốc có quyền sửa ngưỡng hoặc cho phép triển khai mô hình chỉ từ quyền duyệt một phiếu từ 20 triệu. Cũng chưa có căn cứ để suy quyền ký thay, thanh toán hay bỏ qua chứng từ.

### Đáp án Bài 2

DEC-LEVEL trả lời: “Phiếu đã hợp lệ và đủ chứng từ thuộc cấp duyệt nào?”. Đầu vào là số tiền theo đồng đã xác thực cùng căn cứ tiếp nhận đạt; đầu ra là trưởng bộ phận hoặc giám đốc. Điều kiện gọi là số nguyên dương và đủ chứng từ.

Chủ sở hữu theo vai trò đề xuất là chủ quy trình định tuyến; BA soạn; người rà soát nghiệp vụ đối chiếu nguồn ngưỡng, người rà soát mô hình kiểm tra điều kiện gọi và điểm biên, đầu mối tích hợp xác nhận cách dùng đầu ra. Người duyệt phải được xác định từ phân quyền cho nội dung này; tình huống chưa cung cấp tên hoặc chức danh đủ để điền sẵn.

`19999999` thuộc trưởng bộ phận; `20000000` và `20000001` thuộc giám đốc. Phiếu thiếu chứng từ phải trả bổ sung trước khi chọn cấp; số tiền không hợp lệ bị dừng ở bước tiền. Không trả một cấp mặc định để lấp đầu vào lỗi.

### Đáp án Bài 3

Các vấn đề gồm: hoạt động quá rộng, bốn `A` cùng hàng, không có người thực hiện rõ, phạm vi rà soát không xác định, không có căn cứ quyền của giám đốc và không có bằng chứng gắn phiên bản.

Có thể tách thành chốt phạm vi, soạn mô hình, rà soát nghiệp vụ, rà soát dữ liệu/mô hình, giải quyết nhận xét, duyệt quy tắc và theo dõi. Mỗi hàng có một `A` theo quy ước. Kết luận rà soát gắn phạm vi và nhận xét; xác nhận phê duyệt gắn đúng phiên bản, phạm vi và mốc hiệu lực. Biên bản cuộc họp chỉ đủ nếu thể hiện rõ nội dung, người có quyền và kết luận cần xác nhận; sự có mặt không thay cho quyền phê duyệt.

### Đáp án Bài 4

Chủ sở hữu giữ đúng quy tắc hiện tại: đúng `20000000` thuộc giám đốc nếu phiếu hợp lệ và đủ chứng từ. Tách yêu cầu giảm chờ thành vấn đề cần phân tích, không sửa ngưỡng trong lúc xử lý phiếu.

Ghi đề xuất thay đổi, tác động, dữ liệu chờ và các phương án; xác định người có quyền đối với ngưỡng. Khi người duyệt vắng, tìm căn cứ người thay hợp lệ hoặc chuyển đến đầu mối có quyền phân công. Không coi im lặng là đồng ý và không để người soạn tự ký thay.

Nếu thay đổi được cho phép, cần xác nhận đúng phiên bản, căn cứ quyền, phạm vi, mốc hiệu lực, điều kiện áp dụng và hồ sơ rà soát. Nếu giao quyền thay thế, cần người giao, người nhận, giới hạn, thời gian và điều kiện kích hoạt.

### Đáp án Bài 5

M1 chờ `30` phút; M2 `40` phút; M4 `40` phút. M3 đang mở, tuổi hàng đợi tại 11:00 là `170` phút; chưa có thời gian chờ đã kết thúc.

M2 sai cấp, nên tỷ lệ sai cấp lần đầu là `1 / 4 = 25%`. Phiếu thiếu chứng từ bị chọn cấp là lỗi tiếp nhận riêng, không được thêm vào mẫu số bốn phiếu đủ điều kiện. Việc sửa cấp M2 về sau không xóa lỗi định tuyến lần đầu.

Chủ sở hữu chốt định nghĩa đo và điều phối xử lý. Đầu mối vận hành/dữ liệu cung cấp log; người có phạm vi phù hợp rà soát phép đo và dữ liệu. Người sửa cụ thể phụ thuộc nguyên nhân; người có quyền duyệt thay đổi xác nhận nếu phải thay logic hoặc chính sách.

Chưa có đường cơ sở và dữ liệu sau một thay đổi nên chưa thể kết luận đã giảm chờ hoặc sai cấp bao nhiêu phần trăm. Một phép tính đúng trên tập giả lập chỉ minh họa định nghĩa, chưa chứng minh giá trị triển khai.

## 15. Các lỗi thường gặp khi thiết lập vai trò

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Giao owner theo người giữ tệp | không có người chịu trách nhiệm với ý nghĩa quy tắc | gắn chủ sở hữu với mục tiêu và phạm vi nghiệp vụ |
| Ghi tên phòng ban chung chung | không có đầu mối nhận việc | ghi vai trò, người đang giữ và mốc nhận trách nhiệm |
| Nhầm cấp duyệt phiếu với người duyệt quy tắc | tạo quyền thay đổi không có căn cứ | tách đối tượng và căn cứ từng quyền |
| Một chữ ký bao trùm mọi phạm vi rà soát | thiếu bằng chứng chuyên môn | nêu câu hỏi và kết luận của từng người |
| Ma trận có nhiều `A` cho một hàng quá rộng | không rõ ai kết luận | tách hoạt động, một đầu mối chịu trách nhiệm theo quy ước |
| Có chữ `A` nhưng chưa được giao quyền | ma trận không thể thực thi | xác lập căn cứ quyền trước khi dùng |
| Sửa sau phê duyệt nhưng giữ xác nhận cũ | không biết bản nào đã được duyệt | gắn xác nhận với phiên bản và phân loại lại thay đổi |
| Người vắng mặt bị coi là đã đồng ý | thiếu phê duyệt hợp lệ | dùng cơ chế thay thế đã được cho phép |
| Chỉ đo tổng thời gian, không phân biệt đối tượng | không tìm được nơi chờ và trách nhiệm cải thiện | tách chờ rà soát quy tắc với chờ xử lý phiếu |
| Bàn giao tệp mà không bàn giao vấn đề mở | quyết định mất người duy trì | chuyển cả nguồn, quyền, log, chỉ số và công việc đang mở |

Một cơ chế phân công dùng được phải cho phép người mới tìm thấy đúng người, đúng phạm vi và đúng bằng chứng. Khi có lỗi hoặc yêu cầu thay đổi, hồ sơ cần chỉ ra ai tiếp nhận, ai kiểm tra, ai có quyền kết luận và ai theo dõi kết quả sau đó.