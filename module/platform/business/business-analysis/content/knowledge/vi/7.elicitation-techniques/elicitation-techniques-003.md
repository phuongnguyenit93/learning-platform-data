# Quan sát công việc, shadowing và khảo sát tại nơi sử dụng

Người vận hành có thể mô tả quy trình bằng bốn bước, nhưng khi làm thật họ còn tìm hướng dẫn, hỏi đồng nghiệp, chuyển giữa nhiều màn hình, ghi chú ngoài hệ thống và xử lý ngoại lệ. Những thao tác này dễ bị bỏ qua trong phỏng vấn vì đã quá quen hoặc không được xem là một phần công việc.

Quan sát giúp BA tìm hiểu điều đang diễn ra trong bối cảnh sử dụng. Shadowing giúp theo một vai trò qua chuỗi công việc. Khảo sát tại nơi sử dụng kết hợp hành động thực tế với câu hỏi làm rõ. Các kỹ thuật này cung cấp bằng chứng mạnh về cách làm, nhưng vẫn có giới hạn: người được quan sát có thể đổi hành vi, khung thời gian có thể không đại diện và điều nhìn thấy chưa tự giải thích nguyên nhân.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Chọn quan sát, shadowing hoặc khảo sát tại nơi sử dụng theo câu hỏi phân tích.
- Chuẩn bị phạm vi, người tham gia, quyền, mẫu ghi và cách hạn chế gián đoạn.
- Tách hành động quan sát được, lời giải thích, giả thuyết và kết luận có căn cứ.
- Phát hiện thao tác ngoài luồng, điểm chuyển giao, ngoại lệ và nhu cầu chưa được diễn đạt.
- Đối chiếu ghi chép với nhật ký, quy tắc và các vai trò khác trước khi đề xuất thay đổi.

## 1. Ba cách tiếp cận gần nhau nhưng có trọng tâm khác

| Cách tiếp cận | Trọng tâm | Phù hợp khi | Giới hạn cần nhớ |
|---|---|---|---|
| Quan sát công việc | Nhìn hành động, công cụ, dữ liệu và tương tác trong phạm vi chọn trước. | Muốn biết một bước thực hiện thế nào hoặc một ngoại lệ xuất hiện ra sao. | Một đoạn quan sát có thể không cho thấy toàn bộ vòng đời. |
| Shadowing — theo công việc của một vai trò | Theo một người hoặc vai trò qua chuỗi nhiệm vụ, gián đoạn và chuyển giao. | Muốn hiểu sự kết hợp công việc, cách ưu tiên và phần việc ngoài mô tả chính thức. | Người được theo không đại diện cho mọi người; cần bảo vệ thông tin ngoài phạm vi. |
| Khảo sát tại nơi sử dụng | Kết hợp quan sát trong bối cảnh với hỏi ngắn để làm rõ hành động và ý nghĩa. | Muốn hiểu vì sao người dùng làm theo một cách, dựa vào căn cứ nào và cần gì ở thời điểm đó. | Câu hỏi có thể làm thay đổi mạch làm việc, thời gian và cách thực hiện. |

Các cách có thể kết hợp. Không cần tranh luận tên kỹ thuật nếu nhóm đã thống nhất điều sẽ quan sát, khi nào được hỏi và bằng chứng cần giữ.

Quan sát có thể tại chỗ hoặc từ xa qua phần chia sẻ được phép. Với môi trường từ xa, BA có thể thấy màn hình nhưng không thấy chứng từ giấy, cuộc trao đổi bên cạnh hoặc thiết bị khác. Cần ghi giới hạn đó thay vì xem những thứ không thấy là không tồn tại.

## 2. Chọn câu hỏi phân tích trước khi chọn thời gian quan sát

“Đến xem người dùng làm việc” quá rộng. Một mục tiêu cụ thể giúp chọn đúng người, thời điểm và mẫu ghi.

