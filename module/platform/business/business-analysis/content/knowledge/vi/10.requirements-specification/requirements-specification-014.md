# Rà soát đặc tả cùng đồng nghiệp để phát hiện mơ hồ và mâu thuẫn

Người viết thường hiểu nhiều điều không được ghi trong đặc tả: nguồn của một ngưỡng tiền, ý nghĩa của một trạng thái hoặc bước xảy ra trước khi phân công. Đồng nghiệp đọc với bối cảnh khác có thể phát hiện những chỗ phải đoán, câu cho hai kết quả hoặc một ví dụ trái quy tắc.

Rà soát cùng đồng nghiệp, hay peer review, tạo một cơ hội kiểm tra nội dung trước khi sai khác đi vào triển khai và nghiệm thu. Mục tiêu là làm rõ hành vi, căn cứ và khả năng kiểm chứng, không phải tìm người mắc lỗi hoặc sửa mọi câu theo phong cách của người đọc.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Chuẩn bị phạm vi, căn cứ và vai trò cho một vòng rà soát đặc tả.
- Nhận diện mơ hồ, mâu thuẫn, thiếu điều kiện, sai nguồn và tiêu chí không kiểm tra được.
- Viết bình luận có vị trí, bằng chứng, tác động cùng câu hỏi hoặc hướng sửa.
- Phân loại và giải quyết phát hiện mà không dùng đa số để thay quy tắc.
- Kiểm tra lại bản sửa, giữ lịch sử cùng giới hạn của peer review so với nghiệm thu giải pháp.

## 1. Peer review kiểm tra điều gì?

| Góc kiểm tra | Câu hỏi | Ví dụ dấu hiệu |
|---|---|---|
| Rõ nghĩa | Có bao nhiêu cách hiểu hợp lý, từ nào chưa có định nghĩa? | “Duyệt”, “nhanh”, “hợp lệ”, “mới nhất”. |
| Nhất quán | Cùng điều kiện có cho cùng kết quả ở mọi phần không? | Đoạn ghi “từ 20 triệu”, ví dụ đúng 20 triệu lại đến trưởng bộ phận. |
| Đủ trong phạm vi | Có đầu vào, luồng, ngoại lệ, dữ liệu hoặc quyền quan trọng bị bỏ không? | Chỉ có ca đủ chứng từ, thiếu cách trả bổ sung. |
| Đúng căn cứ | Nội dung có khớp quy tắc, nhu cầu và quyết định hiện hành không? | Tự làm tròn số tiền để tiện xử lý. |
| Có thể kiểm chứng | Có thể xác định đạt/không đạt bằng bằng chứng nào? | “Hệ thống xử lý tốt mọi lỗi” không có điều kiện/kết quả. |
| Khả năng thực hiện | Có giả định hoặc phụ thuộc chưa được xác minh không? | Mặc định mọi nguồn có sẵn mốc cần đo. |
| Truy vết và phạm vi | Biết nguồn, phiên bản, áp dụng ở đâu, ai xác nhận không? | Bản nháp được dùng như quyết định đã có hiệu lực. |

Đây là tiêu chí gợi ý, cần chọn theo tác động cùng cách quản trị tổ chức. Một thay đổi nhỏ không cần buổi họp dài, nhưng vẫn cần kiểm tra những điều ảnh hưởng tính đúng của hành vi.

### Không đồng nhất review với phê duyệt

Người rà soát có thể nhận xét chất lượng, cơ chế, dữ liệu hoặc ví dụ. Họ chỉ có quyền chấp thuận nội dung trong phạm vi được giao. Đồng nghiệp đồng ý không tự làm một thay đổi chính sách hợp lệ; người quản trị công cụ đánh dấu đã rà không tự chứng minh nghiệp vụ được xác nhận.

Cũng không cần tự tạo một vòng xin phép mới cho mọi yêu cầu. Dùng cơ chế đang áp dụng, chỉ làm rõ ai quyết định loại nội dung nào và bằng chứng cần giữ.

## 2. Chuẩn bị một vòng rà soát có mục đích

