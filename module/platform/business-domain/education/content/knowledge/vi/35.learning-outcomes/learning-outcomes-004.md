# Giáo dục thể chất, quốc phòng và điều kiện hoàn thành

> **Trọng tâm bài học:** Xác lập điều kiện hoàn thành GDTC và GDQP-AN theo chương trình của từng khóa, dựa trên kết quả hoặc quyết định được cơ sở đào tạo chấp nhận. **Nguyên tắc cốt lõi:** Chỉ kết luận khi từng thành phần bắt buộc có căn cứ đúng phạm vi, hiệu lực và thời điểm; đăng ký học, tạm hoãn hay hồ sơ đang thẩm định không thay thế căn cứ hoàn thành.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt học phần, lớp học phần, kỳ học, lần đăng ký và lần thi khi truy vết một kết quả GDTC hoặc GDQP-AN.
2. Lập bộ điều kiện theo cơ sở đào tạo, khóa, phiên bản chương trình và phiên bản chính sách áp dụng.
3. Kiểm chứng độ phủ của kết quả, quyết định công nhận, miễn và tạm hoãn đối với từng thành phần bắt buộc.
4. Xử lý các ca tranh suất cuối, danh sách chờ, học lại, phúc khảo và dữ liệu được duyệt sau thời điểm chốt mà không làm mất lịch sử.
5. Thiết kế bảng kết luận có căn cứ, mã lý do và bước xử lý tiếp theo, tách biệt với kết luận đủ điều kiện tốt nghiệp.

## 1. Vì sao cần quản lý như một nhóm điều kiện riêng?

Trong quản lý đào tạo, “đã học”, “đã thi đạt”, “đã được ghi nhận hoàn thành” và “đủ điều kiện xét tốt nghiệp” không phải cùng một kết luận. Người học có thể đã có kết quả giáo dục thể chất ở một cơ sở khác nhưng chưa được công nhận tại cơ sở đang theo học. Một lớp giáo dục quốc phòng và an ninh có thể đã kết thúc nhưng kết quả chưa được phê duyệt. Một đơn xin miễn học có thể đang được xử lý, trong khi điều kiện hoàn thành vẫn chưa được xác lập.

Bài học này tập trung vào cách phân tích hai nhóm nghĩa vụ:

- **Giáo dục thể chất (GDTC):** các học phần, nội dung hoặc yêu cầu hoàn thành mà chương trình áp dụng quy định.
- **Giáo dục quốc phòng và an ninh (GDQP-AN):** các học phần, nội dung hoặc bằng chứng hoàn thành cần được kiểm chứng theo chính sách áp dụng.

Không suy ra điều kiện hoàn thành từ tên môn học, số buổi có mặt, một tệp chứng chỉ hoặc việc không còn công nợ. Cần xác định **ai phải đáp ứng, phải đáp ứng điều gì, bằng chứng nào có giá trị và ai được xác nhận**.

> Bài viết không ấn định quy định học vụ hay pháp luật dùng chung. Mọi ngưỡng điểm, số nội dung, hình thức công nhận, thẩm quyền và mốc thời gian trong tình huống bên dưới đều là dữ liệu giả định của **Cơ sở đào tạo A**, không phải quy định để áp dụng cho một trường thực tế. Khi triển khai, phải đối chiếu văn bản có hiệu lực, chương trình của từng khóa và quyết định có thẩm quyền.

### Kết quả phân tích cần tạo được

Sau bài học, người học cần mô tả được:

1. Bộ điều kiện GDTC, GDQP-AN áp dụng cho từng người học.
2. Quan hệ giữa đăng ký học, kết quả đánh giá, miễn hoặc công nhận và kết luận hoàn thành.
3. Cách xử lý học lại, chuyển tiếp chương trình, phúc khảo và bằng chứng đến muộn.
4. Kết quả xét có thể giải thích bằng mã chính sách, phiên bản, dữ liệu nguồn và thời điểm chốt.

## 2. Chốt đúng đối tượng trước khi đặt điều kiện

### 2.1. Năm khái niệm không được gộp làm một

| Khái niệm | Ý nghĩa trong bài toán | Ví dụ giả định |
|---|---|---|
| Học phần | Đơn vị học thuật có mã, nội dung, cách đánh giá và quan hệ trong chương trình | GDTC-A, GDTC-B |
| Lớp học phần | Một lần tổ chức giảng dạy học phần, có lịch, giảng viên, địa điểm, sức chứa | GDTC-B-K261-02 |
| Kỳ học | Khoảng thời gian tổ chức đăng ký và đào tạo | Kỳ 1 năm học 2026–2027 |
| Lần đăng ký | Quan hệ của một người học với một lớp học phần ở một đợt cụ thể | Đăng ký GDTC-B lần thứ hai |
| Lần thi | Một lần đánh giá gắn với lần đăng ký theo quy định | Thi lần đầu, thi lại nếu được cho phép |

Một học phần có thể có nhiều lớp học phần. Một người học có thể có nhiều lần đăng ký cùng học phần qua các kỳ. Trong một lần đăng ký có thể có nhiều lần thi nếu chính sách cho phép. Vì vậy, trường dữ liệu kiểu `completed = true` đặt ngay trên dòng đăng ký không đủ để giải thích toàn bộ việc hoàn thành nghĩa vụ.

**Ví dụ:** Người học đã đăng ký GDTC-B ở kỳ trước nhưng không đạt, kỳ này học lại ở lớp khác và đang chờ phê duyệt điểm. Hệ thống cần giữ cả hai lần đăng ký. Việc chọn kết quả nào làm căn cứ hoàn thành phải theo chính sách, không đơn giản là lấy bản ghi vừa cập nhật gần nhất.

### 2.2. Tách bốn lớp thông tin

- **Yêu cầu áp dụng:** người học phải hoàn thành những gì theo khóa, chương trình và chính sách nào.
- **Hoạt động học tập:** đăng ký, tham dự, dự thi, học lại và các thay đổi liên quan.
- **Kết quả hoặc quyết định:** kết quả học phần được phê duyệt, quyết định công nhận, miễn đúng phạm vi.
- **Kết luận tại thời điểm xét:** đáp ứng, chưa đáp ứng hoặc cần xác minh.

Việc có đăng ký chỉ chứng minh hoạt động học tập đã được tạo. Việc có điểm chỉ chứng minh một kết quả đã được nhập. Chỉ dữ liệu được chấp nhận theo quy tắc áp dụng mới có thể làm căn cứ kết luận.

## 3. Xác định bộ điều kiện theo khóa và phiên bản chính sách

Câu hỏi đầu tiên không phải “sinh viên có chứng chỉ chưa?” mà là “sinh viên này thuộc bộ điều kiện nào?”.

Một bộ điều kiện nên xác định tối thiểu:

| Thành phần | Điều cần làm rõ |
|---|---|
| Cơ sở đào tạo | Đơn vị ban hành và chịu trách nhiệm về chính sách |
| Chương trình và phiên bản | Chương trình nào, phiên bản nào đang ràng buộc người học |
| Khóa tuyển sinh | Khóa áp dụng, có quy định chuyển tiếp hay không |
| Đối tượng | Ngành, hệ, hình thức đào tạo hoặc nhóm người học nếu có khác biệt |
| Phạm vi yêu cầu | GDTC, GDQP-AN, các thành phần phải đáp ứng |
| Căn cứ hoàn thành | Kết quả học phần, quyết định công nhận, quyết định miễn hoặc tổ hợp được cho phép |
| Hiệu lực | Từ ngày nào, có áp dụng hồi tố hay không |
| Quy tắc chuyển tiếp | Giữ kết quả cũ, học bổ sung hay đánh giá tương đương |
| Quyền quyết định | Ai phê duyệt, ai được ghi nhận, ai giải quyết ngoại lệ |
| Quan hệ với tốt nghiệp | Điều kiện độc lập, điều kiện thành phần hoặc yêu cầu khác được quy định |

**Không lấy chính sách đang mới nhất thay cho chính sách đang áp dụng.** Chính sách ban hành sau có thể chỉ áp dụng cho khóa sau. Ngược lại, một quy định chuyển tiếp có thể yêu cầu một nhóm khóa cũ bổ sung một nội dung. Chỉ ngày ban hành hoặc ngày hiện tại không đủ để quyết định.

### Ví dụ giả định về định danh chính sách

- Cơ sở: `CS-A`.
- Chương trình: `CT-2024-V1`, áp dụng cho khóa tuyển sinh 2024 thuộc phạm vi được mô tả trong chương trình.
- Bộ điều kiện: `OUTCOME-A09-V3`.
- Hiệu lực của phiên bản: từ 01/08/2026 theo quyết định giả định của Cơ sở A.
- Quy tắc chuyển tiếp: chương trình CT-2024-V1 tiếp tục dùng danh mục GDTC-A, GDTC-B; không tự đổi sang danh mục của khóa 2026.
- Một lần xét phải lưu cả mã chương trình lẫn phiên bản chính sách đã dùng.

