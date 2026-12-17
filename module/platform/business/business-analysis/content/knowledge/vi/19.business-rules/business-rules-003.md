# Phân loại ràng buộc, suy diễn, tính toán và điều kiện cho phép

Một người hỏi BA: “Phiếu 20 triệu đồng đã có tệp đính kèm, vậy hệ thống có được tự duyệt không?” Câu hỏi này trộn nhiều tầng logic. Số tiền có đúng miền giá trị không? Tệp đó có được xác nhận là đủ chứng từ không? Cấp nào có thẩm quyền? Người đang thao tác có quyền gì? Việc xác định cấp có đồng nghĩa đã có quyết định chấp thuận hay chưa?

Phân loại quy tắc giúp tách những câu hỏi đó. Một quy tắc có thể giới hạn điều được chấp nhận, tạo ra một kết luận, tính một giá trị hoặc xác định điều kiện để một hành động được phép xảy ra. Nếu trộn các vai trò này, yêu cầu dễ bị hiểu sai dù từng câu có vẻ hợp lý.

Bài học sử dụng quy trình phiếu làm ví dụ chính và tình huống hoàn tiền làm ví dụ tính toán. Các quy tắc được cung cấp được giữ nguyên; định nghĩa trung gian, cách ghi hồ sơ quy tắc, công thức đo và cơ chế nhận diện yêu cầu được đề xuất để thực hành và cần xác nhận trước khi dùng thực tế.

## 1. Kết quả cần đạt

Sau bài học, bạn có thể:

- Phân loại một phát biểu theo tác dụng nghiệp vụ thay vì dựa riêng vào từ “nếu”, “phải” hoặc “được”.
- Viết riêng ràng buộc, kết luận suy diễn, công thức và điều kiện cho phép trong một yêu cầu đang trộn nhiều ý.
- Phân biệt điều kiện cần với điều kiện đủ, quyền thực hiện với kết quả hành động.
- Nhận diện dữ liệu thiếu, kết quả chưa xác định, quy tắc chồng lấn và chỗ chưa có nguồn chính sách.
- Liên kết bốn nhóm quy tắc thành logic nhất quán và tạo ca kiểm chứng cho từng nhóm.

## 2. Bốn nhóm phục vụ phân tích