Người viết hoặc người phụ trách cần nêu:

```text
Mã/phạm vi đặc tả và phiên bản cần rà:
Mục tiêu vòng rà soát:
Phần mới hoặc thay đổi so với bản trước:
Nguồn quy tắc/nhu cầu/định nghĩa hiện hành:
Kịch bản và điểm rủi ro cần chú ý:
Những phần còn là giả định/câu hỏi mở:
Người rà theo chuyên môn và quyền được giao:
Cách ghi bình luận, thời điểm phản hồi, người xử lý:
Điều kiện để kết thúc vòng và phần có thể còn mở:
```

Không gửi cả kho tài liệu rồi yêu cầu “xem giúp có gì sai không” nếu nhóm cần một quyết định cụ thể. Người rà cần đủ bối cảnh để hiểu, nhưng không nên phải tìm quy tắc chính trong nhiều bản không rõ trạng thái.

### Chọn góc đọc bổ sung nhau

- Một người nghiệp vụ đối chiếu ý nghĩa, quy tắc và khả năng vận hành.
- Một người phân tích hoặc đồng nghiệp thử đọc như người chưa có bối cảnh.
- Người hệ thống/thực hiện xem dữ liệu, phụ thuộc và các cách hiểu khi triển khai.
- Người kiểm tra xem tiêu chí, ca biên, ngoại lệ và nguồn bằng chứng.

Không nhất thiết luôn có bốn người riêng. Chọn theo rủi ro và phạm vi; nếu một góc chưa có nguồn, ghi giới hạn cùng cách xử lý. Một người hiểu nghiệp vụ không tự biết mọi API, người kỹ thuật không tự xác nhận chính sách.

Tài liệu có thông tin nhạy cảm cần người xem cùng quyền phù hợp. Có thể dùng dữ liệu giả lập cho ví dụ; không chia sẻ toàn bộ hồ sơ thật chỉ để review cách diễn đạt.

## 3. Đọc theo kịch bản, không chỉ đọc từng câu

Đọc từ đầu giúp hiểu mạch, nhưng để phát hiện mâu thuẫn cần theo một trường hợp qua nhiều phần: mục tiêu, điều kiện, hành vi, dữ liệu, ngoại lệ và tiêu chí.

Một mạch rà:

```mermaid
flowchart LR
    A[Hiểu phạm vi và căn cứ] --> B[Đi qua kịch bản cơ sở]
    B --> C[Thay điều kiện biên/ngoại lệ]
    C --> D[Đối chiếu các phần liên quan]
    D --> E[Ghi phát hiện có căn cứ]
    E --> F[Xử lý và sửa]
    F --> G[Rà lại ảnh hưởng]
```

Với mỗi câu quan trọng, hỏi:

- Chủ thể phải làm gì, khi nào và trong điều kiện nào?
- Đầu vào hoặc trạng thái nào được giả định; ai bảo đảm?
- Nếu điều kiện không đạt, điều gì xảy ra và điều gì bị ngăn?
- Cùng trường hợp này, bảng, sơ đồ và ví dụ có cùng kết quả không?
- Dữ liệu nào chứng minh đạt; mốc và mã có đúng nghĩa không?
- Có phần nào là chính sách mới nhưng chưa có nguồn đúng quyền?

Không cần tạo một tài liệu mới cho mọi góc đọc. Có thể đánh dấu trực tiếp vào yêu cầu hoặc ghi trong danh sách phát hiện có liên kết.

## 4. Phát hiện những dạng mơ hồ thường gặp