Ngày hiệu lực của A09-V3 **không tự chứng minh** tất cả người học khóa 2024 phải dùng phiên bản này. Hồ sơ áp dụng cần thể hiện quyết định chuyển tiếp hoặc quan hệ bao phủ tương ứng. Trong tình huống thực hành ở cuối bài, quan hệ áp dụng này được giả định là đã xác lập hợp lệ.

## 4. Phân biệt học phần, tín chỉ và điều kiện hoàn thành

Hai nhóm GDTC, GDQP-AN cần được mô hình hóa theo cách cơ sở đào tạo thực sự tổ chức. Không mặc định chúng có cùng cách tính điểm, số tín chỉ hoặc tác động đến điểm trung bình như mọi học phần khác.

Các câu hỏi phải tách riêng:

1. Nội dung có nằm trong danh mục học phần của chương trình không?
2. Có khối lượng tín chỉ hoặc khối lượng học tập được ghi nhận không?
3. Có đưa vào tổng tín chỉ tích lũy nào không?
4. Có đưa vào cách tính điểm trung bình nào không?
5. Kết quả đạt có trực tiếp đáp ứng điều kiện hoàn thành không?
6. Có cần quyết định, xác nhận hoặc đối soát bổ sung không?
7. Việc công nhận có được dùng đồng thời cho những yêu cầu nào?

Một học phần được tổ chức bằng tín chỉ không đồng nghĩa tự động được cộng vào mọi loại tổng tín chỉ. Một kết quả không tính vào điểm trung bình vẫn có thể là điều kiện bắt buộc. Ngược lại, một bản ghi tín chỉ không tự chứng minh rằng mọi thành phần của nhóm nghĩa vụ đã đủ.

### Mẫu phân tách quy tắc

| Thuộc tính | Ví dụ tại Cơ sở A, chỉ để minh họa |
|---|---|
| Đơn vị học thuật | GDTC-A, GDTC-B |
| Khối lượng trong danh mục | Được lưu theo chương trình CT-2024-V1 |
| Tham gia tính điểm trung bình | Do chính sách tính điểm quy định riêng |
| Điều kiện hoàn thành GDTC | Cả GDTC-A và GDTC-B có căn cứ hợp lệ |
| Điều kiện hoàn thành GDQP-AN | Cả QP-A và QP-B có căn cứ hợp lệ |
| Số thành phần trong ví dụ | Hai thành phần mỗi nhóm, không đại diện cho chương trình thực tế |
| Điều kiện tốt nghiệp | Phải xét cùng các điều kiện khác của chương trình |

Bài toán không chỉ là cộng số tín chỉ. Cần kiểm tra **độ phủ yêu cầu**: bằng chứng nào đáp ứng thành phần nào, có còn thiếu thành phần bắt buộc không và có dùng trùng bằng chứng trái quy định không.

## 5. Bằng chứng nào được dùng để xác lập hoàn thành?

### 5.1. Các đường đi nghiệp vụ

Một thành phần có thể được đáp ứng bằng một trong những con đường được chính sách cho phép:

- **Học và có kết quả đạt:** kết quả đã qua đầy đủ bước phê duyệt.
- **Công nhận kết quả đã học:** cơ sở tiếp nhận đã ra quyết định chấp nhận sự tương đương.
- **Miễn nghĩa vụ tương ứng:** chỉ khi quyết định miễn có phạm vi đủ để đáp ứng điều kiện đang xét.
- **Con đường khác được quy định:** phải có căn cứ và thẩm quyền cụ thể, không tự tạo ngoại lệ.

Không phải mọi con đường đều được phép ở mọi cơ sở, chương trình hoặc nhóm người học.

### 5.2. Đừng nhầm miễn học với miễn điều kiện hoàn thành

Từ “miễn” thường che nhiều ý nghĩa:

| Loại quyết định | Điều có thể được miễn | Điều không được tự suy ra |
|---|---|---|
| Miễn tham dự một phần | Một số hoạt động hoặc buổi học | Đã đạt học phần hoặc đã hoàn thành cả nhóm |
| Điều chỉnh hình thức học, đánh giá | Phương thức tổ chức | Không cần đánh giá nữa |
| Tạm hoãn | Nghĩa vụ trong một khoảng thời gian | Nghĩa vụ đã được hoàn thành vĩnh viễn |
| Miễn đánh giá cụ thể | Một cấu phần đánh giá trong phạm vi quyết định | Được miễn toàn bộ nhóm GDTC hoặc GDQP-AN |
| Miễn nghĩa vụ hoàn thành được phép | Điều kiện được nêu rõ trong quyết định | Những điều kiện ngoài phạm vi đã nêu |

Hệ thống phải lưu **đối tượng được miễn, thời hạn, phạm vi và tác động đến kết luận**. Không nên có một cờ “đối tượng đặc biệt” rồi cho qua tất cả kiểm tra.

Với tình huống liên quan sức khỏe hoặc hỗ trợ người học, người phân tích cần mô tả quy trình tiếp nhận và thẩm quyền xử lý. Không tự kết luận miễn theo chẩn đoán, không yêu cầu công khai thông tin y tế trong danh sách xét chung. Chỉ chuyển cho bộ phận có thẩm quyền dữ liệu cần thiết theo quy trình được phê duyệt.

### 5.3. Tệp tải lên không phải quyết định công nhận

Một hồ sơ công nhận nên đi qua các bước có thể theo dõi:

1. Người học nộp bằng chứng và chỉ rõ yêu cầu cần được công nhận.
2. Bộ phận tiếp nhận kiểm tra tính đầy đủ, danh tính và nguồn bằng chứng.
3. Bộ phận chuyên môn đối chiếu nội dung, khối lượng, kết quả và phạm vi tương đương.
4. Người có thẩm quyền quyết định chấp nhận toàn bộ, chấp nhận một phần hoặc từ chối.
5. Hệ thống ghi phạm vi được công nhận, căn cứ và thời điểm có hiệu lực.
6. Bộ máy xét điều kiện chỉ sử dụng phần đã được chấp nhận.

Một tệp có thể hợp lệ về định dạng nhưng sai người, sai nội dung, chưa xác minh nguồn hoặc chưa có quyết định. Trạng thái “đã tải lên” không được thay thế “đã được công nhận”.

## 6. Thiết kế kết luận có thể giải thích

Nên tách trạng thái của **hồ sơ**, **kết quả** và **điều kiện**.

| Đối tượng | Ví dụ trạng thái |
|---|---|
| Hồ sơ công nhận | Nháp, đã nộp, cần bổ sung, đang thẩm định, đã phê duyệt, bị từ chối |
| Kết quả học phần | Chưa có, tạm tính, chờ duyệt, đã duyệt, bị thay thế, bị hủy theo quyết định |
| Quyết định | Dự thảo, có hiệu lực, hết hiệu lực nếu có, bị thay thế hoặc thu hồi |
| Thành phần điều kiện | Đáp ứng, chưa đáp ứng, cần xác minh, không áp dụng |
| Nhóm điều kiện | Tổng hợp từ các thành phần theo chính sách |

“Không áp dụng” chỉ dùng khi chính sách xác định người học không thuộc nghĩa vụ đó. Không dùng để che dữ liệu thiếu. “Cần xác minh” dùng khi chưa thể kết luận do thiếu hoặc xung đột dữ liệu; không đồng nghĩa được phép qua vòng xét.

### Nguyên tắc tổng hợp

Đối với nhóm bắt buộc phải đủ tất cả thành phần:

- **Đáp ứng:** mọi thành phần bắt buộc có căn cứ hợp lệ.
- **Chưa đáp ứng:** đã xác định chắc chắn có thành phần bắt buộc chưa đạt và không có căn cứ thay thế được chấp nhận.
- **Cần xác minh:** chưa thể xác định đầy đủ vì dữ liệu còn thiếu, xung đột hoặc chưa phê duyệt.
- **Không áp dụng:** toàn bộ nhóm được xác định không áp dụng theo chính sách.

Một nhóm có thể vừa có thành phần chắc chắn chưa đạt vừa có thành phần chờ xác minh. Khi đó cần trả **danh sách lý do theo từng thành phần**, thay vì ép một màu trạng thái làm mất thông tin. Chính sách phải quy định nhãn tổng hợp; việc chặn xác nhận đạt vẫn phải được bảo đảm.

### Ví dụ phản hồi nghiệp vụ

Không nên chỉ hiển thị:

> Không đủ điều kiện.

Nên hiển thị:

> GDTC: cần xác minh. GDTC-A đã có kết quả đạt được phê duyệt; GDTC-B chưa có căn cứ đạt hợp lệ vì lần đăng ký hiện tại đang chờ duyệt điểm và chưa có căn cứ khác. Kết luận được tính theo CT-2024-V1 và OUTCOME-A09-V3 tại thời điểm chốt.