Ví dụ:

- Hiểu người tiếp nhận dựa vào đâu để xác định đủ chứng từ.
- Tìm phần nhập lại hoặc chuyển công cụ trong một giao dịch.
- Quan sát việc phân cấp ở đúng ngưỡng tiền.
- Hiểu cách người dùng xử lý khi hệ thống chưa cho kết quả rõ.
- Tìm điểm ghi nhận dữ liệu cho phép đo thời gian chờ.

Với mỗi mục tiêu, ghi:

```text
Đối tượng và phần công việc:
Câu hỏi cần trả lời:
Vai trò, thời điểm, loại giao dịch:
Hành động hoặc dấu hiệu cần ghi:
Nguồn đối chiếu sau quan sát:
Phần không quan sát được:
Điều kiện kết thúc hoặc chuyển cách thu thập:
```

Nếu muốn biết tỷ lệ sai trong một tháng, một buổi nhìn bốn phiếu không đủ đại diện. Quan sát có thể giúp hiểu cơ chế và chọn dữ liệu cần lấy; dữ liệu rộng hơn giúp đánh giá quy mô. Nếu muốn hiểu vì sao một bước khó dùng, chỉ có số liệu tổng cũng chưa chắc giải thích được.

### Chọn mẫu có chủ đích

Cân nhắc người thường xuyên và ít dùng, giao dịch thông thường và ngoại lệ, thời điểm cao điểm và bình thường khi liên quan. Không chỉ chọn người thành thạo nhất hoặc một buổi ít việc vì tiện lịch.

Mẫu được chọn để tìm cơ chế phải được mô tả đúng mục đích. Không suy từ một ngoại lệ được chọn có chủ đích thành “hầu hết giao dịch đều như vậy”. Nếu một loại việc hiếm không xuất hiện, có thể xem hồ sơ đã được phép hoặc trình diễn lại, nhưng phải ghi đó là tái hiện, khác với quan sát tự nhiên.

## 3. Chuẩn bị điều kiện quan sát

### 3.1. Thống nhất mục đích và cách làm

Giải thích cho người tham gia đang tìm hiểu quy trình và công cụ, không dùng một đoạn ngắn để đánh giá năng lực cá nhân. Nêu điều cần quan sát, cách ghi, người được tiếp cận và giới hạn sử dụng theo cơ chế áp dụng.

Thống nhất:

- Có được hỏi trong khi làm hay chờ điểm ngắt tự nhiên?
- Khi có việc khẩn, người quan sát sẽ dừng hoặc rời vị trí thế nào?
- Dữ liệu nào được xem, ghi hoặc chụp; dữ liệu nào phải che hoặc bỏ qua?
- Nếu dùng ghi âm, ghi hình hoặc công cụ từ xa, điều kiện sử dụng đã được đáp ứng chưa?
- Người tham gia có thể nói rõ phần không thể chia sẻ hoặc cần chuyển nguồn khác bằng cách nào?

Không quan sát bí mật hoặc hứa giữ bí mật vượt khả năng. Tên, số tài khoản, hồ sơ khách hàng và nội dung riêng không cần thiết cho mục đích thì không nên được sao chép vào ghi chú.

### 3.2. Tránh làm cản trở công việc

Chọn vị trí không che màn hình hoặc cản thao tác. Với chia sẻ từ xa, ưu tiên phần cửa sổ cần xem, tắt hoặc tránh thông báo ngoài phạm vi theo cách được phép. Kiểm tra công cụ trước để không mất thời gian người vận hành.

Không tự thao tác trên giao dịch thật để “xem điều gì xảy ra”. Nếu cần thử tình huống có rủi ro, chuyển sang môi trường và dữ liệu phù hợp, được phân công. Đánh dấu kết quả thử khác với hành vi quan sát trong vận hành.