| Dạng | Ví dụ | Cách làm rõ |
|---|---|---|
| Từ chưa định nghĩa | “Đã duyệt”, “phiếu hợp lệ”. | Tách phân công, bắt đầu xem xét, chấp thuận; nói điều kiện hợp lệ nào. |
| Chủ thể không rõ | “Sẽ kiểm tra chứng từ”. | Ai hoặc thành phần nào, nguồn gì và lúc nào? |
| Điều kiện mơ hồ | “Khoản lớn gửi giám đốc”. | Ngưỡng, dấu so sánh, đơn vị và điều kiện đủ. |
| Thứ tự ngầm | Có đủ kiểm tra tiền/chứng từ nhưng không nói trước sau. | Nêu thứ tự, cổng đi tiếp cùng hành vi bị ngăn. |
| Kết quả chung | “Báo lỗi phù hợp”. | Nội dung người dùng cần biết, trạng thái, dữ liệu và việc không phát sinh. |
| Định lượng thiếu bối cảnh | “Phản hồi hai giây”. | Thao tác, tải, dữ liệu, môi trường, mốc và cách tính lỗi. |
| Ngoại lệ không căn cứ | “Người duyệt bận thì chuyển người khác”. | Nguồn ủy quyền, phạm vi, quyền và cách chọn cần được xác nhận. |
| Dữ liệu bị đổi nghĩa | Quyết định được gọi là bắt đầu xem xét. | Giữ định nghĩa mốc đúng và nguồn xác nhận. |

Một từ mơ hồ không nhất thiết phải thay trong mọi câu nếu đã có định nghĩa rõ áp dụng chung. Tuy vậy, cần bảo đảm người đọc tìm được định nghĩa và các phần không dùng cùng từ cho các nghĩa khác nhau.

## 5. Phân biệt lỗi, câu hỏi và sở thích biên tập

| Loại phát hiện | Ví dụ | Xử lý |
|---|---|---|
| Sai lệch có căn cứ | Đúng 20 triệu đến trưởng bộ phận trái quy tắc. | Sửa theo nguồn, phân tích phần liên quan và kiểm tra lại. |
| Mơ hồ/thiếu thông tin | Chưa biết nguồn ghi mốc bắt đầu xem xét. | Làm rõ, ghi câu hỏi và tác động nếu chưa đủ. |
| Giả thuyết rủi ro | Có thể kênh API bỏ kiểm tra chứng từ. | Tìm bằng chứng trên kênh liên quan, chưa coi đã xảy ra. |
| Đề nghị thay đổi | Người rà muốn đổi ngưỡng thành 30 triệu. | Tách thành đề nghị, chuyển đúng thẩm quyền; không sửa như lỗi câu chữ. |
| Sở thích trình bày | Thích đổi từ đồng nghĩa nhưng không làm rõ thêm. | Cân nhắc tính nhất quán/khả năng đọc, không để nó che vấn đề nội dung. |

Mức ưu tiên của phát hiện nên dựa vào tác động đến tính đúng, quyền, dữ liệu, kiểm tra và quyết định. Không chỉ tính số bình luận. Một lỗi ngưỡng tiền có thể quan trọng hơn nhiều đề nghị sửa dấu câu.

Không dùng review để mở rộng phạm vi vô hạn. Một ý tưởng mới có thể đáng xem, nhưng cần nguồn, giá trị, công sức cùng quyết định phạm vi. Tách nó khỏi sửa sai trong phần đã được giao.

## 6. Viết bình luận giúp người khác xử lý

Một bình luận tốt có vị trí, vấn đề, căn cứ, tác động và câu hỏi/hướng sửa. Không nhất thiết dài, nhưng cần rõ hơn “không ổn” hoặc “xem lại”.

```text
Mã/đoạn và phiên bản:
Điều đang được hiểu:
Vấn đề cùng căn cứ:
Tác động:
Câu hỏi hoặc hướng sửa đề xuất:
Phần cần đúng người xác nhận nếu có:
```

Ví dụ:

> R03 của bản 0.4 ghi “trên 20 triệu đến giám đốc”, nên phiếu đúng 20 triệu không thuộc nhánh này. Quy tắc đã xác nhận dùng “từ 20 triệu”. Đề nghị sửa dấu so sánh và cập nhật ví dụ/ca kiểm tra đúng ngưỡng; nếu đang đề nghị đổi chính sách, cần tách thành quyết định riêng.

Bình luận nêu hành vi có thể sai và cách xử lý, không đánh giá người viết. Người viết có thể có dữ kiện khác; họ cần cung cấp nguồn hoặc làm rõ, không chỉ bác bình luận vì “trước giờ vẫn viết vậy”.