Thông báo cho người học có thể ngắn hơn thông tin kiểm toán nội bộ, nhưng vẫn phải cho biết thiếu gì và cần chờ hoặc thực hiện bước nào.

## 7. Từ mở lớp đến ghi nhận hoàn thành

### 7.1. Trước và trong đăng ký

Dùng chương trình áp dụng cho từng khóa để kiểm tra:

- Người học có cần học nội dung này hay đã có căn cứ được công nhận?
- Học phần có điều kiện tiên quyết hay đồng hành theo phiên bản chương trình không?
- Lớp học phần có trùng lịch với lớp đã đăng ký, kể cả địa điểm hoặc thời gian di chuyển nếu chính sách có xét?
- Sức chứa và điều kiện tiếp nhận của lớp có còn hợp lệ khi xác nhận đăng ký?
- Người học đã có lần đăng ký đang hiệu lực cùng nội dung hay chưa?
- Học lại hoặc đăng ký bổ sung có được phép ở đợt này không?

Trong ví dụ Cơ sở A, CT-2024-V1 yêu cầu GDTC-A hoàn thành hợp lệ trước khi xác nhận GDTC-B. Đây là quy tắc giả định của chương trình đó. Không tự áp nó cho chương trình khóa khác.

### 7.2. Tranh suất cuối và danh sách chờ

Giả sử lớp GDTC-B chỉ còn một chỗ, hai người học cùng gửi yêu cầu. Việc kiểm tra “còn chỗ” ở màn hình trước đó không bảo đảm cả hai đều được nhận. Quy trình xác nhận phải bảo đảm số đăng ký được chấp nhận không vượt sức chứa.

Người không nhận được chỗ có thể vào danh sách chờ nếu đợt đăng ký cho phép. **Danh sách chờ không phải một lần đăng ký đã được chấp nhận**, càng không phải căn cứ hoàn thành.

Khi mời từ danh sách chờ, cần kiểm tra lại tiên quyết, trùng lịch, điều kiện người học và hiệu lực của lời mời. Nếu người học đã đổi lớp hoặc đã được công nhận kết quả trong lúc chờ, không nên giữ suất vô ích hoặc phát sinh hai đăng ký hiệu lực.

### 7.3. Từ đánh giá đến công bố

Luồng minh họa:

```mermaid
flowchart TD
    A["Xác định chương trình theo khóa và chính sách áp dụng"] --> B["Kiểm tra tiên quyết, trùng lịch và sức chứa"]
    B --> C{"Được xác nhận đăng ký?"}
    C -->|Chưa có suất| D["Danh sách chờ nếu được phép"]
    C -->|Không đủ điều kiện| L["Không nhận đăng ký và thông báo lý do"]
    D -->|Có lời mời mới| B
    C -->|Có| E["Tham gia học tập và kiểm tra điều kiện đánh giá"]
    E --> F["Ghi kết quả từng lần thi hoặc cấu phần đánh giá"]
    F --> G["Phê duyệt kết quả theo thẩm quyền"]
    G --> H["Chọn căn cứ hợp lệ tại thời điểm chốt"]
    I["Quyết định công nhận đúng phạm vi và hiệu lực"] --> H
    A --> H
    H --> J["Đánh giá từng thành phần và tổng hợp nhóm"]
    J --> K["Lưu kết luận, căn cứ, mã lý do và thời điểm"]
```

Nhánh danh sách chờ không đi thẳng đến kết quả hoặc hoàn thành. Nhánh công nhận chỉ đi vào bước chọn căn cứ sau khi có quyết định hợp lệ; nó không tạo giả một lần đăng ký hay lần thi tại cơ sở tiếp nhận.

Kết quả tạm tính không được tự đưa vào danh sách xác nhận hoàn thành nếu chính sách yêu cầu đã duyệt. Hoàn thành buổi học cuối hoặc nộp đủ học phí cũng không tự thay thế kết quả học thuật.

## 8. Học lại, thi lại và phúc khảo tác động thế nào?

### 8.1. Học lại khác thi lại

- **Học lại:** phát sinh lần đăng ký mới theo cách tổ chức của cơ sở đào tạo.
- **Thi lại:** phát sinh lần thi khác, có thể trong cùng lần đăng ký nếu chính sách cho phép.
- **Phúc khảo:** xem xét lại một kết quả đánh giá; không mặc định là một lần thi mới.

Nếu gộp cả ba thành “lần học thứ hai”, hệ thống dễ chọn sai kết quả, sai phí và sai lịch sử học tập.

Quy tắc chọn kết quả phải được xác định rõ: dùng kết quả hợp lệ nào, điều kiện đạt ra sao, kết quả bị hủy có được dùng không, có cho phép dùng kết quả cũ trong lúc học cải thiện không. Bài học không chọn mặc định “cao nhất” hoặc “mới nhất” cho mọi cơ sở.

### 8.2. Phúc khảo không tự thay đổi trạng thái đạt

Trong ví dụ Cơ sở A:

- Điểm đã duyệt vẫn là căn cứ hiện hành khi hồ sơ phúc khảo mới ở trạng thái đã nộp.
- Nếu có quyết định tạm dừng sử dụng điểm, phải ghi rõ quyết định đó và phạm vi tạm dừng.
- Chỉ kết quả điều chỉnh được phê duyệt mới thay thế căn cứ trước.
- Kết quả xét liên quan phải được đánh dấu cần tính lại khi có thay đổi hợp lệ.

Không được thay điểm cũ bằng điểm người học tự đề nghị. Cũng không được coi mọi người đã nộp phúc khảo là chưa đạt, nếu không có quy tắc hoặc quyết định cho việc đó.

### 8.3. Kết quả bị thay đổi sau đợt xét

Nếu điểm hoặc quyết định công nhận thay đổi sau khi đã chốt danh sách:

1. Xác định kết quả xét nào đã sử dụng căn cứ bị thay đổi.
2. Tạo một lần đánh giá lại gắn với căn cứ mới.
3. Giữ kết luận cũ cùng thời điểm và dữ liệu đã dùng.
4. Chuyển chênh lệch cho đơn vị có thẩm quyền xử lý.
5. Không tự xóa hoặc sửa âm thầm quyết định đã ban hành.

Việc tính lại điều kiện học thuật khác với việc tự động thu hồi một quyết định tốt nghiệp. Hậu quả pháp lý hoặc hành chính phải đi theo quy trình và thẩm quyền thực tế.

## 9. Công nhận kết quả và chuyển chương trình

### 9.1. Công nhận phải có độ phủ

Một quyết định công nhận có thể chỉ bao phủ một thành phần. Ví dụ quyết định R-101 của Cơ sở A công nhận GDTC-A từ kết quả đã học tại đơn vị khác, nhưng không công nhận GDTC-B. Khi đó:

- GDTC-A có căn cứ công nhận.
- GDTC-B vẫn được đánh giá độc lập.
- Cả nhóm GDTC chưa thể được xác nhận chỉ vì tồn tại R-101.

Với GDQP-AN, cũng cần đối chiếu phạm vi bằng chứng với bộ thành phần mà chương trình đang yêu cầu. Không suy ra “đã có một chứng chỉ” là “đã được cơ sở hiện tại chấp nhận mọi nghĩa vụ”.

### 9.2. Chuyển ngành, chuyển cơ sở hoặc đổi chương trình

Quy trình chuyển đổi cần xác định:

- Chương trình trước và sau.
- Bộ điều kiện nào còn được bảo lưu.
- Bảng tương đương được áp dụng theo quyết định nào.
- Kết quả cũ bao phủ yêu cầu mới đến đâu.
- Nội dung nào cần học hoặc đánh giá bổ sung.
- Điều kiện sử dụng một bằng chứng cho nhiều thành phần.
- Thời điểm hiệu lực và người phê duyệt phương án chuyển tiếp.

Không chỉ đổi `program_id` trên hồ sơ rồi chạy lại bằng danh mục mới. Nếu cần giữ nghĩa vụ theo chương trình cũ hoặc dùng một bảng chuyển đổi, quan hệ đó phải được lưu rõ.

### Ví dụ về sai lệch dễ gặp

CT-2024-V1 có GDTC-A và GDTC-B; CT-2026-V1 có GDTC-X và GDTC-Y. Tên GDTC-X gần giống GDTC-A không chứng minh tương đương. Việc công nhận cần bảng ánh xạ hoặc quyết định được phê duyệt, không dựa trên so khớp tên.

Một bảng tương đương được duyệt cho khóa 2026 cũng không tự có hiệu lực đối với người học đang giữ CT-2024-V1.

## 10. Mô hình dữ liệu tối thiểu phục vụ truy vết

Đây là mô hình nghiệp vụ tham khảo, không bắt buộc triển khai thành đúng số bảng.