Nếu một tình huống cần can thiệp theo quy trình của đơn vị, ưu tiên cơ chế đó và ghi việc quan sát đã bị thay đổi. Không để nhu cầu giữ “mẫu tự nhiên” cản trở xử lý cần thiết.

## 4. Ghi hành động trước, giải thích sau

Mẫu ghi có thể dùng các cột:

| Trường | Nội dung |
|---|---|
| Thời điểm hoặc khoảng | Mốc quan sát, múi giờ nếu cần liên kết dữ liệu. |
| Mã giao dịch/tình huống | Định danh phù hợp, giảm thông tin nhận diện không cần. |
| Hành động quan sát | Người dùng mở, kiểm tra, nhập, hỏi, chuyển hoặc dừng ở đâu. |
| Dữ liệu/công cụ liên quan | Trường, trạng thái, chứng từ hoặc nguồn được dùng. |
| Tương tác và chuyển giao | Ai trao đổi với ai, nội dung có ý nghĩa gì với bước tiếp theo. |
| Lời giải thích | Điều người tham gia nói, tách khỏi hành động nhìn thấy. |
| Giả thuyết/câu hỏi | Cách giải thích BA cần kiểm chứng. |
| Nguồn đối chiếu | Nhật ký, chính sách, bản giải pháp hoặc vai trò khác cần hỏi. |

### Ví dụ phân biệt bốn lớp

| Cách ghi | Loại thông tin | Đánh giá |
|---|---|---|
| “09:06, màn hình hiển thị phiếu P02 được phân trưởng bộ phận.” | Quan sát. | Cần liên kết dữ liệu phiếu và bản hệ thống để đối chiếu. |
| “Người tiếp nhận nói đang dùng hướng dẫn ghi ‘trên 20 triệu’.” | Lời kể. | Cần xem đúng hướng dẫn, phiên bản và phạm vi. |
| “Có thể điều kiện so sánh không bao gồm đúng ngưỡng.” | Giả thuyết. | Cần kiểm tra cấu hình hoặc ca thử đúng bản. |
| “P02 đủ điều kiện, đúng 20 triệu nhưng phân sai cấp theo quy tắc đã xác nhận.” | Kết luận trong phạm vi. | Có căn cứ nếu số tiền, chứng từ, thời điểm và quy tắc đều đã được đối chiếu. |

Không ghi “người tiếp nhận bất cẩn” từ một thao tác. Đó là nhận định về cá nhân, chưa giải thích cơ chế hoặc điều kiện. Có thể giao diện, hướng dẫn, dữ liệu hay cách phân công cần được kiểm tra.

### Đo thời gian có giới hạn

Đồng hồ quan sát giúp ước lượng khoảng trong buổi, nhưng cần biết thời gian nào bị ảnh hưởng bởi việc hỏi hoặc có đoạn không nhìn thấy. Không gọi toàn bộ thời gian mở một màn hình là thời gian làm việc tích cực nếu người dùng đang chờ hoặc làm việc khác.

Khi cần chỉ số vận hành, đối chiếu sự kiện có ý nghĩa và chất lượng nguồn. Ghi mốc từ nhiều đồng hồ khác nhau mà không kiểm tra múi giờ hoặc đồng bộ có thể gây chênh lệch giả.

## 5. Hỏi ở điểm phù hợp để hiểu ý nghĩa

Những câu ngắn có thể dùng khi không cản việc:

- “Anh/chị vừa dựa vào thông tin nào để đi tiếp?”
- “Dấu hiệu nào cho biết phiếu này đủ chứng từ?”
- “Ở đây anh/chị đang chờ kết quả gì?”
- “Ghi chú ngoài hệ thống này dùng cho bước tiếp theo nào?”
- “Nếu không có câu trả lời từ người vừa hỏi, anh/chị sẽ xử lý thế nào?”
- “Có lần nào cách làm này khác đi không?”