### Khi chưa chắc

Nêu câu hỏi cùng lý do: “Tôi chưa thấy nguồn cho mốc này; nó có phản ánh bắt đầu xem xét hay mở danh sách? Nếu là mở danh sách, phép đo chờ sẽ khác định nghĩa”. Không cần khẳng định lỗi đã xảy ra khi chưa có bằng chứng.

## 7. Giải quyết phát hiện có dấu vết

Một danh sách có thể dùng:

| Trường | Ý nghĩa |
|---|---|
| Mã, vị trí, phiên bản | Liên kết đúng nội dung được rà. |
| Loại, mức tác động và căn cứ | Tách lỗi, câu hỏi, đề nghị; giải thích ưu tiên. |
| Người phát hiện/người xử lý | Ai có thể làm rõ và cập nhật. |
| Hướng xử lý | Chấp nhận sửa, cần kiểm chứng, đề nghị thay đổi, không sửa có lý do… |
| Người/quyết định xác nhận | Chỉ ghi khi cần theo quyền và cơ chế tổ chức. |
| Bản sửa và bằng chứng | Biết đã sửa điều gì, liên quan phần nào. |
| Kết quả rà lại | Đã giải quyết đúng, còn mở hoặc phát hiện mới. |

Không giải quyết bằng “đồng ý với ba người nên chọn cách này” nếu quy tắc đã rõ. Với dữ kiện mâu thuẫn, tìm nguồn; với chính sách, đúng thẩm quyền; với ưu tiên, trình lựa chọn cùng tác động.

### Kiểm tra bản sửa, không chỉ đếm đã đóng

Sửa dấu so sánh có thể ảnh hưởng bảng quyết định, mô hình quy trình, tiêu chí, hướng dẫn và dữ liệu đối chiếu. Rà lại phần liên quan cùng kịch bản. Không đóng phát hiện chỉ vì người viết trả lời “đã sửa” mà chưa kiểm tra nội dung phù hợp.

Có thể kết thúc vòng review khi các vấn đề trọng yếu đã xử lý theo điều kiện nhóm thống nhất, phần còn mở có tác động cùng người nhận và quyết định tiếp theo đủ căn cứ. Không cần sửa mọi sở thích trình bày trước khi tiếp tục công việc; cũng không bỏ lỗi bắt buộc chỉ vì gần hết thời gian.

## 8. Tình huống: đặc tả duyệt phiếu

### 8.1. Căn cứ giả lập

Số tiền tính bằng đồng Việt Nam:

1. Trước tiên số tiền phải là **số nguyên dương**.
2. Nếu hợp lệ nhưng phiếu thiếu chứng từ, trả lại bổ sung **trước khi chọn cấp duyệt**.
3. Hợp lệ, đủ chứng từ, **dưới 20.000.000 đồng**: trưởng bộ phận duyệt.
4. Hợp lệ, đủ chứng từ, **từ 20.000.000 đồng**: giám đốc duyệt.
5. Đo thời gian chờ và tỷ lệ sai cấp.

Không tự làm tròn hoặc đổi số tiền để cho qua. Phiếu 25 triệu thiếu chứng từ chưa được chọn giám đốc. Phiếu đúng 20 triệu đủ chứng từ phải đến giám đốc. Phân công chưa có nghĩa chấp thuận khoản chi.

Một bộ ví dụ rà soát nên có 0, số âm, phần lẻ, 0 đồng thời thiếu chứng từ, 25 triệu thiếu chứng từ, 19.999.999 và đúng 20.000.000 đủ chứng từ. Có thể thêm một đồng để kiểm tra việc không tự đưa mức tối thiểu ngoài nguồn.

### 8.2. Kiểm tra phần dữ liệu và phép đo

Trong bài:

```text
Thời gian chờ = Bắt đầu xem xét − Được giao vào hàng đợi duyệt

Tỷ lệ sai cấp (%) =
  Số phiếu đủ điều kiện được phân lần đầu sai cấp
  / Tổng số phiếu đủ điều kiện đã được phân cấp lần đầu
  × 100
```