| Nhóm bản ghi | Thông tin cốt lõi |
|---|---|
| Quan hệ người học – chương trình | Người học, chương trình, phiên bản, khóa, khoảng thời gian áp dụng, quyết định chuyển đổi |
| Bộ điều kiện | Cơ sở, phiên bản chính sách, phạm vi áp dụng, ngày hiệu lực, quy tắc tổng hợp |
| Thành phần yêu cầu | Mã thành phần, bắt buộc hay lựa chọn, cách đáp ứng, quan hệ với học phần |
| Lớp học phần | Mã học phần, kỳ học, lịch, sức chứa, đơn vị tổ chức |
| Lần đăng ký | Người học, lớp, loại đăng ký, trạng thái, thời điểm xác nhận |
| Lần thi và kết quả | Liên kết lần đăng ký, loại đánh giá, điểm hoặc kết luận, trạng thái duyệt, phiên bản |
| Hồ sơ công nhận hoặc miễn | Loại đề nghị, bằng chứng, phạm vi đề nghị, trạng thái thẩm định |
| Quyết định | Cơ quan hoặc người có thẩm quyền, số hoặc mã, phạm vi được chấp nhận, hiệu lực, trạng thái |
| Bản đánh giá điều kiện | Thời điểm xét, phiên bản chính sách, chương trình, kết luận từng thành phần, căn cứ, lý do |
| Dấu vết thay đổi | Ai thay đổi, khi nào, nội dung trước/sau, lý do và quyết định liên quan |

### Các quan hệ phải kiểm soát

- Một kết quả phải truy được về học phần, lần đăng ký và lần thi tương ứng nếu nó phát sinh từ đào tạo tại cơ sở.
- Một quyết định công nhận có thể bao phủ nhiều thành phần, nhưng mỗi quan hệ bao phủ phải rõ.
- Một thành phần có thể có nhiều căn cứ tiềm năng; cần biết căn cứ nào đã được chọn và vì sao.
- Một bản đánh giá điều kiện phải gắn đúng phiên bản chương trình, không chỉ mã ngành.
- Một bản ghi bị thay thế không được tiếp tục được chọn làm căn cứ hiện hành.
- Không xóa lịch sử lần học không đạt chỉ vì đã có kết quả đạt ở lần sau.

### Mã lý do hữu ích

Các mã sau chỉ là ví dụ cho thiết kế tại Cơ sở A:

| Mã | Ý nghĩa |
|---|---|
| RESULT_NOT_APPROVED | Có kết quả nhưng chưa được phê duyệt |
| REQUIRED_COMPONENT_MISSING | Thiếu căn cứ cho thành phần bắt buộc |
| RECOGNITION_PENDING | Hồ sơ công nhận chưa có quyết định hợp lệ |
| RECOGNITION_PARTIAL | Quyết định chỉ bao phủ một phần yêu cầu |
| POLICY_ASSIGNMENT_UNRESOLVED | Chưa xác định được chính sách áp dụng |
| EVIDENCE_CONFLICT | Có căn cứ mâu thuẫn cần xử lý |
| DEFERRAL_ACTIVE | Đang tạm hoãn, không phải hoàn thành |
| EVIDENCE_WITHDRAWN | Căn cứ đã bị thu hồi hoặc không còn được sử dụng theo quyết định |

Mã lý do hỗ trợ báo cáo, đối soát và hướng dẫn người học. Không nên để bộ phận vận hành phải đoán từ chuỗi ghi chú tự do.

## 11. Thời điểm chốt và đánh giá lại

Một kết luận hoàn thành phải trả lời được: **đúng vào thời điểm nào, dựa trên dữ liệu đã hợp lệ vào lúc nào?**

Cần phân biệt:

- Ngày người học thực hiện hoạt động.
- Ngày nhập dữ liệu.
- Ngày phê duyệt kết quả.
- Ngày hiệu lực của quyết định.
- Hạn tiếp nhận hồ sơ cho đợt xét.
- Thời điểm khóa dữ liệu của đợt xét.
- Ngày ban hành kết luận hoặc quyết định.

Ví dụ một kết quả học tập phát sinh trước hạn nhưng được duyệt sau thời điểm khóa dữ liệu. Có sử dụng trong đợt xét này hay chuyển đợt sau phụ thuộc quy tắc đợt xét. Không tự chọn ngày thuận lợi nhất để cho qua.

### Trình tự đánh giá minh họa

```text
1. Xác định người học, khóa và phiên bản chương trình.
2. Xác định chính sách và quy định chuyển tiếp áp dụng.
3. Lấy các thành phần GDTC, GDQP-AN bắt buộc.
4. Lọc căn cứ được phép sử dụng tại thời điểm chốt.
5. Đối chiếu phạm vi và hiệu lực của từng căn cứ.
6. Xử lý trùng lặp, thay thế, xung đột theo quy tắc.
7. Kết luận từng thành phần và tổng hợp từng nhóm.
8. Lưu căn cứ được chọn, lý do và dấu thời điểm.
9. Chuyển trường hợp cần xác minh đến đúng thẩm quyền.
```

Nếu bước 1 hoặc 2 không xác định được, không mặc định dùng bộ điều kiện phổ biến nhất. Kết quả phải nêu cần xác minh chính sách áp dụng.

### Tính lại không có nghĩa ghi đè

Cùng một bộ dữ liệu, cùng phiên bản chính sách và cùng thời điểm chốt phải cho cùng kết quả. Khi dữ liệu hoặc chính sách áp dụng thay đổi hợp lệ, tạo phiên bản đánh giá mới và chỉ ra khác biệt. Điều này giúp giải thích vì sao danh sách sơ bộ và danh sách chốt không giống nhau.

## 12. Sản phẩm mẫu: xét điều kiện hoàn thành tại Cơ sở A

### 12.1. Dữ kiện

Đợt xét `DOT-2026-12` có thời điểm chốt dữ liệu **17:00 ngày 15/12/2026, UTC+07:00**.

Các người học trong bảng đều thuộc khóa 2024, CT-2024-V1. Quan hệ áp dụng OUTCOME-A09-V3 đã được xác lập hợp lệ cho nhóm này. Tất cả dữ kiện dưới đây độc lập giữa các người học.

Chính sách giả định dùng trong bài:

- GDTC yêu cầu đủ GDTC-A và GDTC-B.
- GDQP-AN yêu cầu đủ QP-A và QP-B.
- Mỗi thành phần có thể được đáp ứng bởi kết quả đạt đã duyệt hoặc quyết định công nhận còn hiệu lực và đúng phạm vi.
- Không dùng điểm tạm tính, hồ sơ mới nộp hoặc quyết định chỉ tạm hoãn làm căn cứ đáp ứng.
- Kết quả phúc khảo mới chỉ thay thế kết quả cũ sau khi được phê duyệt.
- Phúc khảo chưa được duyệt không tự làm mất hiệu lực kết quả cũ; trong các trường hợp này không có quyết định tạm dừng.
- Chỉ dùng kết quả và quyết định đã phê duyệt, có hiệu lực, được ghi nhận trước hoặc đúng thời điểm chốt.
- Hồ sơ công nhận đang chờ xử lý được ghi “cần xác minh”; không xác nhận nhóm đã đáp ứng.
- Riêng trong bộ tình huống này, “miễn tham dự” không miễn nghĩa vụ đánh giá hoặc yêu cầu hoàn thành.

| Người học | GDTC-A | GDTC-B | QP-A, QP-B |
|---|---|---|---|
| SV-01 | Đạt, đã duyệt ngày 10/12 | Đạt, đã duyệt ngày 14/12 | Cả hai có kết quả đạt đã duyệt ngày 12/12 |
| SV-02 | Quyết định R-101 công nhận, hiệu lực 11/12 | Hồ sơ đề nghị công nhận đang thẩm định; chưa có kết quả khác | Cả hai có kết quả đạt đã duyệt ngày 12/12 |
| SV-03 | Đạt, đã duyệt ngày 10/12 | Điểm tạm tính báo đạt, phê duyệt lúc 09:00 ngày 16/12; không có căn cứ khác | Cả hai có kết quả đạt đã duyệt ngày 12/12 |
| SV-04 | Đạt, đã duyệt ngày 10/12 | Lần đăng ký 1 không đạt, đã duyệt; lần đăng ký 2 mới ở danh sách chờ | Quyết định công nhận hợp lệ bao phủ cả QP-A và QP-B từ ngày 13/12 |
| SV-05 | Đạt, đã duyệt ngày 10/12 | Kết quả không đạt đã duyệt ngày 11/12; đã nộp phúc khảo, chưa có kết quả điều chỉnh | Cả hai có kết quả đạt đã duyệt ngày 12/12 |
| SV-06 | Đạt, đã duyệt ngày 10/12 | Có quyết định miễn tham dự, chưa có kết quả đánh giá hoặc căn cứ khác | QP-A đã đạt; QP-B đang tạm hoãn đến 31/12, không có căn cứ khác |

