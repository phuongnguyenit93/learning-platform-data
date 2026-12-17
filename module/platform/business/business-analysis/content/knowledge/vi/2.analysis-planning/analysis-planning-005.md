# Thiết lập trách nhiệm, cơ chế phối hợp và thẩm quyền phê duyệt

Một yêu cầu không thể coi là đã được chấp thuận chỉ vì người có chức danh cao nhất trong cuộc họp nói “ổn”. Cần biết người đó có quyền quyết định nội dung nào, đã xem phiên bản nào và quyết định có điều kiện gì. Tương tự, giao việc cho “nhóm nghiệp vụ” chưa đủ nếu không có đầu mối tạo đầu ra, người xác nhận và cách xử lý khi ý kiến mâu thuẫn.

Trong chương **Lập kế hoạch phân tích** của module **BUSINESS_ANALYSIS**, thiết lập cơ chế này giúp hoạt động khảo sát, mô hình BPMN, quy tắc DMN, Fit–Gap, đặc tả và nghiệm thu có căn cứ nhất quán. Đối soát SQL, lựa chọn nhà cung cấp, phối hợp giữa các hệ thống và đánh giá giá trị sau thay đổi cũng cần những quyết định và trách nhiệm rõ ràng.

Theo IIBA, lập cơ chế quản trị BA bao gồm xác định người ra quyết định, cách kiểm soát thay đổi, ưu tiên, phê duyệt và thông tin cần cho quyết định. Các bảng và quy trình trong bài là gợi ý thực hành để áp dụng mục đích đó, không phải cơ cấu bắt buộc cho mọi tổ chức. [Nguồn: IIBA – Plan Business Analysis Governance](https://www.iiba.org/contentassets/d3ad7d1b730a4d5aa7c516b136111f0d/task-card-plan-business-analysis-governance.pdf).

## 1. Mục tiêu bài học

Sau bài học, bạn có thể:

- Phân công công việc theo đầu ra hoặc quyết định cụ thể.
- Phân biệt trách nhiệm thực hiện, trách nhiệm cuối cùng, tham vấn và nhận thông tin.
- Thiết kế luồng xem xét, phê duyệt, xử lý bất đồng và thay đổi.
- Xác định thẩm quyền theo đối tượng, phạm vi và điều kiện hiệu lực.
- Ghi nhận quyết định để người đến sau hiểu được căn cứ và phiên bản được chấp nhận.

## 2. Bắt đầu từ quyết định, không bắt đầu từ chức danh

Một thay đổi thường có nhiều loại quyết định khác nhau:

| Quyết định | Nội dung cần xác nhận | Không tự động thay thế cho |
|---|---|---|
| Xác nhận thông tin khảo sát | Bản ghi phản ánh đúng thực tế hoặc lời cung cấp trong phạm vi của người xác nhận. | Phê duyệt toàn bộ yêu cầu. |
| Xác nhận quy tắc nghiệp vụ | Quy tắc được diễn đạt đúng, đầy đủ trong phạm vi đã xác định. | Quyết định kỹ thuật hoặc chấp nhận mọi chi phí. |
| Phê duyệt yêu cầu | Nội dung đủ phù hợp để chuyển sang bước công việc được chỉ định. | Nghiệm thu giải pháp đã xây. |
| Chấp thuận phương án kỹ thuật | Phương án khả thi và phù hợp trách nhiệm kỹ thuật. | Xác nhận nhu cầu nghiệp vụ. |
| Xếp ưu tiên | Lựa chọn thứ tự theo mục tiêu, giá trị, phụ thuộc và nguồn lực. | Cho phép bỏ điều kiện bắt buộc. |
| Phê duyệt thay đổi | Chấp nhận tác động và cập nhật thông tin có hiệu lực. | Chấp thuận mọi thay đổi phát sinh sau đó. |
| Nghiệm thu | Chấp nhận kết quả theo phạm vi và bằng chứng đã thống nhất. | Chứng minh mọi giá trị kinh doanh đã đạt. |
| Quyết định cải tiến sau triển khai | Chọn hành động dựa trên kết quả sử dụng và đo lường. | Tự sửa quy tắc trong hệ thống khi chưa đủ quyền. |

Nếu chỉ có một ô “người duyệt”, nhóm dễ dùng một xác nhận hẹp làm căn cứ rộng hơn quyền hạn thật. BA cần xác định rõ **duyệt cái gì, để làm gì và trong phạm vi nào**.

## 3. Phân biệt thẩm quyền của dự án với cấp duyệt giao dịch

Tình huống phiếu chi có hai tầng quyết định cần tách:

1. **Quản trị thay đổi:** Ai được xác nhận quy tắc phiếu chi, phê duyệt yêu cầu hoặc quyết định sửa ngưỡng?
2. **Vận hành từng phiếu:** Với một phiếu đủ điều kiện, ai là người duyệt theo số tiền?

Quy tắc “giám đốc duyệt phiếu từ 20 triệu đồng” chưa đủ để kết luận giám đốc là người duy nhất phê duyệt mọi tài liệu dự án. Ngược lại, người được phê duyệt một yêu cầu phần mềm chưa chắc được quyền duyệt một phiếu chi thực tế.

Đối với bài học, quy tắc giao dịch được cung cấp nguyên vẹn:

- Trước tiên kiểm tra số tiền là **số nguyên dương**, theo đơn vị đồng.
- Nếu số tiền hợp lệ nhưng phiếu thiếu chứng từ, **trả lại để bổ sung trước khi chọn cấp duyệt**.
- Nếu hợp lệ và đủ chứng từ: **trưởng bộ phận** duyệt dưới 20.000.000 đồng; **giám đốc** duyệt từ 20.000.000 đồng.
- Cần đo **thời gian chờ** và **tỷ lệ sai cấp**.

Các quy tắc đó xác định điều kiện tiếp nhận và cấp duyệt, chưa xác định toàn bộ cơ chế phê duyệt thay đổi. BA phải khảo sát tầng quản trị thay vì suy từ tên cấp duyệt giao dịch.

## 4. Lập ma trận trách nhiệm theo đầu ra

Có thể dùng RACI nếu nhóm thống nhất ý nghĩa các ký hiệu:

- **R – Responsible:** người hoặc vai trò trực tiếp thực hiện công việc.
- **A – Accountable:** đầu mối chịu trách nhiệm cuối cùng cho kết quả của dòng công việc.
- **C – Consulted:** bên cần được tham vấn để cung cấp thông tin hoặc đánh giá trước khi hoàn tất.
- **I – Informed:** bên cần nhận thông tin để biết hoặc thực hiện công việc tiếp theo.

Trong ma trận thực hành dưới đây, mỗi dòng có một A để giữ rõ đầu mối cuối cùng. Một dòng có thể có nhiều người thực hiện, nhưng cần chỉ định đầu mối phối hợp. Nếu thực tế cần nhiều quyết định độc lập, hãy tách thành nhiều dòng hoặc ghi rõ điều kiện của từng cấp. RACI không tự tạo quyền phê duyệt; quyền đó phải có căn cứ trong phân công hoặc ủy quyền của tổ chức.

### 4.1. Quy trình dựng ma trận

1. Liệt kê những đầu ra và quyết định ảnh hưởng đến công việc tiếp theo.
2. Xác định ai có đủ thẩm quyền và thông tin để chịu trách nhiệm cuối cùng.
3. Chọn người thực hiện, người phải tham vấn và người cần nhận thông tin.
4. Kiểm tra với từng vai trò về khả năng tham gia, giới hạn quyền và đầu mối thay thế.
5. Dùng một tình huống bất đồng để thử xem ma trận có hướng xử lý được không.

Không gán tất cả người liên quan thành C. Khi cần tham vấn, nên nói rõ tham vấn nội dung gì và vào thời điểm nào. Việc gửi mọi tài liệu cho mọi người thường tạo quá tải mà chưa làm rõ trách nhiệm.

### 4.2. Ma trận minh họa cho phân tích phiếu chi

Giả định riêng của ví dụ: tổ chức đã chỉ định **chủ quy trình** có quyền xác nhận quy tắc hiện hành và yêu cầu nghiệp vụ; **chủ sản phẩm** có quyền sắp ưu tiên trong phạm vi được giao; **trưởng kỹ thuật** chịu trách nhiệm phương án kỹ thuật. Quyền sửa chính sách hạn mức vẫn phải xác minh riêng.

| Đầu ra hoặc quyết định | BA | Chủ quy trình | Người dùng và kiểm soát | Chủ sản phẩm | Trưởng kỹ thuật | Kiểm thử, dữ liệu và vận hành |
|---|---|---|---|---|---|---|
| Bản ghi hiện trạng | R | A | C | I | C | C |
| Quy tắc tiếp nhận và định tuyến | R | A | C | I | C | C |
| Yêu cầu nghiệp vụ đủ để chuyển sang xây dựng | R | A | C | C | C | C |
| Thứ tự thực hiện yêu cầu trong phạm vi | C | C | C | A/R | C | C |
| Phương án ghi sự kiện và xử lý định tuyến | C | C | I | I | A/R | C |
| Định nghĩa chỉ số và cách đọc kết quả | R | A | C | C | C | R |

Cột “kiểm thử, dữ liệu và vận hành” được nhóm để bảng dễ đọc. Khi dùng vào kế hoạch thực tế, phải tách ra đầu mối cụ thể cho các việc khác nhau. BA và nhóm dữ liệu cùng có R ở dòng cuối thì cần thống nhất BA làm rõ nghĩa và ngoại lệ, nhóm dữ liệu kiểm tra nguồn và cách tính, ai tổng hợp phiên bản trình xác nhận.

Ma trận chưa có dòng phê duyệt sửa hạn mức vì giả định chưa xác định người có quyền đó. Ghi “chưa xác định – cần xử lý trước quyết định” trung thực và hữu ích hơn tự gán cho một người quen trong dự án.

## 5. Xác định thẩm quyền bằng một bản ghi cụ thể

Với mỗi loại quyết định quan trọng, nên có thông tin sau:

| Thành phần | Câu hỏi phải trả lời |
|---|---|
| Đối tượng quyết định | Quy tắc, yêu cầu, phương án, thay đổi hay kết quả nào? |
| Phạm vi | Áp dụng cho đơn vị, hệ thống, giai đoạn hoặc nhóm yêu cầu nào? |
| Người có quyền | Ai quyết định với vai trò nào và căn cứ phân công ở đâu? |
| Người tham vấn | Ý kiến của ai là đầu vào cần có? |
| Thông tin tối thiểu | Cần xem vấn đề, lựa chọn, tác động và bằng chứng gì? |
| Cách quyết định | Dùng người có thẩm quyền quyết định, đồng thuận hay cơ chế khác? |
| Thời điểm | Khi nào cần quyết định để không chặn việc tiếp theo? |
| Cách ghi nhận | Lưu phiên bản, kết quả, điều kiện và ngày hiệu lực ở đâu? |
| Thay thế và chuyển cấp | Ai được ủy quyền, phạm vi ủy quyền và khi nào chuyển vấn đề lên? |

Không mặc định người thay thế được quyền giống người vắng mặt. Cần xác nhận phạm vi, thời hạn và loại quyết định được ủy quyền. Nếu chưa có cơ chế, BA đưa ra điểm thiếu để người có trách nhiệm giải quyết; BA không tự cấp quyền.

### Ví dụ bản ghi thẩm quyền

```text
Mã quyết định: GOV-APP-01
Đối tượng: Xác nhận cách diễn đạt quy tắc tiếp nhận và chọn cấp duyệt
Phạm vi: Quy trình phiếu chi trong phạm vi cải tiến được giao
Người quyết định: Chủ quy trình đã được tổ chức chỉ định
Đầu vào: Bảng quy tắc, luồng xử lý, các ca số tiền sai/thiếu chứng từ/ngưỡng
Tham vấn: Đại diện lập phiếu, kiểm tra chứng từ, hai cấp duyệt và kỹ thuật
Giới hạn: Không bao gồm quyền tự thay chính sách hạn mức
Bằng chứng: Quyết định gắn với phiên bản và các điều kiện còn mở
```

Tên người thật và căn cứ phân công phải được bổ sung khi áp dụng. Mẫu này không phải bằng chứng một cá nhân bất kỳ đã có quyền.

## 6. Thiết kế cơ chế phối hợp theo luồng thông tin

Một cơ chế phối hợp cần làm rõ người nhận, nội dung, kênh, nhịp và cách theo dõi đến khi có kết quả.

| Tình huống | Nội dung cần chuyển | Cơ chế đề xuất |
|---|---|---|
| Chuẩn bị khảo sát | Mục đích, ví dụ cần mang, câu hỏi và vai trò tham gia. | Gửi trước buổi làm việc; xác nhận người tham gia có đủ thông tin. |
| Cần làm rõ một quy tắc | Câu hỏi, dữ kiện, các cách hiểu và tác động nếu chưa quyết định. | Giao đầu mối trả lời và thời điểm cần có kết quả; lưu trong danh sách vấn đề. |
| Rà soát mô hình hoặc yêu cầu | Phiên bản, phạm vi xem xét và điểm cần phản hồi. | Ghi nhận từng ý kiến, người xử lý và kết quả xử lý. |
| Trình quyết định | Lựa chọn, đề xuất, tác động, vấn đề mở và bằng chứng. | Trình đúng người; ghi kết quả theo phiên bản. |
| Có quyết định mới | Điều thay đổi, lý do, hiệu lực và bên bị ảnh hưởng. | Cập nhật nguồn thông tin chính và thông báo đến người thực hiện liên quan. |
| Có lỗi hoặc sai lệch vận hành | Đối tượng, sự kiện, bằng chứng, phạm vi ảnh hưởng và đầu mối xử lý. | Phân loại, giao trách nhiệm và xác nhận sau khôi phục. |

“Đã gửi trong nhóm chat” chưa đủ để biết quyết định nào có hiệu lực. Có thể dùng chat làm kênh trao đổi, nhưng kết quả cần gắn với đúng nội dung và phiên bản để truy lại.

### 6.1. Một danh sách vấn đề mở tối thiểu

```text
Mã câu hỏi:
Nội dung và ví dụ cụ thể:
Thông tin đã có và nguồn:
Các cách hiểu hoặc lựa chọn:
Đầu mối phân tích:
Người quyết định:
Ngày cần quyết định và công việc bị ảnh hưởng:
Kết quả, phiên bản và điều kiện:
```

Có thể tiếp tục việc độc lập trong lúc chờ. Những phần phụ thuộc một quyết định quan trọng phải được ghi rõ trạng thái, tránh để giả định tạm thời trở thành yêu cầu chính thức mà không ai biết.

## 7. Luồng rà soát và phê duyệt

### 7.1. Rà soát không đồng nghĩa phê duyệt

Rà soát giúp phát hiện thiếu, sai hoặc không nhất quán. Phê duyệt là quyết định của người có thẩm quyền đối với một nội dung xác định. Một người có thể tham gia cả hai nhưng cần phân biệt hai kết quả.

Luồng đề xuất:

```text
Soạn nội dung và kiểm tra nội bộ
                ↓
Rà soát với các bên cần tham vấn
                ↓
Ghi nhận và xử lý ý kiến
                ↓
Xác nhận phiên bản đủ điều kiện trình
                ↓
Người có thẩm quyền xem xét
                ↓
Chấp thuận / yêu cầu sửa / từ chối / hoãn
                ↓
Ghi quyết định, điều kiện và hiệu lực
                ↓
Thông báo và cập nhật nội dung liên quan
```

Không phải nội dung nào cũng cần họp chính thức. Một thay đổi nhỏ có thể được xem xét bằng văn bản nếu cơ chế đã thống nhất, người quyết định đủ quyền và bằng chứng được lưu đầy đủ.

### 7.2. Đầu vào tối thiểu trước quyết định

- Nội dung và phiên bản cần quyết định.
- Mục đích: quyết định này cho phép bước tiếp theo nào.
- Nguồn quy tắc và các bên đã tham vấn.
- Những lựa chọn và tác động đáng kể.
- Các câu hỏi còn mở và hệ quả của chúng.
- Đề xuất của người phân tích cùng căn cứ.

Không nên trình một tài liệu dài mà không chỉ rõ điểm cần quyết định. Người duyệt có thể xác nhận hình thức nhưng bỏ sót vấn đề đang chặn công việc.

### 7.3. Chấp thuận có điều kiện cần giới hạn rõ

Ví dụ, người có thẩm quyền có thể chấp thuận cách diễn đạt quy tắc định tuyến nhưng yêu cầu hoàn tất tiêu chí chứng từ trước khi triển khai bước tự kiểm tra hồ sơ. Khi đó phải ghi rõ phần được chấp thuận, phần chưa được phép tiếp tục, người xử lý và điều kiện hoàn tất.

Nếu một câu hỏi mở có thể làm thay đổi hành vi cốt lõi, không nên gộp cả tài liệu vào trạng thái “đã duyệt” mà giấu điều kiện. Trạng thái phải giúp người xây dựng và kiểm thử biết họ đang được phép dựa vào phần nào.

### 7.4. Không phản hồi không tự trở thành chấp thuận

Trong kế hoạch học tập này, cần phản hồi quyết định rõ từ người đủ quyền. Nếu quá hạn, nhắc đúng đầu mối và chuyển cấp theo cơ chế đã thống nhất. Thời gian đã trôi qua không tạo thêm quyền cho BA hoặc biến bản nháp thành quy tắc có hiệu lực.

## 8. Xử lý bất đồng và kiểm soát thay đổi

### 8.1. Khi hai bên hiểu khác nhau

BA nên tách bốn nội dung:

1. **Dữ kiện:** ai nói gì, nguồn quy tắc nào, dữ liệu nào đang có?
2. **Cách hiểu:** điểm nào khác nhau và ví dụ nào cho kết quả khác?
3. **Tác động:** mỗi lựa chọn ảnh hưởng đến luồng, kiểm soát, hệ thống và chỉ số ra sao?
4. **Quyết định:** ai đủ quyền chọn hoặc đưa vấn đề lên cấp phù hợp?

Không cần mọi người đồng ý với mọi chi tiết trước khi người có quyền quyết định. Tuy vậy, ý kiến chưa được chấp nhận và rủi ro liên quan cần được ghi nhận nếu ảnh hưởng đến khả năng thực hiện hoặc kết quả.

### 8.2. Ví dụ mâu thuẫn về chứng từ

Một người duyệt muốn phiếu 25 triệu đồng thiếu chứng từ vẫn được chuyển đến giám đốc, để “xem trước cho nhanh”. Quy tắc đã giao yêu cầu trả lại bổ sung trước khi chọn cấp duyệt. BA cần ghi nhận mục đích, chỉ ra khác biệt, phân tích ảnh hưởng và trình đúng thẩm quyền nếu đó là đề nghị đổi chính sách.

Chưa có quyết định thay đổi nên kết quả của phiếu vẫn là trả lại bổ sung, chưa chọn cấp. BA không sửa bảng DMN theo ý kiến mới chỉ vì ý kiến được nêu trong cuộc họp.

### 8.3. Luồng thay đổi tối thiểu

```text
Đề nghị → Ghi nhận → Phân tích tác động → Quyết định
        → Cập nhật phiên bản có hiệu lực → Thông báo → Kiểm tra liên kết
```

Phân tích tác động có thể bao gồm nhu cầu, quy trình BPMN, quy tắc DMN, đặc tả, dữ liệu, tích hợp, ca nghiệm thu, hướng dẫn và chỉ số. Mức chi tiết tùy thay đổi; cần đủ để người quyết định hiểu điều họ đang chấp nhận.

## 9. Trách nhiệm cho đo lường và ranh giới hệ thống

### 9.1. Ai quyết định ý nghĩa chỉ số?

Chủ quy trình hoặc người sở hữu kết quả xác nhận ý nghĩa và phạm vi đo. BA làm rõ định nghĩa, ngoại lệ và cách sử dụng; nhóm kỹ thuật và dữ liệu xác minh khả năng ghi nhận, tính toán; vận hành theo dõi theo phân công.

Ví dụ đề xuất:

```text
Thời gian chờ duyệt của một lượt
= Thời điểm bắt đầu xử lý duyệt − Thời điểm vào hàng chờ duyệt

Tỷ lệ sai cấp lần định tuyến đầu
= Số phiếu hợp lệ, đủ chứng từ bị chọn sai cấp ở lần định tuyến đầu
  / Tổng số phiếu hợp lệ, đủ chứng từ được định tuyến lần đầu
  × 100%
```

Cần thống nhất giờ làm việc hay giờ liên tục, cách xử lý gửi lại và cách báo cáo phiếu còn chờ. Phiếu chưa đủ điều kiện nhưng vẫn vào hàng chờ phải được theo dõi riêng như vi phạm điều kiện tiếp nhận. Thiếu dấu thời gian bắt đầu xử lý là giới hạn dữ liệu phải giải quyết hoặc công bố; không tự thay bằng thời điểm quyết định cuối rồi giữ nguyên tên chỉ số.

### 9.2. Ví dụ trách nhiệm API giao hàng

Sự kiện giao hàng có thể đến sai thứ tự, gửi trùng hoặc thất lạc. Cần đối chiếu theo **mã vận đơn** và **mã sự kiện**. Trong kế hoạch phối hợp, phải xác định:

| Phần việc | Trách nhiệm cần được chỉ định |
|---|---|
| Phát và cung cấp nguồn sự kiện kỳ vọng | Đầu mối của hệ thống nguồn. |
| Tiếp nhận, nhận diện bản gửi lại và ghi trạng thái xử lý | Đầu mối của hệ thống nhận theo hợp đồng đã thống nhất. |
| Xác nhận quy tắc trạng thái khi đến muộn hoặc sai thứ tự | Chủ nghiệp vụ phối hợp chủ hệ thống. |
| Phát hiện thiếu và khôi phục | Nhóm được giao đối soát phối hợp bên nguồn/nhận; có điều kiện kích hoạt rõ. |
| Điều phối sự cố liên hệ thống | Một đầu mối chung, trong khi từng bên vẫn chịu trách nhiệm phần việc của mình. |
| Xác nhận sau sửa | Người kiểm tra dữ liệu và chủ nghiệp vụ theo phạm vi ảnh hưởng. |

Đây là những trách nhiệm cần thỏa thuận, chưa phải khẳng định hệ thống nguồn hoặc nhận cụ thể luôn phải dùng một cơ chế kỹ thuật duy nhất. BA giúp làm rõ nghĩa, đầu vào, đầu ra và bằng chứng; nhóm kỹ thuật thiết kế cơ chế phù hợp.

### 9.3. Điều kiện bắt buộc không phải quyết định cộng điểm

Trong lựa chọn nhà cung cấp, ba hồ sơ là dữ liệu độc lập với bài Fit–Gap so sánh hai CRM. Cần chỉ định ai kiểm tra bằng chứng đủ điều kiện và ai có quyền xác nhận kết quả bước đó. Bên chưa chứng minh đủ điều kiện bị loại trước chấm điểm. Nhóm chấm điểm không được tự dùng điểm mạnh khác để bỏ qua điều kiện bắt buộc.

## 10. Bài thực hành: thiết lập một cơ chế có thể dùng được

### 10.1. Đề bài

Dùng quy tắc phiếu chi ở mục 3. Giả định riêng cho bài tập:

- Lan là BA, có trách nhiệm tổng hợp và phân tích, chưa được giao quyền ban hành chính sách.
- Minh là chủ quy trình, được giao xác nhận yêu cầu và cách diễn đạt quy tắc hiện hành.
- Hà phụ trách kiểm tra chứng từ và cung cấp tiêu chí thực tế; quyền ban hành tiêu chí vẫn thuộc cơ chế xác nhận của chủ quy trình.
- Tuấn là trưởng kỹ thuật, quyết định phương án kỹ thuật trong phạm vi được giao.
- Nga phụ trách kiểm thử; Bình phụ trách kiểm tra dữ liệu đo.
- Chưa xác định người được quyền thay chính sách hạn mức.

Trong cuộc rà soát, Hà nói phiếu thiếu chứng từ phải trả lại. Một trưởng bộ phận đề nghị chuyển giám đốc trước nếu phiếu từ 20 triệu đồng để được xem sớm. Tuấn xác nhận có thể làm theo cả hai cách nhưng cần chốt yêu cầu. Minh vắng mặt, chưa có văn bản ủy quyền. Nhóm cần quyết định có thể triển khai phần nào.

Ba phiếu giả lập:

| Phiếu | Số tiền (đồng) | Chứng từ |
|---|---:|---|
| G01 | 0 | Đủ |
| G02 | 25.000.000 | Thiếu |
| G03 | 20.000.000 | Đủ |

Thực hiện trước khi xem phần tự đối chiếu:

1. Xác định những quyết định khác nhau đang bị gộp trong cuộc họp.
2. Lập ma trận thực hiện – xác nhận cuối – tham vấn cho quy tắc hiện hành, phương án kỹ thuật và định nghĩa chỉ số.
3. Viết một mục vấn đề mở để xử lý đề nghị chuyển phiếu thiếu chứng từ.
4. Nêu phần việc có thể tiếp tục và phần chưa được tự ý thay đổi khi Minh vắng mặt.
5. Xác định kết quả đúng của ba phiếu.
6. Viết mẫu bản ghi phê duyệt có phiên bản, phạm vi, quyết định, điều kiện và hiệu lực.

### 10.2. Tự đối chiếu

Các quyết định đang bị gộp gồm xác nhận quy tắc có hiệu lực, đề nghị thay quy tắc, lựa chọn cách triển khai kỹ thuật và quyền cho phép chuyển bước công việc. Tuấn xác nhận khả thi chưa thay thế quyền xác nhận nghiệp vụ. Trưởng bộ phận góp ý chưa chứng minh quyền sửa chính sách. Lan điều phối chưa được quyền tự quyết thay Minh.

| Nội dung | Người thực hiện | Người xác nhận cuối | Người tham vấn |
|---|---|---|---|
| Diễn đạt quy tắc hiện hành | Lan | Minh trong phạm vi được giao | Hà, hai cấp duyệt, Tuấn, Nga |
| Phương án kỹ thuật | Nhóm kỹ thuật do Tuấn điều phối | Tuấn trong phạm vi kỹ thuật | Lan, Nga, Bình, nghiệp vụ liên quan |
| Định nghĩa chỉ số | Lan và Bình phân chia rõ phần nghĩa và dữ liệu | Minh với ý nghĩa nghiệp vụ; tách quyết định kỹ thuật nếu cần | Người duyệt, vận hành, Tuấn |

Ở dòng chỉ số, nếu cần nhiều quyền xác nhận khác nhau, nên tách thành hai dòng: định nghĩa nghiệp vụ do Minh xác nhận, khả năng ghi nhận kỹ thuật do Tuấn xác nhận. Không để một A mơ hồ cho cả hai loại quyết định.

Mục vấn đề mở tham khảo:

```text
Mã: O-APP-01
Nội dung: Có đề nghị chọn giám đốc trước khi bổ sung chứng từ cho phiếu từ 20 triệu đồng
Dữ kiện: Quy tắc được giao yêu cầu trả lại trước khi chọn cấp nếu thiếu chứng từ
Tác động cần phân tích: Hàng chờ, kiểm soát, trạng thái, ca nghiệm thu và chỉ số
Đầu mối phân tích: Lan, phối hợp Hà và Tuấn
Người quyết định: Cần xác minh thẩm quyền thay chính sách; Minh xác nhận cách xử lý trong phạm vi hiện hành
Trạng thái: Chưa chấp thuận; chưa thay quy tắc có hiệu lực
Mốc: Trước mọi thay đổi hành vi dựa trên đề nghị này
```

Nhóm có thể tiếp tục phân tích theo quy tắc đã cung cấp, chuẩn bị ca kiểm thử, kiểm tra dữ liệu và mô hình phương án hiện hành. Các bước cần xác nhận của Minh vẫn theo cơ chế đã thống nhất; không tự coi cuộc họp vắng người đủ quyền là phê duyệt. Có thể trình nội dung để Minh phản hồi sau hoặc dùng người thay thế khi có căn cứ ủy quyền phù hợp.

| Phiếu | Kết quả theo quy tắc có hiệu lực |
|---|---|
| G01 | Số tiền không hợp lệ; chưa chọn cấp duyệt. |
| G02 | Trả lại bổ sung chứng từ; chưa chọn cấp duyệt. |
| G03 | Chuyển giám đốc. |

Bản ghi phê duyệt nên có dạng:

```text
Mã quyết định:
Nội dung và phiên bản:
Mục đích, phạm vi và bước tiếp theo được phép:
Người quyết định, vai trò và căn cứ thẩm quyền:
Các bên đã tham vấn:
Kết quả: Chấp thuận / yêu cầu sửa / từ chối / hoãn
Điều kiện và phần chưa được chấp thuận:
Ngày quyết định và ngày hiệu lực:
Tài liệu, ca kiểm thử và bên cần cập nhật:
Bằng chứng xác nhận:
```

Không điền “chấp thuận” sẵn trước khi người có quyền ra quyết định. Nếu quyết định chỉ cho phép hoàn thiện mô hình, bản ghi phải nêu đúng giới hạn đó, tránh bị hiểu thành đã cho phép phát hành.

## 11. Kiểm tra cơ chế trước khi đưa vào dùng

Thử đặt các câu hỏi sau với một tình huống cụ thể:

- Nếu người thực hiện chưa hoàn thành, ai theo dõi và ai xử lý việc bị chặn?
- Nếu hai chuyên gia bất đồng, ai quyết định và cần thông tin gì?
- Nếu người có quyền vắng mặt, căn cứ nào cho phép người thay thế hành động?
- Nếu yêu cầu thay đổi sau xác nhận, ai phân tích và ai phê duyệt lại?
- Nếu quyết định có điều kiện, người xây dựng có biết phần nào được phép làm không?
- Nếu dữ liệu sau triển khai sai, ai cung cấp nguồn đối chiếu, sửa và xác nhận lại?

Nếu chưa trả lời được, cần sửa phân công hoặc luồng phối hợp. Trong hồ sơ năng lực BA, có thể lưu một ma trận trách nhiệm, một mẫu quyết định và một ví dụ xử lý bất đồng đã ẩn dữ liệu nhạy cảm. Những sản phẩm này cần cho thấy bạn đã giúp quyết định diễn ra rõ ràng và có căn cứ như thế nào.