Đủ điều kiện là tiền nguyên dương và đủ chứng từ. Mỗi phiếu tính lần phân đầu, sửa lại không xóa sai ban đầu. Mẫu số bằng 0 thì tỷ lệ chưa xác định. Phiếu chưa đủ điều kiện lọt vào hàng duyệt báo riêng.

Phiếu chưa bắt đầu xem xét cần báo số lượng cùng tuổi hàng chờ tại thời điểm chốt, không gán chờ bằng 0. Phiếu đã bắt đầu nhưng thiếu mốc là khoảng trống dữ liệu khác. Mốc quyết định còn gồm xử lý, không thay cho bắt đầu xem xét.

Review cần kiểm tra nguồn ghi mốc, điều kiện chứng từ tại phân đầu, mã phiếu và lịch sử. Chỉ viết “có báo cáo đầy đủ” chưa giúp biết nguồn có đủ và đúng nghĩa không. Công sức chuẩn bị/bổ sung nằm ngoài phép đo hàng đợi, cần thêm nếu mục tiêu liên quan toàn hành trình.

### 8.3. Giữ đúng giới hạn review

Các bên cùng tìm được đáp án đúng cho ví dụ là bằng chứng đã làm rõ cách hiểu trong phạm vi. Chưa chứng minh bản giải pháp thực thi đúng. Cần chạy kiểm tra với bản, môi trường, kênh, dữ liệu và kết quả thực tế; sau vận hành cần đo kết quả riêng.

Nếu tỷ lệ sai cấp giảm mà chờ chưa giảm, có thể còn nguyên nhân tải hoặc cách xử lý. Không dùng peer review đạt làm cam kết rằng mọi mục tiêu vận hành chắc chắn đạt.

## 9. Ví dụ độc lập: review định danh và tích hợp

Đơn hàng giả lập 900.000 đồng có hai yêu cầu hoàn 300.000 đồng và 200.000 đồng; yêu cầu thứ hai gửi trùng. Giả sử hai yêu cầu độc lập thành công một lần, bản gửi lại không tạo thêm khoản hoàn, tổng đúng là 500.000 đồng, phần giá trị chưa hoàn 400.000 đồng.

Một bình luận cần thiết nếu đặc tả cộng mọi thông điệp:

> Phần tính tiền đang đếm lần gửi thay vì yêu cầu hoàn độc lập. Hai bản gửi của cùng yêu cầu 200.000 đồng không tạo thêm khoản hoàn. Cần làm rõ mã, phạm vi định danh, kết quả chưa rõ, gửi đồng thời và nguồn đối soát; không khử trùng chỉ theo số tiền.

Với giao hàng, dữ kiện yêu cầu đối soát theo mã vận đơn và mã sự kiện khi thông báo sai thứ tự, trùng hoặc thất lạc. Reviewer cần hỏi thời điểm xảy ra/nhận được phân biệt không, nguồn nào xác định sự kiện thiếu, ai xử lý xung đột. Không chấp nhận câu “cập nhật theo bản đến sau cùng” nếu nó có thể làm lùi trạng thái chỉ vì sự kiện cũ đến muộn; không tự tạo sự kiện thiếu theo phỏng đoán.

Hai bối cảnh độc lập với duyệt phiếu. Dùng cùng cách review nhưng giữ quy tắc cùng bằng chứng riêng, không cộng số liệu hoặc áp ngưỡng tiền của một luồng sang luồng khác.

## 10. Bài thực hành: bình luận nào giải quyết đúng vấn đề?

### Đề bài và bản đặc tả nháp

Dùng quy tắc mục 8. Bản 0.4 có mười dòng:

| Mã | Nội dung |
|---|---|
| R01 | Hệ thống tự duyệt mọi phiếu thành công. |
| R02 | Số tiền lẻ được làm tròn, 0 mặc định thành 1 đồng. |
| R03 | Chọn cấp theo tiền trước, sau đó báo thiếu chứng từ. |
| R04 | Trưởng bộ phận xử lý đến 20 triệu, giám đốc trên 20 triệu. |
| R05 | Nếu giám đốc bận, chọn người đang rảnh; chưa có nguồn ủy quyền. |
| R06 | Báo lỗi phù hợp để không gián đoạn. |
| R07 | Mốc bắt đầu xem xét là lúc mở danh sách; chưa xác minh ý nghĩa nguồn. |
| R08 | Chỉ giữ cấp cuối cùng, phiếu đã sửa về đúng thì không tính sai. |
| R09 | Tỷ lệ sai cấp chia mọi phiếu gửi, kể cả tiền không hợp lệ hoặc thiếu chứng từ. |
| R10 | Kiểm tra 10 triệu và 30 triệu đủ chứng từ; nếu đúng thì toàn bộ yêu cầu đạt. |

Bình luận của đồng nghiệp:

- **C1:** R04 sai ở đúng 20 triệu theo căn cứ; đề nghị sửa ngưỡng và ví dụ liên quan.
- **C2:** R03 giúp chuyển nhanh nên cứ giữ, ba người trong nhóm đồng ý là đủ.
- **C3:** Nên thay mọi chữ “phiếu” bằng “yêu cầu chi” vì người rà thích cách gọi, nhưng chưa có định nghĩa hay khác biệt ý nghĩa.
- **C4:** R07 có nguy cơ dùng sai mốc; cần chủ dữ liệu cùng nghiệp vụ xác minh trước kết luận phép đo.
- **C5:** Tất cả đã được bình luận trên tài liệu nên coi như nghiệm thu hệ thống và phát hành.

Người viết sửa R04 trong bản 0.5 thành đúng ngưỡng, nhưng bảng quyết định và ca thử đính kèm vẫn dùng “đến 20 triệu là trưởng bộ phận”. Chưa có giải pháp được chạy thử trong bài.

Thực hiện:

1. Ghi phát hiện cho R01–R10, phân biệt điều sai rõ từ nguồn với điều cần hỏi thêm.
2. Phân loại C1–C5: bình luận có căn cứ, đề nghị trái quy tắc, sở thích hoặc kết luận vượt bằng chứng.
3. Viết ba bình luận chất lượng có vị trí, căn cứ, tác động và hướng xử lý.
4. Nêu vì sao chưa đóng phát hiện R04 sau bản 0.5; chỉ ra phần cần rà lại.
5. Đề xuất người phối hợp cho chính sách, dữ liệu, thực hiện và kiểm tra; không tự gán quyền mới theo chức danh.
6. Viết điều kiện kết thúc vòng review, phần còn mở và bước cần có trước kết luận nghiệm thu/phát hành.

Hãy tự review trước khi đọc phần đối chiếu.

### Tự đối chiếu

**1. Những phát hiện cần giữ**

R01 mơ hồ về tự phân công hay tự chấp thuận và hứa mọi ca thành công. R02 trái điều kiện nguyên dương, tự làm sai giá trị. R03 đảo thứ tự. R04 sai đúng ngưỡng. R08 che lỗi phân đầu. R09 sai mẫu số. R10 thiếu ca lỗi, chứng từ, đúng ranh giới và suy rộng phạm vi kiểm tra.

R05 thiếu căn cứ ủy quyền/quyền chọn, không được tự thực hiện như một chính sách đã có. R06 thiếu loại lỗi, trạng thái và hành vi tiếp; cần làm rõ. R07 có nguy cơ sai nghĩa, cần kiểm chứng nguồn; không được tự dùng nhãn để coi mở danh sách là bắt đầu xem xét.

Có thể một dòng có nhiều vấn đề. Nên tách phát hiện nếu cần người xử lý/bằng chứng khác, không gộp thành một bình luận “tài liệu chưa tốt”.

**2. Đánh giá bình luận**

C1 có căn cứ và hướng sửa. C2 trái quy tắc chứng từ; đa số không cấp quyền bỏ điều kiện bắt buộc. C3 hiện là sở thích trình bày; cần xem từ điển và tính nhất quán nếu muốn đổi, không ưu tiên hơn lỗi ngưỡng. C4 là câu hỏi rủi ro có lý do và đúng hướng kiểm chứng. C5 vượt bằng chứng: bình luận không chứng minh hành vi giải pháp, nghiệm thu hoặc phát hành.