Nếu cần hỏi dài, ghi dấu rồi trao đổi ở điểm ngắt. Không buộc người vận hành vừa xử lý giao dịch khó vừa giải thích liên tục. Khi lời giải thích làm họ đổi thao tác, ghi điều kiện đó.

### Không hỏi theo lời giải có sẵn

Thay vì “anh/chị phải hỏi vì hướng dẫn thiếu, đúng không?”, hỏi “điều gì chưa rõ ở bước vừa rồi?” và “nguồn nào anh/chị đã dùng?”. Câu trả lời có thể chỉ ra hướng dẫn, quyền truy cập, danh mục, loại phiếu mới hoặc điều BA chưa nghĩ đến.

Quan sát một thao tác ngoài luồng không có nghĩa nó luôn sai. Một ghi chú tạm có thể hỗ trợ công việc, cũng có thể làm mất kiểm soát. Cần hiểu mục đích, nguồn và hệ quả trước khi đề xuất loại bỏ hoặc số hóa.

## 6. Tổng hợp sau buổi: từ ghi chép đến câu hỏi có căn cứ

Ngay sau quan sát, làm rõ ghi chú khi còn nhớ bối cảnh, giữ nguồn và không thêm lời kể chưa có. Sau đó:

1. Sắp hành động theo giao dịch hoặc phần công việc.
2. Tách hành vi bình thường, ngoại lệ, việc ngoài hệ thống và khoảng không quan sát được.
3. Đối chiếu quy tắc, hướng dẫn, nhật ký hoặc người có trách nhiệm.
4. Phản ánh lại điểm quan trọng để người tham gia sửa cách hiểu.
5. Ghi phát hiện, giả thuyết, giới hạn và bước kiểm chứng tiếp theo.
6. Chuyển nội dung đã có căn cứ thành mô hình, yêu cầu hoặc câu hỏi ưu tiên phù hợp.

Một lần giải thích không phải quyết định thay chính sách. Người tham gia xác nhận “đúng là tôi đã làm như vậy” không có nghĩa hành vi đó phù hợp quy tắc. Cần phân biệt hiện trạng với kỳ vọng.

### Nhận diện tác động của việc được quan sát

Người tham gia có thể cẩn thận hơn, giải thích nhiều hơn hoặc chọn giao dịch đơn giản. BA cũng có thể chỉ thấy phần đang được trình diễn. Giảm ảnh hưởng bằng cách nêu mục đích rõ, hạn chế can thiệp, chọn nhiều điều kiện phù hợp và đối chiếu nguồn khác.

Không có cách loại bỏ hoàn toàn ảnh hưởng này trong mọi trường hợp. Báo cáo cần nói phạm vi, thời gian, cách chọn mẫu, mức can thiệp và dữ liệu còn thiếu. Một ghi chú trung thực về giới hạn tốt hơn kết luận rộng không có căn cứ.

## 7. Tình huống: quan sát luồng duyệt phiếu

### 7.1. Quy tắc giả lập

Số tiền tính bằng đồng Việt Nam:

1. Trước tiên kiểm tra số tiền phải là **số nguyên dương**.
2. Nếu hợp lệ nhưng thiếu chứng từ, trả lại bổ sung **trước khi chọn cấp duyệt**.
3. Phiếu hợp lệ, đủ chứng từ **dưới 20.000.000 đồng** do trưởng bộ phận duyệt.
4. Phiếu hợp lệ, đủ chứng từ **từ 20.000.000 đồng** do giám đốc duyệt.
5. Đo thời gian chờ và tỷ lệ sai cấp.

Không tự làm tròn phần lẻ để được tiếp nhận. Phiếu 25 triệu thiếu chứng từ chưa được phân giám đốc. Phiếu đúng 20 triệu đủ chứng từ thuộc giám đốc. Phân công duyệt chưa có nghĩa chấp thuận khoản chi.

### 7.2. Điều nên quan sát