Không có kết quả bị hủy, quyết định bị thu hồi hoặc tranh chấp khác ngoài các thông tin đã nêu. Các quyết định công nhận trong bảng đã được xác minh nguồn và thẩm quyền.

### 12.2. Yêu cầu xử lý và đầu ra

1. Kết luận GDTC và GDQP-AN của từng người học tại thời điểm chốt.
2. Chỉ rõ thành phần nào thiếu căn cứ hoặc cần chờ xử lý.
3. Giải thích vì sao không thể dùng danh sách chờ, điểm tạm tính hoặc đơn phúc khảo làm bằng chứng hoàn thành.
4. Xác định trường hợp nào cần tính lại nếu có kết quả mới sau thời điểm chốt.
5. Có thể kết luận người nào đủ điều kiện tốt nghiệp chỉ từ bảng này không?

### 12.3. Kết quả xử lý hoàn chỉnh

| Người học | GDTC | GDQP-AN | Căn cứ và bước tiếp theo |
|---|---|---|---|
| SV-01 | Đáp ứng | Đáp ứng | Tất cả thành phần có kết quả đạt đã duyệt trước thời điểm chốt |
| SV-02 | Cần xác minh | Đáp ứng | R-101 chỉ bao phủ GDTC-A; chờ quyết định cho GDTC-B, không được xác nhận đủ GDTC |
| SV-03 | Cần xác minh | Đáp ứng | GDTC-B chưa được duyệt tại thời điểm chốt; kết quả ngày 16/12 không được đưa ngược vào bản chốt cũ |
| SV-04 | Chưa đáp ứng | Đáp ứng | Danh sách chờ không phải đăng ký đã chấp nhận và không tạo kết quả đạt GDTC-B |
| SV-05 | Chưa đáp ứng | Đáp ứng | Kết quả hiện hành của GDTC-B vẫn không đạt; đơn phúc khảo chưa thay thế nó |
| SV-06 | Chưa đáp ứng | Chưa đáp ứng | Miễn tham dự không đáp ứng GDTC-B; tạm hoãn không đáp ứng QP-B |

Với SV-03, khi kết quả được duyệt ngày 16/12, trạng thái hiện tại có thể được tính lại theo thời điểm mới. Bản chốt ngày 15/12 vẫn giữ nguyên lịch sử. Việc mở bổ sung đợt xét hoặc chuyển sang đợt sau cần theo quy trình của Cơ sở A.

SV-02 cần tính lại khi có quyết định công nhận GDTC-B. SV-05 cần tính lại khi có kết quả phúc khảo được duyệt. Nếu kết quả mới vẫn không đạt, kết luận chưa đáp ứng không đổi, nhưng căn cứ và lịch sử xử lý phải cập nhật.

Không thể kết luận bất kỳ người học nào **đủ điều kiện tốt nghiệp** chỉ từ bảng này. SV-01 mới được chứng minh đáp ứng hai nhóm đang xét; các điều kiện chương trình khác chưa được cung cấp.

### 12.4. Bộ quy tắc bàn giao và trình tự đầu-cuối

Các quy tắc sau thuộc riêng CT-2024-V1 và OUTCOME-A09-V3 của Cơ sở A trong đợt DOT-2026-12, không phải quy tắc áp dụng chung cho mọi trường.

| Mã | Điều kiện kiểm tra | Đầu ra nghiệp vụ bắt buộc |
|---|---|---|
| Q1 | Chưa xác định được quan hệ áp dụng chương trình hoặc chính sách | Dừng xác nhận đạt; ghi cần xác minh và POLICY_ASSIGNMENT_UNRESOLVED |
| Q2 | Một thành phần có kết quả đạt đã duyệt hoặc quyết định công nhận hợp lệ, ghi nhận không muộn hơn thời điểm chốt | Ghi đáp ứng thành phần; lưu căn cứ được chọn và thời điểm phê duyệt hoặc hiệu lực |
| Q3 | Chỉ có điểm chờ duyệt hoặc hồ sơ công nhận đang thẩm định, chưa có căn cứ khác | Ghi cần xác minh thành phần; dùng RESULT_NOT_APPROVED hoặc RECOGNITION_PENDING theo nguyên nhân |
| Q4 | Có kết quả hiện hành không đạt hoặc chỉ có danh sách chờ, miễn tham dự, tạm hoãn | Không xác nhận đáp ứng; ghi lý do theo từng thành phần, dùng REQUIRED_COMPONENT_MISSING hoặc DEFERRAL_ACTIVE khi phù hợp |
| Q5 | Mọi thành phần của một nhóm đều đáp ứng | Nhóm đáp ứng; chưa kết luận tốt nghiệp nếu chưa xét các nhóm khác |
| Q6 | Sau chốt có kết quả hoặc quyết định mới được duyệt | Tạo bản đánh giá ở thời điểm mới; giữ nguyên bản chốt cũ và chuyển xử lý bổ sung theo thẩm quyền |

Q4 không biến mọi trường hợp chưa biết kết quả thành không đạt. Khi có hồ sơ đang thẩm định hoặc kết quả chờ duyệt, áp dụng Q3; khi đồng thời có thành phần chưa đạt và thành phần chờ xử lý, giữ cả hai lý do và dùng nhãn tổng hợp do cơ sở quy định.

Trình tự bàn giao đủ một vòng xử lý:

1. Tiếp nhận danh sách sáu người học, xác nhận khóa 2024 và quan hệ áp dụng hợp lệ; chốt bốn thành phần cần kiểm tra.
2. Lọc căn cứ theo thời điểm 17:00 ngày 15/12/2026 và trạng thái duyệt; đối chiếu phạm vi quyết định từng thành phần, không tính trùng thành phần được bao phủ.
3. Áp dụng Q1–Q5, tạo bảng ở mục 12.3. Với mỗi dòng, bản ghi đánh giá lưu CS-A, mã người học, DOT-2026-12, CT-2024-V1, OUTCOME-A09-V3, thời điểm chốt, căn cứ từng thành phần, kết luận và lý do. Chỉ liên kết tới bản ghi nguồn thực có, không tự sinh số quyết định còn thiếu.
4. Xuất danh sách cần xử lý: SV-02 chờ công nhận GDTC-B; SV-03 chờ duyệt điểm GDTC-B; SV-04 cần căn cứ đạt GDTC-B, hiện yêu cầu học lại còn chờ suất; SV-05 chờ kết quả phúc khảo; SV-06 còn nghĩa vụ đánh giá GDTC-B và QP-B. Không đưa dữ liệu y tế vào danh sách dùng chung.
5. Khi có sự kiện mới hợp lệ, áp dụng Q6 và đối chiếu chênh lệch với bản cũ. Việc mở đợt bổ sung hay ban hành quyết định khác vẫn cần đúng thẩm quyền.

### 12.5. Vì sao chọn thiết kế này?

- **Tách thành phần khỏi nhóm:** R-101 chỉ đáp ứng GDTC-A nên SV-02 không được đi tắt qua GDTC-B. Thiết kế độ phủ ngăn một quyết định công nhận một phần làm cả nhóm chuyển thành đạt.
- **Tách thời điểm phát sinh khỏi phê duyệt:** kết quả SV-03 được duyệt ngày 16/12 chỉ có thể đi vào lần đánh giá mới. Giữ bản chốt cũ giúp đối soát được danh sách đã gửi, thay vì âm thầm sửa lịch sử.
- **Tách hoạt động khỏi căn cứ:** lần đăng ký học lại và danh sách chờ của SV-04 là các bước thực hiện nghĩa vụ, không phải kết quả đạt. Tương tự, phúc khảo của SV-05 chưa tạo một lần thi mới hay tự thay điểm.
- **Tách trạng thái xử lý khỏi quyết định cuối:** “cần xác minh” giúp phân công việc cho SV-02, SV-03 nhưng vẫn chặn xác nhận đã đáp ứng. Ngoại lệ dữ liệu đến muộn đi qua Q6, không được bỏ qua thời điểm chốt để làm đẹp báo cáo.

## 13. Các ca biên cần đưa vào quy tắc nghiệp vụ