**3. Ba bình luận minh họa**

Với R02: “Bản 0.4 cho phép đổi 0 thành 1 và làm tròn phần lẻ, trái quy tắc kiểm tra số nguyên dương. Điều này biến đầu vào không hợp lệ thành phân công. Đề nghị chặn và trả lỗi, không thay giá trị để cho qua; bổ sung ca 0, âm, phần lẻ và kiểm tra thứ tự”.

Với R03: “Quy tắc yêu cầu phiếu tiền hợp lệ nhưng thiếu chứng từ trả bổ sung trước chọn cấp. R03 chọn trước sẽ tạo phân công không đủ điều kiện. Đề nghị đổi thứ tự và xác nhận không có phân công ở ca 25 triệu thiếu chứng từ; cập nhật bảng/tiêu chí cùng phần liên quan”.

Với R08/R09: “Cách tính đang dùng cấp cuối và mọi phiếu gửi, khác định nghĩa lần phân đầu trên phiếu đủ điều kiện. Nó có thể che sai đã sửa và hạ tỷ lệ bằng phiếu chưa được phân. Đề nghị giữ dữ liệu lần đầu, dùng đúng mẫu số, báo lỗi đầu vào riêng; phối hợp chủ dữ liệu xác minh nguồn”.

Bình luận nêu căn cứ cùng tác động, không dùng nhận xét về năng lực hoặc động cơ người viết.

**4. Bản sửa chưa đồng bộ**

R04 văn bản đã sửa nhưng bảng và ca thử vẫn cho kết quả khác ở cùng điều kiện. Phát hiện chưa được giải quyết trọn chuỗi. Cần cập nhật các đối tượng liên quan, nhận diện phiên bản, rà ca 19.999.999 và đúng 20.000.000 đủ chứng từ, bảo đảm nguồn hiện hành không mâu thuẫn.

Không đóng chỉ vì một câu đã đổi hoặc có phản hồi “done”. Giữ liên kết để biết bản nào được dùng khi triển khai/kiểm tra tiếp.

**5. Phối hợp đúng câu hỏi**

Chủ quy trình hoặc người được giao quyền xác nhận chính sách làm rõ ngưỡng, chứng từ, ủy quyền; người dùng cung cấp trải nghiệm và ví dụ; chủ dữ liệu xác nhận nguồn/ý nghĩa/độ đầy đủ; nhóm hệ thống/thực hiện xem cơ chế cùng phụ thuộc; người kiểm tra rà tiêu chí và bằng chứng. Chức danh trong một tổ chức cụ thể cần được xác nhận quyền, không tự coi mọi vai trò có thể chấp thuận mọi nội dung.

BA giữ mạch, nguồn, câu hỏi mở và cập nhật nội dung theo quyết định. Người reviewer có thể kiến nghị nhưng không tự ban hành chính sách mới qua bình luận.

**6. Điều kiện kết thúc cùng bước sau**

Có thể kết thúc vòng khi các mâu thuẫn bắt buộc đã sửa và rà lại, nguồn/phiên bản rõ, các điểm chưa đủ có tác động cùng người xử lý và quyết định tiếp theo được xác định. R05–R07 hoặc lỗi kỹ thuật cụ thể chưa có đủ căn cứ phải ở trạng thái mở phù hợp, không ghi đáp án tùy ý để đóng.

Trước nghiệm thu hành vi, cần giải pháp trên bản/môi trường/kênh xác định, dữ liệu cùng kết quả thực tế theo bộ kiểm tra phù hợp. Trước kết luận phát hành, cần bằng chứng điều kiện sẵn sàng và quyết định theo cơ chế áp dụng. Sau sử dụng, tiếp tục đo chờ, sai cấp, lỗi đầu vào và tác động liên quan. Peer review giảm sai khác từ đặc tả, đồng thời phải giữ đúng giới hạn những gì nó đã kiểm tra.