- Người tiếp nhận kiểm tra số tiền, chứng từ và phân cấp theo thứ tự nào?
- Họ dựa vào nguồn hoặc dấu hiệu gì, có phải hỏi thêm không?
- Hệ thống có tạo phân công trước khi điều kiện đầu vào được đáp ứng không?
- Người dùng phải nhập lại, chuyển cửa sổ hoặc giữ ghi chú gì?
- Lần phân đầu và thời điểm bắt đầu xem xét được ghi bằng sự kiện nào?
- Khi có sai lệch, ai phát hiện và ai tiếp tục xử lý?

Không thể nhìn một màn hình rồi biết mọi kiểm tra chạy phía sau. Cần nói rõ hành động nhìn thấy, kết quả được ghi nhận và nội dung phải đối chiếu với nhật ký hoặc nhóm hệ thống.

### 7.3. Phép đo cần đúng phạm vi

```text
Thời gian chờ = Bắt đầu xem xét − Được giao vào hàng đợi duyệt

Tỷ lệ sai cấp (%) =
  Số phiếu đủ điều kiện được phân lần đầu sai cấp
  / Tổng số phiếu đủ điều kiện đã được phân cấp lần đầu
  × 100
```

Đủ điều kiện nghĩa là số tiền nguyên dương và đủ chứng từ. Mỗi phiếu tính theo lần phân đầu, sửa lại không xóa sai trước đó. Mẫu số bằng 0 thì tỷ lệ chưa xác định; phiếu chưa đủ điều kiện lọt vào hàng duyệt báo riêng.

Với phiếu chưa bắt đầu xem xét, báo số lượng và tuổi hàng chờ tại thời điểm chốt, không gán chờ bằng 0. Phiếu đã bắt đầu nhưng thiếu mốc là khoảng trống dữ liệu khác. Mốc có quyết định còn gồm thời gian xử lý, không thay cho bắt đầu xem xét.

Thời gian chuẩn bị hoặc bổ sung nằm ngoài phép đo hàng đợi đã chọn. Nếu muốn đánh giá toàn bộ công sức người đề nghị, cần quan sát và thu thập thêm phần đó; không lấy hàng đợi ngắn làm bằng chứng tổng trải nghiệm đã tốt hơn.

## 8. Bài thực hành: ghi điều nhìn thấy, chưa đoán điều chưa biết

### Đề bài và dữ liệu giả lập

BA quan sát một người tiếp nhận và xem phần công việc của cấp duyệt được cho phép trong ngày D1. Dữ liệu đã được giả lập, không có danh tính người. Mọi mốc cùng ngày, cùng múi giờ. Các phiếu độc lập, mỗi phiếu một lần phân cấp đầu trong mẫu.

Dữ liệu tại thời điểm tiếp nhận:

| Mã | Số tiền (đồng) | Chứng từ |
|---|---:|---|
| P01 | 25.000.000 | Thiếu |
| P02 | 20.000.000 | Đủ |
| P03 | 0 | Đủ |
| P04 | 19.999.999 | Đủ |

Ghi chép quan sát đã xác minh ngữ cảnh:

| Thời điểm | Hành động hoặc phát biểu |
|---|---|
| 09:00 | Với P01, người tiếp nhận kiểm tra số tiền, xác định giá trị nguyên dương. |
| 09:01 | Màn hình P01 xuất hiện phân công đến giám đốc. |
| 09:03 | Người tiếp nhận mới kiểm tra và phát hiện thiếu chứng từ, yêu cầu người đề nghị bổ sung. |
| 09:05 | Với P02, đã kiểm tra số tiền và chứng từ đủ trước phân cấp. |
| 09:06 | P02 được phân trưởng bộ phận. |
| 09:08 | Với P03, người tiếp nhận kiểm tra chứng từ trước. |
| 09:09 | Sau đó kiểm tra số tiền 0, hệ thống báo không hợp lệ, không tạo phân công. |
| 09:12 | Sau kiểm tra đầu vào, P04 được phân trưởng bộ phận. |
| 09:18 | Cấp được phân bắt đầu xem xét P02. |
| 09:20 | Cấp được phân bắt đầu xem xét P04. |
| Sau 09:20 | Người tiếp nhận nói: “Tôi đang xem hướng dẫn ghi trên 20 triệu đến giám đốc.” BA chưa kiểm tra tài liệu hoặc cấu hình. |