| Ca biên | Câu hỏi cần chốt | Kết quả không được mặc định |
|---|---|---|
| Có bằng chứng từ cơ sở khác | Ai xác minh, phạm vi nào được công nhận? | Tải lên là hoàn thành |
| Công nhận một phần | Thành phần còn thiếu là gì? | Có một quyết định là đủ cả nhóm |
| Học phần đổi mã | Có bảng tương đương đúng khóa không? | Giống tên là tương đương |
| Học lại qua nhiều kỳ | Quy tắc chọn kết quả nào? | Bản cập nhật cuối là căn cứ đúng |
| Nhiều lần thi | Kết quả nào đã được phê duyệt và có hiệu lực? | Một điểm đạt bất kỳ đều được dùng |
| Phúc khảo đang mở | Điểm hiện hành còn được sử dụng không? | Nộp đơn là điểm tự thay đổi |
| Tạm hoãn | Hết hoãn phải thực hiện nghĩa vụ gì? | Tạm hoãn là miễn hoàn thành |
| Hạn chế sức khỏe | Có phương án và quyết định của ai? | Tự động miễn theo ghi chú |
| Lớp hết chỗ | Xác nhận suất cuối có kiểm soát đồng thời không? | Mọi người thấy còn chỗ đều được nhận |
| Danh sách chờ | Khi mời có kiểm tra lại tiên quyết, trùng lịch không? | Vào hàng chờ là đã đăng ký |
| Chuyển chương trình | Quy tắc bảo lưu và bổ sung nào áp dụng? | Dùng ngay bộ điều kiện của chương trình mới |
| Kết quả đến sau hạn | Được bổ sung đợt nào, do ai quyết định? | Tự mở khóa danh sách đã chốt |
| Quyết định bị thu hồi | Kết luận nào đã dùng căn cứ này? | Sửa trực tiếp mọi hồ sơ lịch sử |
| Không xác định được phiên bản | Ai xác nhận quan hệ áp dụng? | Dùng phiên bản mới nhất |

Các ca này nên được viết dưới dạng tình huống có đủ khóa, chương trình, thời điểm, trạng thái và căn cứ. Mô tả “sinh viên đã hoàn thành quân sự” mà không cho biết hoàn thành theo nguồn nào và đã được công nhận tại đâu sẽ không đủ để thiết kế quy tắc.

## 14. Phân quyền, báo cáo và bảo vệ thông tin

### Phân quyền theo hành động, không chỉ theo màn hình

Cần tách quyền:

- Nhập và sửa dữ liệu ban đầu.
- Xác minh bằng chứng.
- Thẩm định tương đương.
- Phê duyệt kết quả hoặc quyết định.
- Chạy đánh giá và xem lý do.
- Chốt danh sách.
- Mở đợt bổ sung hoặc xử lý điều chỉnh sau chốt.

Không để người chỉ tiếp nhận hồ sơ tự phê duyệt công nhận nếu quy trình không cho phép. Với sửa điểm hoặc thu hồi căn cứ, cần lưu người thực hiện, lý do và dấu vết quyết định.

### Báo cáo phục vụ điều hành

Báo cáo nên tách ít nhất:

1. Đã đáp ứng từng nhóm.
2. Chưa đáp ứng và thiếu thành phần cụ thể.
3. Đang chờ duyệt điểm.
4. Đang thẩm định công nhận.
5. Đang tạm hoãn hoặc chờ phương án phù hợp.
6. Chưa xác định được chính sách hoặc có xung đột dữ liệu.

Không cộng “đang chờ” vào số đã hoàn thành. Khi thống kê, phải nêu đối tượng, kỳ hoặc đợt, thời điểm chốt và cách xác định mẫu số. Một người có nhiều lần đăng ký không được đếm thành nhiều người trong báo cáo tỷ lệ hoàn thành.

### Hạn chế lộ dữ liệu nhạy cảm

Danh sách công khai hoặc gửi rộng không cần nêu chẩn đoán, bản chụp hồ sơ y tế hay chi tiết giấy tờ cá nhân. Người xử lý có thẩm quyền có thể cần xem bằng chứng; người chốt danh sách thường chỉ cần quyết định và phạm vi áp dụng đã xác nhận.

Liên kết bằng chứng cũng phải được phân quyền. Việc ẩn cột trong báo cáo không bảo đảm người nhận không truy cập được tệp gốc.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Gắn cờ hoàn thành ngay khi đăng ký được nhận hoặc thấy tên trong danh sách chờ | Trộn hoạt động với kết quả; người chưa học hoặc chưa đạt được đưa vào danh sách hoàn thành | Sai: có dòng đăng ký là đạt. Đúng: chỉ kết luận sau khi đối chiếu kết quả đã duyệt hoặc quyết định hợp lệ cho từng thành phần |
| Lấy chính sách mới nhất cho toàn bộ người học | Bỏ quan hệ áp dụng theo khóa; sinh thêm hoặc làm mất nghĩa vụ của chương trình cũ | Chốt cơ sở, khóa, chương trình, phiên bản chính sách và quyết định chuyển tiếp trước khi xét; thiếu quan hệ thì chuyển cần xác minh |
| Có chứng chỉ hoặc một quyết định công nhận là cho đạt cả nhóm | Không kiểm tra nguồn, thẩm quyền và độ phủ; GDTC-B bị bỏ qua dù R-101 chỉ công nhận GDTC-A | Lập từng dòng thành phần → căn cứ được công nhận; giữ riêng phần chưa được bao phủ và yêu cầu thẩm định tiếp |
| Coi miễn tham dự hoặc tạm hoãn là miễn hoàn thành | Đọc chữ “miễn” mà bỏ phạm vi; nghĩa vụ đánh giá chưa thực hiện bị xóa | Lưu loại miễn, tác động, hạn hiệu lực; chỉ đáp ứng khi chính sách và quyết định cho phép miễn đúng nghĩa vụ đang xét |
| Chọn điểm cao nhất, bản cập nhật cuối hoặc điểm người học đề nghị phúc khảo | Bỏ trạng thái duyệt và quan hệ thay thế; mất lần học cũ hoặc dùng điểm chưa có hiệu lực | Truy từ kết quả tới lần đăng ký và lần thi, áp dụng quy tắc chọn kết quả đã được cơ sở phê duyệt; lưu phiên bản trước và sau phúc khảo |
| Cho hai người cùng nhận suất cuối, hoặc tự nhận người chờ mà không kiểm tra lại | Dùng ảnh chụp sức chứa cũ và điều kiện cũ; quá tải lớp hoặc sinh đăng ký trùng lịch | Nghiệm thu quy tắc xác nhận không vượt sức chứa, thứ tự ưu tiên rõ ràng và kiểm tra lại tiên quyết, lịch, trạng thái người học lúc nhận suất |
| Đưa kết quả được duyệt sau hạn vào bản chốt cũ | Trộn thời điểm hiện tại với thời điểm xét; không giải thích được vì sao danh sách đã chốt thay đổi | Tạo bản đánh giá mới theo quy trình bổ sung, giữ bản cũ cùng thời điểm và căn cứ; không tự mở lại quyết định đã ban hành |
| Kèm hồ sơ y tế trong danh sách hoàn thành gửi chung | Chia sẻ bằng chứng vượt nhu cầu người nhận; lộ thông tin riêng kể cả khi cột dữ liệu đã ẩn | Báo cáo chung chỉ nêu trạng thái, phần còn thiếu, quyết định và bước xử lý cần thiết; kiểm tra quyền cả liên kết gốc trước khi chia sẻ |

## Bài thực hành

Các bài độc lập, không cộng dồn dữ liệu giữa các bài. Mọi quy tắc là giả định riêng tại Cơ sở A; không dùng làm quy định cho cơ sở thực tế.

### Bài 1. Phân loại căn cứ và tổng hợp nhóm

**Đầu vào:** SV-71 thuộc khóa 2024, CT-2024-V1, OUTCOME-A09-V3 đã được xác lập hợp lệ. Xét lúc 17:00 ngày 15/12/2026, dùng quy tắc ở mục 12.1. GDTC-A đạt và đã duyệt ngày 10/12; GDTC-B chỉ có miễn tham dự đến 31/12, không có kết quả hoặc hồ sơ khác. Quyết định R-201 có hiệu lực, được ghi nhận ngày 12/12, nguồn và thẩm quyền đã xác minh, công nhận toàn bộ QP-A và QP-B. Không có căn cứ bị thu hồi.

**Đầu ra:** Lập bảng bốn thành phần gồm trạng thái, căn cứ được dùng hoặc lý do không được dùng; kết luận hai nhóm và viết một thông báo tối đa ba câu cho người học. Nêu giới hạn của kết luận đối với tốt nghiệp.

### Bài 2. Tranh suất cuối và kiểm tra lại danh sách chờ

**Đầu vào:** Lớp GDTC-B-L02, kỳ 1 năm học 2026–2027, học thứ Hai 08:00–10:00, sức chứa 30, đã nhận 29 đăng ký. SV-72 và SV-73 đều thuộc CT-2024-V1, cùng chính sách được xác nhận: phải có GDTC-A đạt đã duyệt, không trùng lịch và không có đăng ký GDTC-B hiệu lực khác. Cả hai thỏa điều kiện tại lúc gửi. Cơ sở A ưu tiên theo thứ tự yêu cầu được máy chủ tiếp nhận; yêu cầu của SV-72 đứng trước SV-73. Cho phép danh sách chờ, không giữ suất chỉ vì đã vào hàng chờ. Sau đó một suất trống và SV-73 được xét mời, nhưng lúc này SV-73 đã được nhận một lớp QP-A trùng đúng thứ Hai 08:00–10:00. Không có ngoại lệ cho phép học trùng lịch; hệ thống chưa xác nhận SV-73 vào GDTC-B-L02.