IIBA mô tả quy tắc nghiệp vụ là chỉ dẫn cụ thể, có thể áp dụng và kiểm chứng, dùng để định hướng hành vi, phán đoán hoặc quyết định. Điểm thiết yếu khi ghi nhận là người nghiệp vụ có thể hiểu và đối chiếu được điều quy tắc yêu cầu. [IIBA — BABOK Guide Glossary, business rule](https://www.iiba.org/career-resources/a-business-analysis-professionals-foundation-for-success/babok/glossary/).

Bài này dùng bốn nhóm sau như **cách phân loại theo mục đích phân tích**:

| Nhóm | Câu hỏi chính | Kết quả khi áp dụng | Ví dụ ngắn |
|---|---|---|---|
| Ràng buộc | Điều gì phải đúng, không được xảy ra hoặc phải được giữ? | Đáp ứng/vi phạm điều kiện đã quy định; có thể chưa đủ dữ kiện để đánh giá | Tiền của phiếu phải là số nguyên dương |
| Suy diễn | Từ các sự kiện đã biết, kết luận nào được xác lập? | Một sự kiện, nhãn, trạng thái hoặc phân loại suy ra | Phiếu đủ điều kiện, tiền từ 20 triệu có cấp mục tiêu là giám đốc |
| Tính toán | Giá trị được xác định bằng công thức nào? | Một số/đại lượng có đơn vị, phạm vi và quy tắc tính | Tổng tiền đã hoàn từ các khoản hoàn tất duy nhất |
| Điều kiện cho phép | Ai/hệ thống nào được làm hành động gì, khi nào, trong phạm vi nào? | Được phép, không được phép hoặc chưa đủ căn cứ xác định quyền | Chưa được chọn cấp khi phiếu thiếu chứng từ |

Đây không phải khẳng định mọi chuẩn đều chia đúng bốn loại loại trừ nhau. SBVR của OMG phân biệt quy tắc hành vi, nêu nghĩa vụ/cấm đoán, với quy tắc định nghĩa, làm rõ điều nhất thiết đúng trong khái niệm và có thể dùng để suy diễn. Bốn nhóm trong bài giúp chia nhỏ công việc đặc tả; không phải bản thay thế toàn bộ hệ phân loại SBVR. [OMG — SBVR 1.5, mục 8.3](https://www.omg.org/spec/SBVR/1.5/PDF).

Ví dụ “không được chọn cấp khi chứng từ chưa đủ” vừa thể hiện một ràng buộc hành vi, vừa mô tả điều kiện ngăn hành động. Có thể chọn một nhãn chính theo mục đích sử dụng và liên kết nhãn phụ. Điều quan trọng hơn việc tranh luận nhãn là không đánh mất ý nghĩa, phạm vi hoặc nguồn quy tắc.

### 2.1. Phân loại theo đầu ra và lực của phát biểu

Cùng dạng “nếu A thì B” nhưng B có thể là:

- “phiếu thuộc nhóm cần giám đốc”: kết luận phân loại.
- “tổng phí bằng 100.000 đồng”: giá trị tính theo công thức, nếu có công thức và phạm vi tương ứng.
- “không được chuyển phiếu”: hạn chế hành động.
- “phải trả bổ sung”: nghĩa vụ hành vi.

Không thể phân loại chỉ vì phát biểu có “nếu–thì”. Tương tự, từ “được” có thể mang nghĩa quyền (“được sửa phiếu”) hoặc chỉ mô tả kết quả (“giá trị được tính bằng…”). BA cần xác định ý định nghiệp vụ.

### 2.2. Tách quy tắc khỏi sự kiện và cách thực thi

| Loại phát biểu | Ví dụ | Cách xử lý |
|---|---|---|
| Sự kiện cụ thể | Phiếu P-01 có số tiền 20.000.000 đồng | Dữ liệu dùng để áp dụng quy tắc, không phải quy tắc chung |
| Quy tắc | Phiếu đủ điều kiện từ 20 triệu đồng thuộc cấp giám đốc | Ghi phạm vi, nguồn và điều kiện |
| Hoạt động quy trình | Người tiếp nhận kiểm tra chứng từ | Mô tả ai làm gì trong luồng; cần quy tắc cho kết quả kiểm tra |
| Yêu cầu giải pháp | Hệ thống hiển thị lý do trả bổ sung | Liên kết tới quy tắc nghiệp vụ mà chức năng phục vụ |
| Chi tiết thực thi | Dùng một hàm hoặc một ràng buộc cơ sở dữ liệu | Giải pháp kỹ thuật, cần chứng minh thực thi đúng quy tắc |

Business Rules Manifesto nhấn mạnh quy tắc có thể áp dụng xuyên qua quy trình và cần được phân biệt với cơ chế thực thi. Trong bài, điều này giúp ghi một nguồn logic nghiệp vụ dùng chung cho nhiều cách tiếp nhận, thay vì để mỗi màn hình tự tạo một cách hiểu. [Business Rules Group — Business Rules Manifesto, Điều 2 và 4](https://www.businessrulesgroup.org/brmanifesto.htm).

Tách biệt không có nghĩa bỏ yêu cầu thứ tự đã được nghiệp vụ đưa ra. Nếu tiền phải được kiểm tra trước và thiếu chứng từ phải trả bổ sung trước chọn cấp, cần giữ các điều kiện tiên quyết đó rồi liên kết tới mô hình quy trình thể hiện thứ tự thực hiện.

## 3. Ràng buộc: giới hạn điều được chấp nhận

### 3.1. Ý nghĩa và cách viết

Ràng buộc cho biết điều kiện bắt buộc đối với dữ liệu, quan hệ, trạng thái hoặc hành vi trong phạm vi. Ví dụ:

> Số tiền của phiếu phải là số nguyên dương, theo đơn vị đồng.

Phát biểu này không chỉ yêu cầu “lớn hơn 0”; nó còn yêu cầu không có phần lẻ. Các giá trị 0, âm và 1.000,5 đồng không đáp ứng. Giá trị 1 đồng đáp ứng điều kiện tiền, nhưng chưa đủ để kết luận phiếu đủ chứng từ hoặc được chọn cấp.

Mẫu ghi ràng buộc:

```text
Mã:
Đối tượng/phạm vi áp dụng:
Điều bắt buộc hoặc điều bị cấm:
Thuật ngữ/đơn vị/ranh giới:
Nguồn và hiệu lực:
Dữ liệu cần để đánh giá:
Hành vi khi không đáp ứng hoặc chưa đánh giá được:
Ca thỏa, ca vi phạm, ca ranh giới, ca thiếu dữ kiện:
```

Hành vi khi vi phạm có thể cần một quy tắc hoặc yêu cầu riêng. “Tiền phải nguyên dương” chưa tự quy định câu chữ thông báo, nút nào bị khóa hoặc người gửi có được lưu bản nháp không. Không nên ngầm tạo những chính sách đó từ một điều kiện dữ liệu.

### 3.2. Ràng buộc về dữ liệu, quan hệ và hành vi

| Dạng | Ví dụ trong tình huống | Điều cần giữ |
|---|---|---|
| Miền giá trị | Tiền phải nguyên dương | Số dương có phần lẻ vẫn không hợp lệ |
| Điều kiện chuyển bước | Chưa qua kiểm tra tiền thì chưa xét chứng từ/chọn cấp | Không dùng chứng từ để hợp thức hóa tiền sai |
| Nghĩa vụ xử lý | Tiền hợp lệ nhưng thiếu chứng từ phải trả bổ sung trước chọn cấp | Không chỉ gắn cờ thiếu rồi vẫn định tuyến |
| Ranh giới thẩm quyền | Phiếu đủ điều kiện từ 20 triệu phải chọn giám đốc | Đúng 20 triệu không thuộc cấp trưởng bộ phận |
| Bảo toàn tác động, nếu đã được chốt | Bản gửi lại cùng yêu cầu không tạo thêm tác động | Phải có định nghĩa cùng yêu cầu; không gộp mọi dữ liệu giống nhau |

Dòng cuối là cách cụ thể hóa đề xuất cho tình huống gửi trùng, không phải một chính sách nhận diện đầy đủ đã được cung cấp. Cần phân biệt bản truyền lại với một yêu cầu nghiệp vụ độc lập.

### 3.3. Giá trị thiếu khác giá trị vi phạm đã biết

Nếu chưa có số tiền hoặc chuỗi nhập chưa diễn giải được, chưa có căn cứ khẳng định tiền là số nguyên dương. Không tự đổi trống thành 0 để giải thích đó là dữ kiện người gửi đã nhập; cũng không tự coi là hợp lệ.

Cách tiếp nhận dấu phân cách, khoảng trắng hoặc chuỗi “20 triệu” là nội dung cần làm rõ. Không tự làm tròn số lẻ hoặc đoán giá trị nếu có thể ảnh hưởng cấp duyệt. Một giao diện có thể hỗ trợ chuẩn hóa, nhưng phải giữ ý nghĩa giá trị và có quy tắc được xác nhận.

Tương tự, “chưa xác định đủ chứng từ” không đồng nghĩa “đã xác nhận thiếu một tài liệu cụ thể”, dù cả hai đều chưa tạo căn cứ chọn cấp. Cần giữ lý do khác nhau để người dùng và người vận hành biết phải làm gì tiếp theo.

### 3.4. Kiểm chứng ràng buộc

Với số tiền, dùng ít nhất ca 0, âm, phần lẻ, giá trị nguyên dương nhỏ và giá trị quanh ngưỡng. Với thứ tự, chỉ xem kết quả cuối chưa đủ: phiếu thiếu chứng từ có thể cuối cùng được trả bổ sung nhưng trước đó đã bị chọn cấp. Cần bằng chứng cho hành vi chưa được phép xảy ra trước điểm kiểm tra.

Không coi mọi chặn là đúng. Nếu phiếu 1 đồng hợp lệ về tiền bị chặn chỉ vì một giới hạn tối thiểu chưa có nguồn, hệ thống đã thêm chính sách ngoài dữ kiện. Ràng buộc cần vừa ngăn điều bị cấm vừa không tạo điều cấm mới không có cơ sở.

## 4. Suy diễn: tạo kết luận từ điều kiện đã xác định

### 4.1. Kết luận không phải hành động

Một quy tắc suy diễn đưa ra kết luận dựa trên sự kiện và quy tắc đang có hiệu lực. Ví dụ cách diễn đạt trung gian **đề xuất để đặc tả**:

> Trong phạm vi chọn cấp của bài, “phiếu đủ điều kiện chọn cấp” là phiếu có tiền đã kiểm tra là nguyên dương và chứng từ đã được xác nhận đầy đủ trên phiên bản đang xét.

Định nghĩa này đặt tên ngắn cho một điều kiện đã được tình huống yêu cầu. Nó không định nghĩa “phiếu được duyệt”, không chứng minh người hiện tại có quyền duyệt và không bao gồm những quy tắc khác chưa được cung cấp.

Từ đó có thể viết hai quy tắc suy ra cấp mục tiêu:

```text
SD-01: Nếu phiếu đủ điều kiện chọn cấp và tiền < 20.000.000 đồng,
       cấp mục tiêu là trưởng bộ phận.

SD-02: Nếu phiếu đủ điều kiện chọn cấp và tiền ≥ 20.000.000 đồng,
       cấp mục tiêu là giám đốc.
```

Kết luận là cấp mục tiêu. Quy tắc gốc còn yêu cầu việc định tuyến/duyệt phải theo cấp tương ứng; khi tách thành mô hình, cần liên kết quy tắc hành vi đó với kết luận. Không được tạo một nhãn đúng nhưng vẫn cho luồng chuyển sai cấp.

### 4.2. Đầu vào và kết luận phải có phạm vi

Mẫu suy diễn:

```text
Mã và mục đích:
Sự kiện đầu vào + nguồn + phiên bản/thời điểm:
Điều kiện đủ để suy ra:
Kết luận, ý nghĩa và phạm vi sử dụng:
Trường hợp không suy ra được/chưa rõ/xung đột:
Quy tắc liên quan và điều kiện hiệu lực:
Ca đầu vào → kết luận mong đợi:
```

Nếu tiền đổi từ 19 triệu lên 21 triệu, kết luận cấp từ phiên bản cũ có thể không còn dùng được cho phiên bản mới. Cần quy tắc tái đánh giá và xử lý phiếu đang đi dở do bên nghiệp vụ xác nhận. Không âm thầm sửa lịch sử để trông như ngay từ đầu đã chọn cấp đúng.

### 4.3. Không đảo chiều suy luận khi chưa được quy định

“Nếu A thì B” không mặc nhiên có nghĩa “nếu B thì A”. Ví dụ “phiếu đủ điều kiện và tiền từ 20 triệu thì cấp mục tiêu giám đốc” không cho phép kết luận chỉ từ nhãn giám đốc rằng tiền đã hợp lệ và chứng từ đủ. Nhãn có thể được nhập sai, dữ liệu đã đổi hoặc kết quả thuộc phiên bản khác.

Nếu nghiệp vụ muốn định nghĩa đầy đủ bằng “khi và chỉ khi”, phải xác nhận đó là mô tả đầy đủ trong phạm vi. Không thêm hai chiều chỉ vì muốn dễ lập trình.

### 4.4. Chưa suy ra được khác suy ra phủ định

Không thấy kết quả xác nhận chứng từ không có nghĩa đã chứng minh đủ hoặc thiếu. Chưa biết tiền cũng không cho phép kết luận cấp trưởng bộ phận theo một nhánh “còn lại”. Chỉ áp dụng nhánh “từ 20 triệu” sau khi miền đầu vào và điều kiện đủ đã được bảo đảm.

Một bảng phân loại cần thể hiện trường hợp chưa đủ đầu vào. Không dùng nhãn “khác” làm nơi gom tiền sai, chứng từ chưa rõ và phiếu hợp lệ từ 20 triệu; chúng có hành vi khác nhau.

### 4.5. Kiểm chứng suy diễn

Đối chiếu ít nhất:

- Điều kiện có đủ để đi đến kết luận không?
- Có trường hợp thỏa hai kết luận trái nhau không? Ví dụ dùng ≤ 20 triệu cho cấp đầu và ≥ 20 triệu cho cấp sau làm đúng ngưỡng bị chồng lấn.
- Có khoảng bị bỏ trống không? Ví dụ dùng < 20 triệu và > 20 triệu làm đúng 20 triệu không có kết luận.
- Có đầu vào không hợp lệ bị dùng để suy ra không?
- Kết luận có đúng phiên bản, phạm vi và nguồn không?

SD-01 dùng < và SD-02 dùng ≥ nên bao phủ không chồng lấn trên miền tiền nguyên dương, với chứng từ đủ. Tính đầy đủ đó chỉ nói về quyết định cấp trong bài; nó không tự hoàn thiện chính sách phân công cá nhân, ủy quyền hoặc chấp thuận.

## 5. Tính toán: xác định giá trị theo công thức có nghĩa

### 5.1. Công thức phải kèm định nghĩa tập dữ liệu

Một quy tắc tính toán xác định giá trị từ đầu vào bằng phép toán, hàm hoặc cách tổng hợp đã được thống nhất. Viết “tổng hoàn bằng tổng các khoản hoàn” chưa đủ nếu không rõ khoản nào được tính, thời điểm nào và xử lý gửi trùng ra sao.

Mẫu đặc tả:

```text
Mã và tên đại lượng:
Ý nghĩa nghiệp vụ:
Đầu vào, nguồn và điều kiện hợp lệ:
Công thức:
Tập bản ghi được tính và thời điểm chốt:
Đơn vị, độ chính xác, quy tắc làm tròn nếu cần:
Xử lý thiếu dữ liệu, mẫu số 0, bản trùng và xung đột:
Phạm vi sử dụng; điều không được suy ra từ giá trị:
Ví dụ đầu vào → kết quả:
```

Quy tắc tính toán là một cách suy ra thông tin theo nghĩa rộng. Bài này giữ nó thành nhóm riêng để người phân tích không bỏ các câu hỏi về công thức, đơn vị, tập dữ liệu và độ chính xác.

### 5.2. Ví dụ hoàn tiền với yêu cầu gửi trùng

Dữ kiện giả lập: đơn hàng **900.000 đồng**, hai lần hoàn **300.000 đồng** và **200.000 đồng**, yêu cầu thứ hai gửi trùng.

Để tính **đã hoàn**, bổ sung giả định rõ: hai khoản hoàn là hợp lệ, đã hoàn tất; bản gửi trùng là lần truyền lại cùng yêu cầu thứ hai và cùng nội dung, không tạo tác động hoàn mới. Các mã dưới đây là mã minh họa được bổ sung trong bài:

| Lần nhận | Mã yêu cầu nghiệp vụ | Số tiền | Kết quả dùng trong ví dụ |
|---|---|---:|---|
| 1 | HT-01 | 300.000 | Một khoản hoàn tất |
| 2 | HT-02 | 200.000 | Một khoản hoàn tất |
| 3 | HT-02 | 200.000 | Bản truyền lại của yêu cầu 2, không phải khoản hoàn mới |

Quy tắc tính toán đề xuất:

```text
Tổng đã hoàn của đơn tại mốc đối chiếu
= Tổng số tiền của các khoản hoàn hợp lệ, đã hoàn tất, duy nhất,
  thuộc đơn và nằm trong phạm vi dữ liệu đã xác nhận.

Giá trị chưa hoàn theo đối chiếu
= Giá trị đơn − Tổng đã hoàn.
```

Áp dụng cho ví dụ:

```text
Tổng đã hoàn = 300.000 + 200.000 = 500.000 đồng
Giá trị chưa hoàn theo đối chiếu = 900.000 − 500.000 = 400.000 đồng
```

Nếu cộng theo ba lần nhận, kết quả 700.000 đồng là sai với giả định cùng yêu cầu HT-02 không có tác động mới. Vấn đề không nằm ở phép cộng mà ở **định nghĩa đối tượng được cộng**.

400.000 đồng là giá trị chưa hoàn theo phép đối chiếu, không phải lợi nhuận và không tự chứng minh người dùng được hoàn tiếp 400.000 đồng. Quyền, thời hạn, điều kiện và trạng thái cho một khoản hoàn mới chưa được cung cấp.

Nếu chỉ biết đã tiếp nhận yêu cầu 200.000 đồng mà chưa biết hoàn tất, chưa được tính nó là đã hoàn. Cần tra trạng thái từ nguồn phù hợp; không suy “không có phản hồi” thành “chưa có tác động”. Tình huống chưa rõ phải được biểu diễn đúng, thay vì tạo một số dư chắc chắn giả.

### 5.3. Nhận diện bản trùng là điều kiện của phép tính, không phải phép tính

Để tính duy nhất cần biết thế nào là cùng yêu cầu trong phạm vi. Không gộp mọi khoản có cùng số tiền: hai khoản hoàn độc lập đều 200.000 đồng có thể là hai giao dịch thật. Ngược lại, cùng yêu cầu được truyền lại không tạo thêm khoản hoàn chỉ vì có thêm một hàng nhật ký.

Nếu cùng mã HT-02 nhưng một bản ghi là 200.000 và bản khác là 250.000 đồng, không được âm thầm chọn một giá trị hoặc coi là bản trùng giống hệt. Cần quy tắc xử lý xung đột và nguồn xác nhận. Quy tắc tính tổng phụ thuộc kết quả nhận diện/đối chiếu đó.

Tương tự, nếu có khoản đang xử lý, công thức quản lý giá trị còn được phép yêu cầu có thể phải tính cả cam kết đang mở theo chính sách. Bài chưa cung cấp chính sách ấy nên không tự thêm công thức “khả dụng để hoàn”. Đây là câu hỏi phải làm rõ nếu phạm vi đi tới cho phép hoàn mới.

### 5.4. Ví dụ phép đo trong quy trình phiếu

Yêu cầu là đo thời gian chờ và tỷ lệ sai cấp. Các công thức dưới đây là **đề xuất định nghĩa để học**, chưa phải công thức bắt buộc được cho sẵn:

```text
Chờ của một lượt đã bắt đầu xử lý
= Thời điểm bắt đầu xử lý − Thời điểm vào hàng chờ duyệt

Tuổi chờ của lượt còn mở
= Mốc báo cáo − Thời điểm vào hàng chờ duyệt

Tỷ lệ sai cấp lần định tuyến đầu
= Số phiếu hợp lệ, đủ chứng từ bị chọn sai cấp lần đầu
  / Tổng số phiếu hợp lệ, đủ chứng từ được định tuyến lần đầu
  × 100%
```

Phải chốt mã lượt, sự kiện, thời gian lịch/làm việc, múi giờ, kỳ và tập phiếu. Thời điểm quyết định cuối không thay được lúc bắt đầu xử lý. Phiếu đang chờ chưa có chờ đã kết thúc; dùng tuổi chờ tại mốc báo cáo, không tự gán 0.

Ví dụ cùng ngày và múi giờ, tính thời gian lịch: vào 09:00, bắt đầu 09:30 thì chờ 30 phút. Vào 09:10 nhưng chưa bắt đầu ở 12:00 thì còn mở, tuổi chờ 170 phút.

Nếu bốn phiếu hợp lệ, đủ chứng từ được định tuyến lần đầu có một sai, tỷ lệ là 25%. Cấp đã sửa không được thay cấp lần đầu. Một phiếu thiếu chứng từ vẫn bị chọn cấp là vi phạm điều kiện đầu vào, báo riêng; không đưa vào mẫu số đủ điều kiện theo định nghĩa trên. Mẫu số bằng 0 thì chưa đánh giá được, không mặc định 0%.

Những công thức cho ra giá trị để giám sát. Chúng không tự tạo một quy tắc cho phép bỏ chứng từ khi chờ lâu, tự duyệt khi quá hạn hoặc coi tỷ lệ sai cấp 1% là chấp nhận được. Mục tiêu và quyền quyết định là các nội dung khác cần nguồn xác nhận.

### 5.5. Kiểm chứng tính toán

Đừng chỉ thử một phép cộng thông thường. Cần xem:

- Tập được tính có đúng trạng thái và mốc thời gian không?
- Bản gửi lại có bị tính hai lần; hai giao dịch thật giống số tiền có bị gộp nhầm không?
- Đơn vị có đồng nhất không; có trộn tiền đồng với đơn vị khác hoặc phút với giờ không?
- Dữ liệu thiếu, xung đột và mẫu số 0 được biểu diễn thế nào?
- Kết quả có được diễn giải đúng giới hạn, hay bị dùng như quyền cho phép hành động?

Nếu phép tính ra giá trị bất hợp lý, cần giữ dấu hiệu để đối chiếu, không tự ép về 0 cho báo cáo đẹp. Việc quy định giới hạn, kiểm soát cập nhật và cách sửa dữ liệu là phần phải có nguồn, không chỉ là thay một hàm tính.

## 6. Điều kiện cho phép: đặt ranh giới trước hành động

### 6.1. Ai được làm gì, với đối tượng nào, trong điều kiện nào?

Nhóm này tập trung vào quyền hoặc điều kiện nghiệp vụ để một hành động được phép thực hiện. Nên nêu:

```text
Chủ thể: vai trò/người/hệ thống nào?
Hành động: chọn cấp, phân công, sửa, duyệt, hoàn tiền…?
Đối tượng và phạm vi:
Điều kiện cần:
Điều kiện nào là đủ trong phạm vi đã xác nhận:
Giới hạn/cấm đoán có liên quan:
Hiệu lực và dữ liệu phải dùng:
Kết quả khi không được phép hoặc chưa xác định:
Nguồn và người có quyền xác nhận:
```

“Có thể bấm nút” là khả năng giao diện, chưa chứng minh quyền nghiệp vụ. Có quyền nghiệp vụ cũng cần được hệ thống thực thi đúng danh tính, phạm vi và thời điểm. Việc một nút đang mở không được dùng làm nguồn chính sách.

### 6.2. “Chỉ khi” nêu điều kiện cần, không tự là điều kiện đủ

Câu:

> Chỉ được chọn cấp khi tiền hợp lệ và chứng từ được xác nhận đủ.

Cho biết nếu đã chọn cấp hợp lệ theo chính sách thì những điều kiện đó phải có. Nó ngăn hành động khi thiếu điều kiện. Câu này, xét riêng, chưa chứng minh bất kỳ người nào cũng được chọn cấp ngay khi điều kiện có; vẫn cần biết chủ thể, phạm vi và các điều kiện quyền khác có áp dụng không.

Có thể ký hiệu để làm rõ ý nghĩa:

```text
Hành động được phép → các điều kiện cần đều đạt.

Không tự đổi thành:
Các điều kiện cần đạt → mọi chủ thể đều được làm hành động.
```

Nếu muốn mô tả đầy đủ một quyết định cho phép, cần xác nhận toàn bộ các điều kiện đủ trong phạm vi. Không viết “khi và chỉ khi” nếu nguồn chỉ nói một điều kiện hạn chế.

Trong bài, dữ kiện đủ để xác định luồng và cấp cho phiếu hợp lệ, đủ chứng từ. Dữ kiện chưa cung cấp toàn bộ chính sách danh tính, ủy quyền, thay người hay quyền tự chấp thuận của một hệ thống.

### 6.3. Tách ba hành động trong ví dụ phiếu

| Hành động | Dữ kiện biết được | Điều chưa được tự suy |
|---|---|---|
| Chọn cấp mục tiêu | Sau tiền hợp lệ và chứng từ đủ, dùng ngưỡng < 20 triệu / ≥ 20 triệu | Chọn cấp trước cho phiếu thiếu/chưa rõ chứng từ |
| Phân công cá nhân nhận việc | Cần người nhận có thẩm quyền ở cấp đã xác định; cách ánh xạ cần làm rõ | Không tìm được người thì tự hạ cấp hoặc tự đặt ủy quyền |
| Quyết định chấp thuận/từ chối | Trưởng bộ phận hoặc giám đốc xử lý theo thẩm quyền của tình huống | Đủ điều kiện chọn cấp hoặc đã được định tuyến nghĩa là tự chấp thuận |

Từ “duyệt” trong mô tả nghiệp vụ thường được dùng cho cả luồng chuyển đến người duyệt và quyết định cuối. BA cần thống nhất thuật ngữ. Trong bài, **cấp mục tiêu** và **định tuyến** chưa phải **kết quả duyệt**.

Một câu “giám đốc được duyệt phiếu từ 20 triệu” còn cần phạm vi dữ liệu, nhận diện người có thẩm quyền, hiệu lực và các điều kiện liên quan nếu dùng để đặc tả quyền chi tiết. Không suy rằng giám đốc được bỏ chứng từ hoặc hệ thống được thay giám đốc chấp thuận.

### 6.4. Không đủ căn cứ cho phép không đồng nghĩa phải có kết quả cuối ngay

Khi tiền không hợp lệ, xử lý lỗi tiền trước. Khi tiền hợp lệ và thiếu chứng từ, trả bổ sung trước chọn cấp. Khi kết quả chứng từ chưa rõ, chưa có căn cứ chọn cấp; cách phân công xác minh cần được xác nhận.

Đó là các trạng thái khác nhau. “Chưa được chuyển bước” không đồng nghĩa “bị từ chối nghiệp vụ vĩnh viễn” hoặc “phiếu bị hủy”. Hành vi sửa, bổ sung, lưu và nộp lại cần được đặc tả trong phạm vi tương ứng.

Nếu chính sách quyền chưa được cung cấp, không tự cấp quyền vì chưa thấy điều cấm. Cũng không tuyên bố một chủ thể bị cấm vĩnh viễn ngoài dữ kiện; ghi rõ “chưa xác định quyền” và nội dung cần làm rõ.

### 6.5. Kiểm chứng điều kiện cho phép

Ngoài ca điều kiện đạt, cần thử ít nhất:

- Chủ thể không đúng quyền nhưng dữ liệu phiếu đầy đủ.
- Chủ thể đúng vai trò nhưng phiếu chưa đủ điều kiện.
- Đúng điều kiện và đúng chủ thể trong phạm vi đã xác nhận.
- Thông tin quyền hoặc dữ liệu thay đổi trước khi hành động diễn ra.
- Kết quả chưa xác định, nguồn quyền chưa rõ hoặc hai quy tắc mâu thuẫn.

Các ca về danh tính/quyền phải có chính sách đã được xác nhận để xác định kết quả mong đợi; bài không tự bịa kết quả cho một tổ chức cụ thể. Với quy tắc đã cho, ca thiếu chứng từ và ca đúng 20 triệu vẫn có kết quả nghiệp vụ rõ để kiểm tra.

## 7. Ghép bốn nhóm trong một luồng quyết định

### 7.1. Giữ từ vựng và điều kiện tiên quyết dùng chung

Một từ điển rút gọn đề xuất:

| Thuật ngữ | Nghĩa trong bài | Điều không đồng nghĩa |
|---|---|---|
| Tiền hợp lệ | Giá trị đã kiểm tra là số nguyên dương theo đơn vị đồng | Bất kỳ số lớn hơn 0; chuỗi chưa diễn giải |
| Chứng từ đủ | Kết quả xác nhận đầy đủ theo tiêu chuẩn được chốt, trên phiên bản đang xét | Có ít nhất một tệp; chưa thấy báo thiếu |
| Đủ điều kiện chọn cấp | Tiền hợp lệ và chứng từ đủ trong phạm vi bài | Được chấp thuận; được thanh toán |
| Cấp mục tiêu | Cấp suy ra từ điều kiện và ngưỡng | Cá nhân cụ thể đã nhận; cấp thực tế chắc chắn đúng |
| Cấp thực tế lần đầu | Cấp thật sự được chọn ở lần định tuyến đầu | Cấp hiện tại sau sửa |
| Được phép hành động | Đáp ứng các điều kiện và quyền áp dụng được xác nhận | Hành động đã xảy ra hoặc kết quả thành công |

Tên ngắn giúp viết quy tắc gọn, nhưng không được dùng để giấu điều kiện. Nếu định nghĩa “đủ điều kiện” thay đổi, phải biết quy tắc suy diễn, quyền và phép đo nào sử dụng nó.

### 7.2. Bảng quy tắc liên kết

| Mã minh họa | Phát biểu | Nhóm chính | Liên kết cần giữ |
|---|---|---|---|
| RB-01 | Tiền phải nguyên dương; kiểm tra trước bước xét chứng từ/chọn cấp | Ràng buộc | Cơ sở để xác định tiền hợp lệ |
| RB-02 | Tiền hợp lệ nhưng thiếu chứng từ phải trả bổ sung trước chọn cấp | Ràng buộc hành vi | Chặn hành động định tuyến; không chỉ tạo nhãn thiếu |
| SD-01 | Tiền hợp lệ và chứng từ đủ tạo điều kiện chọn cấp trong phạm vi bài | Suy diễn/định nghĩa trung gian đề xuất | Không kết luận chấp thuận |
| SD-02 | Đủ điều kiện và tiền < 20 triệu thì cấp mục tiêu trưởng bộ phận | Suy diễn | Định tuyến phải theo cấp đó |
| SD-03 | Đủ điều kiện và tiền ≥ 20 triệu thì cấp mục tiêu giám đốc | Suy diễn | Đúng 20 triệu thuộc nhánh này |
| CP-01 | Chưa đủ điều kiện đầu vào thì chưa được chọn cấp | Điều kiện cho phép | Không tự mô tả toàn bộ quyền của mọi chủ thể |
| TT-01 | Chờ đã kết thúc bằng bắt đầu xử lý trừ vào hàng chờ, theo quy ước đo | Tính toán đề xuất | Cần mã lượt, mốc và cách theo dõi còn mở |
| TT-02 | Tỷ lệ sai cấp lần đầu tính trên phiếu hợp lệ, đủ chứng từ đã định tuyến lần đầu | Tính toán đề xuất | So cấp thực tế lần đầu với cấp đúng; tách vi phạm đầu vào |

Các dòng có thể diễn đạt cùng một điều kiện từ hai góc nhìn. Trong một danh mục thực tế, có thể dùng một quy tắc chuẩn và liên kết các cách biểu diễn thay vì giữ nhiều bản sao phải sửa độc lập. Nhãn “nhóm chính” không cho phép bỏ phần nghĩa còn lại.

### 7.3. Logic áp dụng minh họa

```mermaid
flowchart TD
    A[Dữ liệu và phiên bản phiếu] --> B{Tiền nguyên dương?}
    B -- Không --> X[Xử lý lỗi tiền; chưa chọn cấp]
    B -- Có --> C{Kết quả chứng từ}
    C -- Thiếu --> Y[Trả bổ sung; chưa chọn cấp]
    C -- Chưa rõ --> Z[Chưa đủ căn cứ; xác minh theo cơ chế được chốt]
    C -- Đủ --> D[Suy ra cấp mục tiêu bằng ngưỡng]
    D --> E[Thực hiện định tuyến theo cấp và quyền áp dụng]
    E --> F[Ghi cấp thực tế lần đầu và mốc sự kiện]
    F --> G[Tính chờ, tuổi chờ và sai cấp theo định nghĩa]
```

Sơ đồ là logic minh họa để thấy quan hệ, chưa phải đặc tả BPMN, DMN hay thiết kế kỹ thuật hoàn chỉnh. Nhánh xác minh cần chủ tiếp nhận và hành vi được xác nhận. Không thêm đường “quá hạn tự đủ chứng từ” hoặc “không có người nhận thì hạ cấp”.

Phân loại giúp biết nội dung nào cần mô hình hóa. Quy trình thể hiện hoạt động và bàn giao; bảng quyết định có thể diễn đạt các điều kiện/kết luận; công thức thể hiện đại lượng; ma trận quyền có thể liên kết chủ thể/hành động. Một mô hình chỉ hữu ích khi cùng dùng thuật ngữ, nguồn và điều kiện hiệu lực.

## 8. Cách phân loại một phát biểu trong công việc BA

### Bước 1 — Xác định nguồn và ý định

Hỏi ai đưa ra nội dung, nguồn đang có hiệu lực là gì và nó muốn bảo đảm điều gì. Một cách làm thường thấy chưa tự là chính sách. Một nhận xét “thường giám đốc xem các khoản lớn” chưa đủ thay quy tắc ngưỡng chính xác đã cho.

Ghi rõ nội dung là đã được cung cấp, đề xuất, chờ xác nhận hoặc đang mâu thuẫn. BA có thể giúp diễn đạt, nhưng việc đổi quy tắc phải thuộc đúng quyền. Không dùng nhãn phân loại để tự thêm điều kiện.

### Bước 2 — Tách các ý có thể thay đổi độc lập

Phát biểu hỗn hợp giả định:

> “Hệ thống nhận phiếu, nếu tiền dương thì đủ điều kiện, dưới hoặc bằng 20 triệu tự duyệt, còn lại chuyển giám đốc; tổng hoàn được tính từ các yêu cầu đã nhận và phần còn lại được phép hoàn tiếp.”

Cần tách và làm rõ:

| Thành phần | Nhận xét |
|---|---|
| Hệ thống nhận phiếu | Hoạt động/yêu cầu giải pháp; chưa phải một trong bốn quy tắc chung |
| Tiền dương thì đủ điều kiện | Suy diễn không đúng cơ sở: thiếu tính nguyên và xác nhận chứng từ |
| Dưới hoặc bằng 20 triệu | Ranh giới sai; đúng 20 triệu thuộc giám đốc khi đủ điều kiện |
| Tự duyệt | Hành động vượt nội dung đã có; chọn cấp không đồng nghĩa chấp thuận |
| Còn lại chuyển giám đốc | Nhánh quá rộng nếu chứa tiền sai hoặc chứng từ chưa đủ |
| Tổng hoàn từ yêu cầu đã nhận | Công thức sai tập tính nếu đang đo đã hoàn; cần trạng thái hoàn tất và duy nhất |
| Phần còn lại được hoàn tiếp | Suy từ số học sang quyền hành động khi chưa có chính sách cho phép |

Sau khi tách, không chỉ thay tên nhóm mà phải sửa lại nội dung theo nguồn đúng. Quy tắc tiền/chứng từ/cấp là cơ sở cho phần phiếu; phần hoàn tiền là tình huống độc lập, không dùng ngưỡng 20 triệu để suy quyền hoàn.

### Bước 3 — Hỏi đầu ra là gì và lực của câu là gì

- Nếu phát biểu xác định điều bắt buộc/cấm, xem nhóm ràng buộc.
- Nếu tạo ra một kết luận từ dữ kiện, xem nhóm suy diễn.
- Nếu xác định số/đại lượng bằng công thức, xem nhóm tính toán và các điều kiện dữ liệu.
- Nếu định ranh giới cho một chủ thể thực hiện hành động, xem nhóm điều kiện cho phép.

Một phát biểu có thể cần nhãn chính/phụ hoặc phân rã. Ví dụ “tổng số tiền đã hoàn không được vượt giá trị đơn” là ràng buộc **nếu được chính sách xác nhận**; “tổng đã hoàn bằng tổng các khoản hoàn tất duy nhất” là công thức. Không vì cả hai có chữ “tổng” mà xếp cùng nhóm.

### Bước 4 — Làm rõ thuật ngữ, miền và điều kiện áp dụng

Ghi đơn vị, trạng thái, phiên bản, mốc thời gian và đối tượng. “Chứng từ đầy đủ”, “hoàn thành” hoặc “người có quyền” cần nghĩa cụ thể. Nếu chưa có nghĩa, thêm câu hỏi chờ xác nhận.

Chọn cấp dựa trên tiền hiện tại hay tiền tại lần nộp? Khoản hoàn nào tính vào kỳ? Một người thuộc vai trò đúng nhưng không thuộc đơn vị của phiếu có được thao tác không? Đây là câu hỏi phạm vi, không thể trả lời chỉ bằng cách chọn một nhãn.

### Bước 5 — Ghi ca thỏa, không thỏa và chưa biết

Mỗi nhóm có một trọng tâm kiểm chứng khác nhau:

| Nhóm | Ca cần chú ý | Dấu hiệu sai nghĩa |
|---|---|---|
| Ràng buộc | Miền hợp lệ/không hợp lệ, ranh giới, thứ tự bắt buộc | Tiền lẻ qua vì chỉ xét > 0; thiếu chứng từ vẫn chọn cấp |
| Suy diễn | Đủ/thiếu tiền đề, chồng lấn, khoảng trống, phiên bản | Cấp giám đốc suy ra từ mọi trường hợp “khác” |
| Tính toán | Đúng tập, bản trùng, trạng thái, đơn vị, dữ liệu thiếu | Cộng số yêu cầu nhận thay số khoản hoàn tất duy nhất |
| Cho phép | Đúng/sai chủ thể, điều kiện, phạm vi, hiệu lực | Điều kiện cần đạt bị hiểu thành mọi người đều có quyền |

Ca chưa biết không nên ép thành đúng/sai bằng một mặc định không có nguồn. Cần kết quả nghiệp vụ hoặc cách xử lý phù hợp được xác nhận.

## 9. Bảng ca minh họa cho logic phiếu

Trong bảng sau, “đủ” nghĩa đã có kết quả xác nhận theo tiêu chuẩn và phiên bản áp dụng; không chỉ có tệp. Các ca là dữ liệu giả lập để đối chiếu quy tắc, chưa phải bằng chứng đã chạy trên hệ thống.

| Ca | Tiền (đồng) | Chứng từ | Kết luận/giới hạn hành động |
|---|---:|---|---|
| A | 0 | Đủ | Không hợp lệ về tiền; xử lý tiền trước, chưa chọn cấp |
| B | -1 | Thiếu | Tiền không hợp lệ là điều kiện đầu tiên; không dùng thiếu chứng từ thay lý do chặn tiền |
| C | 1.000,5 | Đủ | Không nguyên; không làm tròn để cho qua |
| D | 1 | Thiếu | Tiền hợp lệ; trả bổ sung trước chọn cấp |
| E | 19.999.999 | Đủ | Đủ điều kiện; cấp mục tiêu trưởng bộ phận |
| F | 20.000.000 | Đủ | Đủ điều kiện; cấp mục tiêu giám đốc |
| G | 25.000.000 | Thiếu | Trả bổ sung, chưa chọn cấp; không định tuyến giám đốc chỉ vì tiền lớn |
| H | 10.000.000 | Chưa xác định | Chưa đủ căn cứ chọn cấp; cần cơ chế xác minh được chốt |
| I | Chưa biết | Đủ | Chưa xác định tiền hợp lệ; chưa suy cấp |

Bảng giúp tránh một sai lầm phổ biến: chỉ phân nhóm theo tiền rồi xử lý chứng từ sau. Với G, ngưỡng số tiền có thể dễ so sánh, nhưng hành động chọn cấp vẫn chưa được phép theo thứ tự bắt buộc.

Giả sử F có cấp thực tế lần đầu là trưởng bộ phận rồi được sửa về giám đốc. Cấp mục tiêu từ quy tắc vẫn là giám đốc; sai cấp lần đầu vẫn tồn tại trong dữ liệu đo. Một kết luận suy diễn đúng không chứng minh hành động thực tế đã đúng.

Nếu E đã được định tuyến rồi người gửi sửa tiền lên 21 triệu đồng, cần ghi phiên bản và quy tắc tái kiểm tra được xác nhận. Không dùng bảng để tự quyết mọi phiếu đang chờ phải hủy, tự sửa người duyệt hay giữ nguyên. Bảng chỉ cho biết cấp suy ra cho **phiên bản đủ điều kiện có tiền 21 triệu** là giám đốc; cách chuyển trạng thái khi sửa là phần đặc tả tiếp.

## 10. Những câu hỏi giúp giữ bộ quy tắc nhất quán

### 10.1. Có dùng một nghĩa cho cùng thuật ngữ không?

Nếu một nơi định nghĩa “đủ chứng từ” là có tệp, nơi khác là được người xác minh chấp nhận, thì cùng nhãn có thể tạo kết quả trái nhau. Cần tách tên và nghĩa hoặc thống nhất nguồn định nghĩa. Không cho rằng cùng một tên cột là cùng một khái niệm nghiệp vụ.

### 10.2. Có phân biệt điều kiện áp dụng và kết quả không?

“Phiếu đã duyệt là phiếu có đủ chứng từ” có thể là phát biểu ràng buộc nhưng chưa phải định nghĩa đầy đủ của đã duyệt. Đủ chứng từ không làm phiếu đã duyệt. Nếu muốn kiểm tra mọi phiếu đã duyệt phải đủ chứng từ, viết đúng hướng; đừng biến thành suy diễn đã duyệt từ đủ chứng từ.

### 10.3. Có quy tắc mâu thuẫn hoặc ngoại lệ chưa có nguồn không?

Một câu “mọi phiếu đủ điều kiện từ 20 triệu chọn giám đốc” và câu “20 triệu vẫn trưởng bộ phận cho tiện” mâu thuẫn trong cùng phạm vi/hiệu lực. Thứ tự dòng trong tài liệu không tự quyết câu sau được ưu tiên. Cần nguồn và người có quyền làm rõ; trong bài giữ quy tắc ngưỡng đã cho.

Một ngoại lệ phải có điều kiện, kết quả, phạm vi và nguồn. Không suy ngoại lệ từ việc người vận hành từng làm khác hoặc từ một thông báo chung “có thể linh hoạt”.

### 10.4. Có tạo chính sách từ dữ liệu mẫu không?

Hai khoản hoàn 300.000 và 200.000 không tự tạo quy tắc “mỗi đơn được hoàn tối đa hai lần”. Đơn 900.000 còn 400.000 theo đối chiếu không tự tạo quyền hoàn hết phần còn lại. Một phiếu 10 triệu được xử lý đúng không chứng minh mọi phiếu dưới 20 triệu đã đủ điều kiện.

Dữ liệu mẫu dùng để áp dụng và kiểm tra quy tắc. Quy tắc cần nguồn nghiệp vụ, không được khái quát tùy tiện từ vài dòng dữ liệu.

### 10.5. Có liên kết tới nơi thực thi và bằng chứng không?

Một quy tắc có thể được thực thi ở nhiều điểm: giao diện, tích hợp, quy trình có người xử lý hoặc công cụ quyết định. Nên liên kết để tránh một đường bỏ qua điều kiện. Nhưng không biến chi tiết một công cụ thành nghĩa duy nhất của quy tắc.

Ví dụ một cột số trong cơ sở dữ liệu có thể giữ giá trị nguyên, nhưng còn phải kiểm tra tính dương, cách nhập và đường gọi. Một phép tính tổng có thể đúng cú pháp, nhưng sai vì tập dữ liệu chứa bản nhận trùng. Bằng chứng phải phù hợp ngữ nghĩa, không chỉ cho thấy câu lệnh chạy được.

## 11. Hồ sơ quy tắc tối thiểu và đầu ra cho bước tiếp theo

Một hồ sơ dùng chung có thể gồm:

```text
Mã / tên / nhóm chính và liên quan:
Phát biểu nghiệp vụ nguyên tử:
Mục đích và quyết định/hành động được hỗ trợ:
Thuật ngữ, miền, đơn vị và đầu vào:
Điều kiện áp dụng, kết luận/công thức/giới hạn hành động:
Nguồn, chủ quy tắc, trạng thái xác nhận và hiệu lực:
Phiên bản dữ liệu và phạm vi:
Điểm chưa rõ, ngoại lệ hoặc mâu thuẫn:
Ca thỏa / vi phạm / ranh giới / chưa xác định:
Liên kết tới mô hình, yêu cầu, cơ chế thực thi và bằng chứng:
```

“Nguyên tử” ở đây nghĩa một nội dung có thể hiểu, thay đổi và kiểm chứng rõ; không cần chia nhỏ đến mức từng phép so sánh mất ý nghĩa nghiệp vụ. Ví dụ công thức tỷ lệ cần giữ liên kết tử số, mẫu số và tập đối tượng, dù có thể tách các định nghĩa thành phần.

BA có thể dùng nhóm phân loại để chọn cách diễn đạt tiếp: bảng miền cho tiền, bảng quyết định cho cấp, công thức cho tổng hoàn/chỉ số, ma trận chủ thể–hành động cho quyền. Cần xác nhận từng nội dung với vai trò hiểu nghiệp vụ và quyền tương ứng. Chưa có nguồn quyền thì ghi nội dung chờ quyết định, không tự điền kết quả mong muốn.

## 12. Bài tập thực hành

Hãy làm bài trước khi đọc phần tự đối chiếu. Một phát biểu có thể cần nhóm chính/phụ hoặc phải tách; giải thích ý nghĩa quan trọng hơn việc chỉ điền tên loại.

### Bài 1 — Phân loại và sửa nghĩa

Phân loại sáu phát biểu sau, chỉ ra điều thiếu hoặc sai nếu có:

1. “Số tiền phiếu phải là số nguyên dương.”
2. “Phiếu đủ điều kiện và có tiền từ 20 triệu đồng có cấp mục tiêu là giám đốc.”
3. “Tổng đã hoàn bằng tổng các số tiền trong mọi thông điệp yêu cầu nhận được.”
4. “Chỉ được chọn cấp khi tiền hợp lệ và chứng từ được xác nhận đủ.”
5. “Phiếu P-01 có tiền 10 triệu đồng.”
6. “Hệ thống hiển thị danh sách chứng từ còn thiếu.”

Với câu 3, viết lại công thức phù hợp khi mục đích là tính số **đã hoàn** và có yêu cầu gửi trùng. Với câu 4, câu đó đã trao quyền cho mọi người dùng chọn cấp chưa? Vì sao?

### Bài 2 — Tách câu hỗn hợp thành quy tắc có liên kết

Một đề xuất viết:

> “Nếu phiếu có tệp đính kèm và tiền lớn hơn 0 thì đủ điều kiện; dưới hoặc bằng 20 triệu hệ thống tự duyệt, các trường hợp khác chuyển giám đốc. Khi không thấy người nhận thì chọn trưởng bộ phận để tránh chờ.”

Yêu cầu:

- Chỉ ra ít nhất năm vấn đề so với dữ kiện bài.
- Viết lại các ràng buộc/điều kiện đầu vào và hai quy tắc suy ra cấp đúng.
- Nêu phần quyền hoặc chính sách nào chưa được cung cấp, không tự hoàn thiện bằng giả định ẩn.
- Đưa bốn ca kiểm chứng, gồm tiền có phần lẻ, thiếu chứng từ và đúng 20 triệu đồng.

### Bài 3 — Tính toán không suy ra quyền

Đơn hàng 900.000 đồng có hai khoản hoàn hợp lệ, đã hoàn tất là 300.000 và 200.000 đồng. Yêu cầu thứ hai được truyền lại cùng mã và cùng nội dung; không tạo tác động mới. Mã là cách nhận diện đã được xác nhận cho bài tập.

Yêu cầu:

1. Tính tổng đã hoàn và giá trị chưa hoàn theo đối chiếu.
2. Giải thích vì sao cộng ba lần nhận là sai và vì sao không được gộp mọi khoản cùng số tiền nói chung.
3. Có được suy rằng bất kỳ người dùng nào cũng được hoàn tiếp toàn bộ phần chưa hoàn không?
4. Nếu bản gửi lại cùng mã có số tiền khác, hoặc khoản 200.000 chưa rõ hoàn tất, cần thay đổi kết luận thế nào?

### Bài 4 — Phân biệt công thức đo và điều kiện cho phép

Có bốn phiếu hợp lệ, đủ chứng từ được định tuyến lần đầu, một phiếu đúng 20 triệu đồng chọn trưởng bộ phận rồi được sửa. Có thêm một phiếu 12 triệu thiếu chứng từ vẫn bị chọn cấp.

Dữ liệu chờ cùng ngày/múi giờ, theo thời gian lịch:

- Q1 vào lúc 09:00, bắt đầu xử lý lúc 09:30.
- Q2 vào lúc 09:10, chưa bắt đầu ở mốc 12:00.

Yêu cầu:

- Tính sai cấp lần đầu và nêu vi phạm đầu vào cần báo riêng.
- Tính chờ Q1 và tuổi chờ Q2, giải thích vì sao không gán chờ hoàn tất Q2 bằng 0.
- Nhóm đề xuất “nếu chờ quá 2 giờ thì tự duyệt”. Đây là loại nội dung gì và có suy ra được từ công thức chờ không?
- Nêu một sự kiện suy diễn đúng nhưng chưa chứng minh hành động thực tế đúng trong dữ liệu trên.

## 13. Gợi ý tự đối chiếu

### Bài 1

| Câu | Phân loại/nhận xét |
|---|---|
| 1 | Ràng buộc miền giá trị; cần đơn vị và cách đánh giá dữ liệu nhập rõ |
| 2 | Suy diễn cấp mục tiêu trên điều kiện đã biết; chưa phải hành động chấp thuận |
| 3 | Tính toán nhưng tập tính sai nếu đo đã hoàn; thông điệp nhận không đồng nghĩa khoản hoàn tất duy nhất |
| 4 | Điều kiện ngăn/cho phép hành động, cũng thể hiện ràng buộc hành vi; “chỉ khi” nêu điều kiện cần |
| 5 | Sự kiện cụ thể của một phiếu, không phải quy tắc chung |
| 6 | Yêu cầu giải pháp/hành vi hiển thị, cần liên kết tiêu chuẩn xác định thiếu; chưa phải quy tắc nghiệp vụ chỉ vì có từ “hệ thống” |

Một công thức viết lại: tổng đã hoàn tại mốc đối chiếu bằng tổng số tiền của các khoản hoàn hợp lệ, đã hoàn tất, duy nhất, thuộc đơn trong phạm vi nguồn đã xác nhận. Cần quy tắc nhận diện và xử lý trạng thái/xung đột.

Câu 4 chưa trao quyền cho mọi người. Nó nói không được chọn cấp nếu chưa có điều kiện, nhưng chưa xác định mọi chủ thể, phạm vi và các điều kiện quyền đủ khác. Không đảo chiều để suy quyền toàn bộ.

### Bài 2

Các vấn đề:

- Tiền > 0 chưa bảo đảm là số nguyên.
- Có tệp chưa chứng minh đủ chứng từ.
- Thiếu thứ tự kiểm tra tiền trước; thiếu chứng từ phải trả bổ sung trước chọn cấp.
- Dùng ≤ ở cấp trưởng bộ phận làm đúng 20 triệu sai ngưỡng.
- Tự duyệt vượt nội dung chọn cấp và không có chính sách trao quyền đó.
- Nhánh “các trường hợp khác” có thể gồm tiền sai hoặc chứng từ chưa rõ.
- Không có người nhận không cho phép hạ cấp tùy tiện.

Cách viết lại phù hợp gồm: tiền phải nguyên dương và được kiểm tra trước; tiền hợp lệ nhưng thiếu chứng từ trả bổ sung trước chọn cấp; chưa xác định chứng từ thì chưa có căn cứ chọn cấp. Khi tiền hợp lệ và chứng từ đủ, tiền < 20.000.000 đồng suy ra trưởng bộ phận; tiền ≥ 20.000.000 đồng suy ra giám đốc; định tuyến phải theo cấp đúng.

Phần chưa có đủ dữ kiện gồm tiêu chuẩn/cơ chế xác nhận chứng từ, ánh xạ cá nhân, ủy quyền khi vắng, chính sách sửa/nộp lại và quyền tự chấp thuận của hệ thống. Cần ghi câu hỏi cho vai trò có thẩm quyền, không tự coi tất cả đã được cho phép.

Bốn ca có thể là: 1.000,5 đồng/đủ chứng từ bị chặn tiền; 10 triệu/thiếu trả bổ sung chưa chọn cấp; 19.999.999/đủ chọn trưởng bộ phận; 20 triệu/đủ chọn giám đốc. Không ca nào tự kết luận đã chấp thuận.

### Bài 3

Tổng đã hoàn là `300.000 + 200.000 = 500.000 đồng`; giá trị chưa hoàn theo đối chiếu là `900.000 − 500.000 = 400.000 đồng`.

Ba lần nhận chỉ đại diện hai khoản hoàn tất duy nhất theo dữ kiện. Cộng bản gửi lại làm đếm tác động không tồn tại. Nhưng hai yêu cầu độc lập có cùng số tiền có thể đều là giao dịch thật; số tiền giống nhau không đủ nhận diện trùng.

Không suy quyền hoàn tiếp từ 400.000 đồng. Cần chính sách và quyền cho một yêu cầu mới; phần đang xử lý/cam kết nếu có cũng cần quy tắc riêng. Giá trị chưa hoàn không phải lợi nhuận.

Cùng mã nhưng số tiền khác là xung đột, cần nguồn xác nhận/cơ chế giải quyết; không âm thầm chọn hoặc bỏ. Nếu 200.000 chưa rõ hoàn tất, không khẳng định tổng đã hoàn 500.000; cần đối soát trạng thái. Cũng không tạo khoản mới chỉ vì chưa thấy phản hồi.

### Bài 4

Tỷ lệ sai cấp lần đầu là `1/4 × 100% = 25%` trên tập bốn phiếu đủ điều kiện. Phiếu thiếu chứng từ bị chọn cấp là một vi phạm đầu vào báo riêng, không thêm vào mẫu số theo định nghĩa bài. Sửa sau không xóa lần sai đầu.

Q1 chờ 30 phút. Q2 còn mở, tuổi chờ 170 phút; chưa có mốc kết thúc chờ nên không có giá trị chờ hoàn tất. Gán 0 vừa sai ý nghĩa vừa có thể làm trung bình nhìn tốt giả.

“Quá 2 giờ tự duyệt” là đề xuất điều kiện/hành vi cho phép hoặc bắt buộc một hành động, cần nguồn chính sách và quyền tương ứng. Nó không được suy ra từ phép trừ thời gian. Dữ kiện không cung cấp quyền tự duyệt hoặc thay điều kiện chứng từ vì chờ lâu.

Với phiếu đúng 20 triệu đủ điều kiện, cấp mục tiêu suy ra là giám đốc. Kết luận đó đúng, nhưng cấp thực tế lần đầu lại là trưởng bộ phận; do đó suy diễn cấp mục tiêu không chứng minh hành động đã đúng.

## 14. Các lỗi phân loại dễ làm sai yêu cầu

| Lỗi | Hậu quả | Cách sửa |
|---|---|---|
| Xếp loại chỉ theo từ “nếu–thì” | Trộn kết luận với hành động/giới hạn | Hỏi đầu ra và lực của phát biểu |
| Gọi có tệp là đủ chứng từ | Suy sai điều kiện và chuyển bước sớm | Định nghĩa kết quả xác nhận theo tiêu chuẩn |
| Đảo chiều điều kiện cần | Tạo quyền chưa có nguồn | Phân biệt “chỉ khi” với điều kiện đủ đã xác nhận |
| Nhánh “còn lại” quá rộng | Tiền sai hoặc chưa rõ vẫn có cấp | Chốt miền và điều kiện trước phân loại |
| Công thức đúng nhưng tập sai | Đếm bản truyền lại hoặc khoản chưa hoàn tất | Định nghĩa đối tượng, trạng thái, duy nhất và mốc |
| Lấy số dư đối chiếu làm quyền | Hoàn tiếp ngoài chính sách | Tách công thức khỏi điều kiện cho phép |
| Chỉ xem trạng thái hiện tại | Mất sai cấp lần đầu và phiên bản | Giữ dấu vết phù hợp mục đích đối chiếu |
| Thêm mặc định không có nguồn | Tạo chính sách ẩn | Ghi chưa xác định và yêu cầu làm rõ |

Một bộ quy tắc dễ dùng cho thiết kế và nghiệm thu cần nói rõ điều phải giữ, điều được kết luận, giá trị được tính và hành động được phép. Khi bốn lớp liên kết cùng thuật ngữ, nguồn và phạm vi, BA có thể giải thích vì sao một kết quả đúng mà vẫn chưa đủ quyền hành động, hoặc vì sao một phép tính chạy đúng nhưng chưa phản ánh nghiệp vụ.