Nhật ký được đối chiếu và xác nhận ý nghĩa sự kiện:

| Phiếu | Giao vào hàng đợi lần đầu | Bắt đầu xem xét | Cấp phân đầu |
|---|---|---|---|
| P02 | 09:06 | 09:18 | Trưởng bộ phận |
| P04 | 09:12 | 09:20 | Trưởng bộ phận |

Không có dữ liệu nguyên nhân chờ, tải công việc, số phiếu khác hoặc lượt chuyển lại sau phân sai trong bài. Phiếu P01 chưa đủ điều kiện nên không nằm trong nhóm tính hai chỉ số chính; P03 không có phân công. Quy tắc mục 7 là căn cứ đã được xác nhận.

Thực hiện:

1. Tách các quan sát đúng/sai quy tắc, lời kể và giả thuyết cần kiểm tra.
2. Xác định hành vi đúng của P01–P04; phân biệt lỗi kiểm soát đầu vào, lỗi phân cấp và lỗi trình tự kiểm tra.
3. Tính thời gian chờ và tỷ lệ sai cấp trên nhóm đủ điều kiện trong mẫu.
4. Viết ba câu hỏi ngắn phù hợp để trao đổi với người tiếp nhận ở điểm ngắt, cùng hai nguồn cần đối chiếu sau buổi.
5. Sửa các kết luận sau cho có căn cứ: “người tiếp nhận bất cẩn”, “mọi chậm trễ do phân sai”, “toàn bộ hoạt động có tỷ lệ sai cấp 50%”.
6. Đề xuất cách khảo sát tiếp và dữ liệu cần giữ, bảo vệ thông tin cùng giới hạn mẫu.

Hãy tự làm trước khi đọc phần đối chiếu.

### Tự đối chiếu

**1. Phân loại phát hiện**

P01 được phân trước kiểm tra chứng từ, dù thiếu chứng từ, là sai lệch có bằng chứng trong mẫu. P02 đủ điều kiện đúng 20 triệu nhưng đến trưởng bộ phận, sai so với ngưỡng đã xác nhận. P03 cuối cùng bị chặn đúng vì số tiền 0, nhưng thứ tự quan sát là chứng từ trước số tiền, không đúng thứ tự quy định. P04 được phân đúng trong dữ kiện.

Câu về hướng dẫn là lời kể. Giả thuyết “nguồn hướng dẫn hoặc điều kiện so sánh có thể không bao gồm đúng 20 triệu” cần xem tài liệu đúng phiên bản, nguồn xác nhận và cấu hình/hành vi. Chưa được kết luận nguyên nhân chính xác từ lời kể đó.

**2. Hành vi đúng và loại sai lệch**

| Phiếu | Hành vi đúng | Loại vấn đề quan sát |
|---|---|---|
| P01 | Sau kiểm tra tiền hợp lệ, phát hiện thiếu chứng từ thì trả bổ sung trước chọn cấp. | Lỗi kiểm soát đầu vào và thứ tự chứng từ/phân cấp. Không gọi là phân đúng chỉ vì số tiền thuộc giám đốc. |
| P02 | Chuyển giám đốc. | Phân sai cấp trên phiếu đủ điều kiện. |
| P03 | Kiểm tra tiền trước, báo 0 không hợp lệ, chưa phân cấp. | Kết quả chặn đúng nhưng trình tự quan sát chưa đúng. |
| P04 | Chuyển trưởng bộ phận. | Phù hợp điều kiện đã cho trong mẫu. |