**Đầu ra:** Mô tả trạng thái của hai yêu cầu sau lượt đầu; xác định số đăng ký được nhận. Lập bảng kiểm tra khi xét mời SV-73 và kết luận có được xác nhận hay không; nêu cách xử lý suất không được nhận theo quy tắc hàng chờ do cơ sở quy định. Giải thích tác động của cả hai lượt đối với điều kiện hoàn thành GDTC-B.

### Bài 3. Thi lại, học lại và phúc khảo sau chốt

**Đầu vào:** SV-74 thuộc CT-2024-V1 và OUTCOME-A09-V3. GDTC-A, QP-A, QP-B đều đạt đã duyệt trước 15/12/2026. Với GDTC-B, lần đăng ký R1 có lần thi T1 không đạt và lần thi lại T2 không đạt đã duyệt ngày 11/12. Chính sách riêng của tình huống xác định kết luận T2 là kết quả học phần hiện hành của R1, T1 giữ lịch sử. Đơn phúc khảo T2 nộp ngày 12/12 không làm dừng hiệu lực kết quả cũ. Kết quả điều chỉnh T2 thành đạt được duyệt và ghi nhận lúc 09:00 ngày 16/12, từ đó thay thế kết luận cũ của T2. Một yêu cầu học lại R2 ở kỳ tiếp theo mới ở danh sách chờ, chưa được nhận. Không có căn cứ khác hoặc quyết định tạm dừng. Đợt xét cũ chốt lúc 17:00 ngày 15/12; lần đánh giá hiện tại thực hiện lúc 10:00 ngày 16/12, được phép dùng kết quả điều chỉnh đã duyệt.

**Đầu ra:** Lập hai bản kết luận GDTC theo hai thời điểm, chỉ rõ căn cứ và lý do. Đếm số lần thi đã có trong R1 và số lần đăng ký học lại đã được chấp nhận; nêu phúc khảo có tạo lần thi mới không. Liệt kê dữ liệu phải giữ và bước cần xin thẩm quyền nếu muốn bổ sung đợt xét cũ.

### Bài 4. Thiết kế độ phủ khi chuyển chương trình

**Đầu vào:** SV-75 trước đây thuộc CT-2024-V1, đã đạt GDTC-A và GDTC-B. Quyết định chuyển chương trình hợp lệ có hiệu lực 01/01/2027 gắn SV-75 với CT-2026-V1 và OUTCOME-A10-V1 tại Cơ sở A. Bộ mới yêu cầu GDTC-X, GDTC-Y, QP-A, QP-B. Quyết định R-301 đúng thẩm quyền, có hiệu lực và được ghi nhận ngày 02/01/2027, chỉ công nhận kết quả GDTC-A cho GDTC-X và bảo lưu đủ QP-A, QP-B. Không có ánh xạ hoặc quyết định dùng GDTC-B cho GDTC-Y. Tên GDTC-B gần giống GDTC-Y. GDTC-Y chưa có kết quả, hồ sơ công nhận đang xử lý hay căn cứ khác; chỉ có quyết định tạm hoãn nghĩa vụ GDTC-Y đến 31/03/2027. Chính sách A10-V1 quy định tạm hoãn không đáp ứng hoàn thành. Thời điểm xét là 17:00 ngày 03/01/2027; mọi bản ghi trên đều đã được xác minh.

**Đầu ra:** Thiết kế bảng ánh xạ bốn thành phần của bộ mới tới căn cứ được dùng và phần còn thiếu; đưa ra kết luận hai nhóm kèm lý do. Viết hai tiêu chí nghiệm thu dạng Given–When–Then: một ca chỉ công nhận đúng phạm vi, một ca thiếu quyết định xác lập chương trình áp dụng. Trong ca thiếu quyết định, giả định cũng không còn quan hệ áp dụng nào khác có thể xác định chắc chắn; nêu vì sao không được mặc định lấy bản mới nhất.

<details>
<summary>Đáp án gợi ý 4 bài thực hành</summary>

**Bài 1.**

| Thành phần | Kết luận | Căn cứ hoặc lý do |
|---|---|---|
| GDTC-A | Đáp ứng | Kết quả đạt đã duyệt ngày 10/12, trước chốt |
| GDTC-B | Chưa đáp ứng | Miễn tham dự không miễn nghĩa vụ đánh giá; không có căn cứ hoàn thành |
| QP-A | Đáp ứng | R-201 bao phủ đúng thành phần, đã có hiệu lực và ghi nhận trước chốt |
| QP-B | Đáp ứng | R-201 bao phủ đúng thành phần, không cần tạo giả kết quả thi tại cơ sở A |

GDTC chưa đáp ứng; GDQP-AN đáp ứng. Thông báo mẫu: “GDTC còn thiếu căn cứ hoàn thành GDTC-B; quyết định miễn tham dự hiện có không thay thế kết quả đánh giá. GDQP-AN đã đáp ứng theo R-201 tại thời điểm chốt. Đây chưa phải kết luận đủ điều kiện tốt nghiệp vì các điều kiện khác chưa được xét.”

**Bài 2.** Lượt đầu nhận SV-72, tổng đăng ký được nhận là 30; SV-73 vào danh sách chờ, không phải người thứ 31 được nhận. Thứ tự ưu tiên chỉ quyết định ai được xét trước, không bỏ qua điều kiện hợp lệ.

| Kiểm tra lúc xét mời SV-73 | Kết quả theo dữ kiện | Hành động |
|---|---|---|
| Có suất trống thật, còn trong sức chứa | Có một suất | Tiếp tục kiểm tra; chưa đồng nghĩa được nhận |
| Tiên quyết GDTC-A | Đạt đã duyệt | Qua kiểm tra tiên quyết |
| Trùng lịch tại thời điểm xác nhận | Trùng QP-A | Không xác nhận đăng ký GDTC-B-L02 |
| Có đăng ký GDTC-B hiệu lực khác | Chưa có theo dữ kiện | Không vướng điều kiện này, nhưng không bù được lỗi trùng lịch |

Thông báo lý do trùng lịch, không giữ suất vô hạn; chuyển xét người kế tiếp hoặc xử lý lại lời mời theo quy tắc hàng chờ đã được cơ sở phê duyệt. Không tự hủy lớp QP-A của SV-73. Cả việc nhận SV-72 lẫn việc xếp chờ SV-73 đều chưa chứng minh hoàn thành GDTC-B vì chưa có kết quả đạt hoặc quyết định công nhận.

**Bài 3.** Tại chốt 15/12, GDTC chưa đáp ứng vì kết quả hiện hành T2 vẫn không đạt, GDTC-A đã đạt; đơn phúc khảo không thay thế kết quả. Tại 10:00 ngày 16/12, GDTC đáp ứng do T2 điều chỉnh thành đạt đã được duyệt lúc 09:00 và GDTC-A đã đạt. Bản chốt cũ không thay đổi; GDQP-AN đáp ứng ở cả hai thời điểm theo dữ kiện.

R1 có **hai lần thi T1, T2**; phúc khảo là điều chỉnh của T2, không phải T3. Có **0 lần đăng ký học lại được chấp nhận**: R2 chỉ là yêu cầu đang chờ; R1 vẫn là lần đăng ký nguồn của kết quả. Giữ kết quả T1, hai phiên bản kết luận T2, hồ sơ và quyết định phúc khảo, R1, trạng thái yêu cầu R2, hai bản đánh giá cùng chính sách và thời điểm. Muốn bổ sung đợt cũ phải chuyển đơn vị có thẩm quyền quyết định mở bổ sung hoặc áp dụng đợt sau, không tự đổi hạn chốt hoặc sửa danh sách đã ban hành.

**Bài 4.**

| Yêu cầu CT-2026-V1 | Căn cứ được dùng | Kết luận tại 03/01/2027 |
|---|---|---|
| GDTC-X | R-301 công nhận từ GDTC-A | Đáp ứng |
| GDTC-Y | Không có căn cứ hoàn thành; quyết định tạm hoãn chỉ thay thời hạn nghĩa vụ | Chưa đáp ứng, ghi DEFERRAL_ACTIVE và phần còn thiếu |
| QP-A | Phần bảo lưu QP-A trong R-301 | Đáp ứng |
| QP-B | Phần bảo lưu QP-B trong R-301 | Đáp ứng |

GDTC chưa đáp ứng, GDQP-AN đáp ứng. Không dùng GDTC-B cho GDTC-Y vì giống tên không phải ánh xạ được duyệt. Hai tiêu chí nghiệm thu mẫu:

- **Given** người học đã được gắn hợp lệ với CT-2026-V1/A10-V1 và R-301 chỉ công nhận GDTC-X, **When** xét nhóm GDTC, **Then** GDTC-X đáp ứng nhưng GDTC-Y vẫn chưa đáp ứng; giữ lý do tạm hoãn và không công nhận thêm ngoài phạm vi.
- **Given** thiếu quyết định chuyển và không xác định chắc chắn được quan hệ áp dụng khác, **When** chạy xét, **Then** trả cần xác minh với POLICY_ASSIGNMENT_UNRESOLVED, không mặc định CT-2026-V1/A10-V1. Bộ điều kiện chưa xác định thì mọi phép đối chiếu sau đó có thể đúng phép tính nhưng sai nghĩa vụ của người học.

</details>

## Câu hỏi tự kiểm tra

1. Một mã học phần GDTC-B có đủ để xác định lần thi tạo ra kết quả đang dùng hay không? Cần truy qua những đối tượng nào?
2. Vì sao một học phần không tham gia tính điểm trung bình vẫn có thể chặn xác nhận hoàn thành chương trình?
3. Một chứng chỉ đã tải lên khác quyết định công nhận ở những điểm nghiệp vụ nào?
4. Vì sao kết quả được duyệt sau thời điểm chốt không tự động sửa được bản xét đã chốt, dù hoạt động học diễn ra trước hạn?
5. “Không áp dụng” và “cần xác minh” khác nhau thế nào? Có được dùng một trong hai để che thiếu dữ liệu không?
6. Đã đáp ứng cả GDTC lẫn GDQP-AN có đủ chứng minh tốt nghiệp không? Kết luận nên giới hạn thế nào?

<details>
<summary>Đáp án gợi ý 6 câu hỏi tự kiểm tra</summary>

1. **Không.** Cần truy từ kết quả và phiên bản đang có hiệu lực đến lần thi, lần đăng ký, lớp học phần và kỳ học, rồi đối chiếu học phần trong chương trình. Cùng mã GDTC-B có thể có nhiều lớp, lần học lại và lần thi nên không xác định duy nhất được nguồn kết quả.
2. Tính điểm trung bình và đáp ứng nghĩa vụ là hai quy tắc riêng. Nếu chương trình và chính sách áp dụng xác định đó là thành phần bắt buộc, thiếu căn cứ hoàn thành vẫn chặn xác nhận dù điểm không tham gia công thức trung bình.
3. Tệp tải lên là bằng chứng đề nghị, chưa chứng minh cơ sở tiếp nhận chấp nhận nguồn, thẩm quyền hay tương đương. Quyết định công nhận thể hiện phạm vi được chấp nhận, đối tượng, căn cứ, hiệu lực và người có thẩm quyền; chỉ phần hợp lệ mới đi vào đánh giá.
4. Ngày thực hiện hoạt động khác ngày phê duyệt và ngày dữ liệu được phép sử dụng. Bản chốt phải phản ánh dữ kiện hợp lệ tại thời điểm của nó; dữ kiện mới cần bản đánh giá mới hoặc thủ tục bổ sung được phép để không làm sai dấu vết lịch sử.
5. Không áp dụng là chính sách đã xác định người học không có nghĩa vụ đó; cần xác minh là chưa đủ cơ sở kết luận. Cả hai đều cần căn cứ và lý do, không được dùng không áp dụng để biến dữ liệu thiếu thành đã hoàn thành hay coi cần xác minh là được qua vòng xét.
6. Chưa đủ vì còn các điều kiện khác của chương trình và quy trình xét tốt nghiệp. Chỉ kết luận “đáp ứng hai nhóm GDTC, GDQP-AN theo chương trình, chính sách và thời điểm đã nêu”, tránh mở rộng sang kết luận tốt nghiệp chưa được kiểm chứng.

</details>

## Checklist nghiệm thu

Chỉ đánh dấu khi có dữ liệu, quy tắc hoặc kết quả kiểm thử chứng minh được tiêu chí tương ứng:

- [ ] Mỗi người học truy được đến cơ sở đào tạo, khóa, chương trình và phiên bản chính sách áp dụng; trường hợp thiếu quan hệ bị chặn xác nhận đạt.
- [ ] Danh mục đầy đủ thành phần bắt buộc, thành phần lựa chọn và cách tổng hợp được ghi theo đúng bộ điều kiện.
- [ ] Học phần, lớp học phần, kỳ học, lần đăng ký và lần thi có định danh, quan hệ nguồn rõ ràng, không gộp thành một cờ hoàn thành.
- [ ] Kết quả tạm tính, chưa duyệt, bị thay thế hoặc bị hủy được loại đúng quy tắc, có lý do và lịch sử chọn căn cứ.
- [ ] Miễn học, miễn đánh giá, miễn nghĩa vụ, công nhận và tạm hoãn có phạm vi, hiệu lực và tác động riêng được kiểm thử.
- [ ] Quyết định công nhận một phần chỉ đáp ứng đúng các thành phần được bao phủ và báo rõ phần còn thiếu.
- [ ] Các ca tiên quyết chưa đạt, trùng lịch, hai yêu cầu tranh suất cuối và nhận từ danh sách chờ cho kết quả đúng quy tắc, không vượt sức chứa.
- [ ] Học lại giữ lịch sử lần đăng ký; thi lại giữ lần thi; phúc khảo chỉ thay căn cứ khi có kết quả điều chỉnh được phê duyệt.
- [ ] Thời điểm chốt và quy tắc dữ liệu đến muộn đã được kiểm thử bằng hai bản đánh giá trước và sau sự kiện mới, không ghi đè bản cũ.
- [ ] Từng kết luận giải thích được bằng thành phần, căn cứ và mã lý do; trường hợp vừa chưa đạt vừa chờ xử lý không bị mất lý do chi tiết.
- [ ] Quyền tiếp nhận, xác minh, phê duyệt và chốt được tách đúng thẩm quyền; báo cáo chung không lộ hồ sơ y tế hay liên kết gốc ngoài quyền người nhận.
- [ ] Báo cáo phân biệt hoàn thành từng nhóm với tốt nghiệp tổng thể, đếm người học thay vì đếm số lần đăng ký và nêu rõ thời điểm xét.

## Tổng kết

Giáo dục thể chất và giáo dục quốc phòng, an ninh không nên được quản lý bằng một cờ hoàn thành thiếu căn cứ. Phân tích đúng bắt đầu từ **chương trình của từng khóa và chính sách của cơ sở đào tạo**, sau đó đối chiếu từng thành phần với kết quả hoặc quyết định hợp lệ.

Ba nguyên tắc cần giữ:

1. **Hoạt động không thay thế kết quả:** đăng ký, tham dự, danh sách chờ hoặc nộp hồ sơ chưa chứng minh đã hoàn thành.
2. **Bằng chứng không thay thế quyết định:** cần đúng nguồn, đúng phạm vi, đúng hiệu lực và đúng thẩm quyền công nhận.
3. **Kết luận phải có thời điểm:** giữ phiên bản chính sách, căn cứ và lịch sử để giải thích được cả bản xét hiện tại lẫn những bản đã chốt.

## Tài liệu tham khảo

Các nguồn dưới đây dùng để tra cứu văn bản gốc và xác định phạm vi áp dụng, không khẳng định tình trạng hiệu lực tại một cơ sở cụ thể. Trước khi đặc tả cho trường thực tế, phải kiểm tra văn bản sửa đổi, thay thế, điều khoản chuyển tiếp và quy chế do trường ban hành; các mã chính sách Cơ sở A trong bài hoàn toàn giả định.

1. **Bộ Giáo dục và Đào tạo – Thông tư 25/2015/TT-BGDĐT, quy định về chương trình môn học Giáo dục thể chất thuộc các chương trình đào tạo trình độ đại học.** Tra cứu phạm vi chương trình GDTC, tổ chức thực hiện và căn cứ xây dựng bộ yêu cầu tại cơ sở; tìm theo số văn bản trong [Cơ sở dữ liệu quốc gia về văn bản pháp luật](https://vbpl.vn/).
2. **Bộ Giáo dục và Đào tạo – Thông tư 05/2020/TT-BGDĐT, ban hành Chương trình giáo dục quốc phòng và an ninh trong trường trung cấp sư phạm, cao đẳng sư phạm và cơ sở giáo dục đại học.** Tra cứu cấu trúc, đối tượng và nội dung chương trình GDQP-AN để kiểm tra độ phủ yêu cầu, không suy từ tên chứng chỉ; tra theo số văn bản trên [Cổng thông tin Bộ Giáo dục và Đào tạo](https://moet.gov.vn/).
3. **Bộ Giáo dục và Đào tạo – Thông tư 08/2021/TT-BGDĐT, ban hành Quy chế đào tạo trình độ đại học.** Tra cứu các mục đánh giá kết quả học tập, công nhận kết quả học tập và chuyển đổi tín chỉ, công nhận tốt nghiệp; đối chiếu với quy chế và phiên bản chính sách của trường trong [Cơ sở dữ liệu quốc gia về văn bản pháp luật](https://vbpl.vn/).