Các loại không nhất thiết loại trừ nhau. Cần ghi đủ để chọn hành động, không gộp mọi sai lệch vào một tỷ lệ duy nhất.

**3. Chỉ số trong mẫu**

```text
P02: 09:18 − 09:06 = 12 phút
P04: 09:20 − 09:12 = 8 phút
Thời gian chờ trung bình = (12 + 8) / 2 = 10 phút

Hai phiếu đủ điều kiện được phân lần đầu: P02, P04
Một phiếu sai cấp: P02
Tỷ lệ sai cấp trong nhóm = 1 / 2 × 100 = 50%
```

Không chia cho bốn vì P01 thiếu chứng từ, P03 không hợp lệ và không được phân công. Báo riêng P01 lọt vào hàng duyệt và thứ tự kiểm tra P03. Dữ liệu chờ của P02 vẫn là thời gian chờ thực tế ở cấp đã được phân; không tự loại phiếu vì nó sai cấp.

**4. Câu hỏi và nguồn tiếp theo**

Có thể hỏi: “Ở P01, điều gì làm phân công xuất hiện trước khi kiểm tra chứng từ?”; “Anh/chị có thể chỉ nguồn hướng dẫn đã dùng cho P02 không?”; “Ở P03, thứ tự vừa làm là cách thường dùng hay có điều kiện nào khác?”. Tránh gắn sẵn động cơ hoặc kết luận câu trả lời.

Đối chiếu chính sách/hướng dẫn cùng chủ quy trình để kiểm tra nguồn và phiên bản; đối chiếu cấu hình, nhật ký cùng nhóm phụ trách hệ thống để hiểu cơ chế. Nếu muốn tìm nguyên nhân chờ, cần dữ liệu và người duyệt về tải, lịch, cách ưu tiên cùng lượt chuyển, không chỉ lời người tiếp nhận.

**5. Sửa kết luận**

- Thay “người tiếp nhận bất cẩn” bằng mô tả thứ tự và kết quả cụ thể, nêu nguồn cần kiểm tra về hướng dẫn, giao diện hoặc cơ chế thực thi.
- Thay “mọi chậm trễ do phân sai” bằng “P02 sai cấp và có 12 phút chờ trong mẫu; chưa có bằng chứng phân tách nguyên nhân của khoảng chờ. P04 đúng cấp vẫn có tám phút chờ”. Không có mức mục tiêu trong đề để tự gọi mọi khoảng chờ là vi phạm.
- Thay “toàn bộ hoạt động có tỷ lệ sai cấp 50%” bằng “trong hai phiếu đủ điều kiện được phân đầu của mẫu quan sát, một phiếu sai cấp, tương ứng 50%; chưa có mẫu đại diện cho toàn bộ hoạt động”.

**6. Khảo sát tiếp**

Chọn thêm người và điều kiện phù hợp, có nhóm ít dùng, thời điểm tải khác và loại phiếu liên quan. Kiểm tra thêm số tiền âm, phần lẻ, thiếu chứng từ, sát dưới/đúng/trên ngưỡng trên đúng bản giải pháp bằng môi trường được phép. Dùng dữ liệu rộng hơn để ước lượng tần suất, giữ cách đếm nhất quán và theo dõi phiếu còn chờ.

Lưu ghi chép, phạm vi, nguồn đối chiếu và phiên bản đủ để giải thích phát hiện; không sao chép hồ sơ ngoài mục đích. Phản hồi phát hiện cho người liên quan bằng ngôn ngữ trung lập, giao người kiểm chứng phần còn mở và giữ khác biệt giữa hiện trạng với quy tắc. Quan sát tốt giúp BA phát hiện điều cần hiểu sâu hơn, đồng thời giới hạn kết luận đúng với những gì thực sự đã được thấy và đối chiếu.