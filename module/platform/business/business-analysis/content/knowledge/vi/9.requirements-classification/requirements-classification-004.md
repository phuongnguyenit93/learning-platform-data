# Phân biệt nhu cầu thực sự với cách triển khai được gợi ý

Bên liên quan thường diễn đạt nhu cầu bằng một cách làm quen thuộc: “thêm một cấp duyệt”, “mua phần mềm mới”, “cấm gửi lại” hoặc “thêm nút tra cứu”. Những đề nghị này là đầu vào có ích, nhưng chưa luôn cho biết vấn đề, kết quả mong muốn và điều kiện cần đáp ứng.

BA cần làm rõ **nhu cầu nào khiến cách làm đó được đề nghị**, đồng thời xác định phần triển khai nào đã là ràng buộc được quyết định. Phân tích nhu cầu không cho phép BA tự thay một lựa chọn đã được giao rõ hoặc phủ nhận hiểu biết của người đề xuất. Trong module BUSINESS_ANALYSIS, cách phân biệt này giúp khảo sát, xác định phạm vi, đặc tả, đánh giá phương án và nghiệm thu đúng kết quả.

Sau bài học, bạn có thể:

- Tách nhu cầu, kết quả mong muốn, quy tắc, ràng buộc và cách triển khai.
- Hỏi để hiểu căn cứ của đề nghị mà không dẫn dắt hoặc tự suy ra nhu cầu thay người dùng.
- Giữ các ràng buộc đã được xác nhận và tìm những phần còn có thể lựa chọn.
- So sánh hướng đáp ứng theo nhu cầu và bằng chứng, không chỉ số tính năng.
- Viết yêu cầu và tiêu chí nghiệm thu không bị khóa nhầm vào giải pháp đầu tiên.

## 1. Năm lớp cần nhận diện

| Lớp | Câu hỏi | Ví dụ |
|---|---|---|
| Nhu cầu | Vấn đề hoặc cơ hội nào cần được giải quyết? | Người vận hành cần biết đúng số tiền đã hoàn để trả lời và đối soát |
| Kết quả mong muốn | Điều gì khác đi nếu nhu cầu được đáp ứng? | Số báo cáo khớp giao dịch thành công trong cùng phạm vi |
| Quy tắc | Điều kiện hay ràng buộc nghiệp vụ nào phải tuân theo? | Lần gửi lại cùng yêu cầu không tự tạo một ý định hoàn mới |
| Ràng buộc lựa chọn | Điều kiện nào giới hạn cách đáp ứng và căn cứ là gì? | Phải dùng nguồn đã được tổ chức xác nhận hoặc giữ giao tiếp hiện hành trong đợt này |
| Cách triển khai | Có thể đáp ứng bằng cấu trúc, quy trình, công cụ hoặc hành vi cụ thể nào? | Sửa công thức báo cáo, thêm tra cứu trạng thái hoặc thay đổi cách đối soát |

Một phát biểu có thể chứa nhiều lớp. “Phải thêm nút tra cứu để khách không gửi lại khi chưa biết kết quả” chứa đề xuất tương tác và giả thuyết về nguyên nhân gửi lại. Cần kiểm tra cả nhu cầu lẫn giả thuyết, không chỉ đổi tên nút thành một yêu cầu.

### Không phải mọi chi tiết triển khai đều nên loại bỏ

Một nền tảng, định dạng giao tiếp hoặc kênh sử dụng có thể đã được chọn vì điều kiện vận hành hoặc quyết định có thẩm quyền. BA cần biết phạm vi và căn cứ của lựa chọn đó. Khi đã được giao rõ, tiếp tục phân tích cách đáp ứng trong giới hạn, chỉ đề nghị xem lại khi có bằng chứng và đúng thẩm quyền.

Cũng không nên gọi mọi sở thích là ràng buộc bắt buộc. Cần phân biệt nội dung đã quyết định, phương án được ưu tiên và ý tưởng đang cân nhắc.

## 2. Vì sao người tham gia thường bắt đầu từ giải pháp?

Họ có thể đã biết công việc rõ, từng dùng một công cụ phù hợp, đang gặp một điểm khó cụ thể hoặc cần mô tả nhanh điều muốn thay đổi. Cũng có thể họ chỉ thấy một cách xử lý mà chưa xem các phương án khác.

Do đó, không nên bắt đầu bằng “anh/chị đang nói giải pháp chứ chưa nói nhu cầu” theo cách làm gián đoạn trao đổi. Có thể giữ đề nghị rồi hỏi tiếp:

- “Cách này giúp anh/chị giải quyết tình huống nào?”
- “Xin đi qua một trường hợp gần đây khiến anh/chị đề nghị điều đó.”
- “Kết quả nào phải đạt để anh/chị coi là đã đáp ứng?”
- “Phần nào của cách làm này là điều bắt buộc, phần nào có thể xem phương án khác?”

Một đề nghị đúng có thể được giữ nguyên sau khi nhu cầu được làm rõ. Giá trị của phân tích là có căn cứ và tiêu chí, không phải luôn tìm một giải pháp khác để chứng tỏ đã phân tích.

## 3. Truy từ đề nghị tới nhu cầu bằng bằng chứng

### 3.1. Hỏi về tình huống, tác động và kết quả

Có thể dùng trình tự:

1. **Tình huống:** việc gì đã xảy ra, với ai, trong điều kiện nào?
2. **Khoảng thiếu:** kết quả hiện tại khác điều cần ở đâu?
3. **Tác động:** ai phải làm thêm, chờ hoặc ra quyết định với thông tin chưa đủ?
4. **Kết quả mong muốn:** điều gì cần quan sát được sau thay đổi?
5. **Điều phải giữ:** quy tắc, dữ liệu, trách nhiệm và lựa chọn đã được xác nhận.
6. **Cơ chế đề xuất:** vì sao cách làm được gợi ý có thể tạo kết quả đó?
7. **Cách kiểm chứng:** bằng chứng nào cho biết nhu cầu được đáp ứng?

Không dùng một chuỗi câu hỏi “vì sao” để áp đặt câu trả lời sâu hơn theo ý BA. Nếu người tham gia chưa biết, ghi phần chưa rõ và tìm nguồn phù hợp.

### 3.2. Phân biệt hiện tượng với nguyên nhân

“Có bản ghi gửi trùng” là hiện tượng. “Do khách bấm nhiều lần” là giả thuyết nếu chưa có bằng chứng tác nhân. “Vì vậy phải cấm gửi lại” là đề xuất cần đánh giá cơ chế và đánh đổi.

Có thể dùng lời kể để tìm hướng kiểm tra, nhưng cần nhật ký, hồ sơ, công thức hoặc quan sát phù hợp khi kết luận phụ thuộc vào chúng. Một đề nghị xuất phát từ hiện tượng có thật vẫn có thể không tác động đúng cơ chế.

### 3.3. Không tự viết nhu cầu thay bên liên quan

BA có thể diễn giải một phát biểu nhu cầu để kiểm tra lại. Ví dụ: “Tôi hiểu anh/chị cần biết kết quả của cùng yêu cầu để không phải suy đoán có xử lý thêm; cách tra cứu là một hướng đang đề nghị. Cách hiểu này có đúng với tình huống vừa nêu không?”.

Nếu người tham gia sửa lại, cập nhật. Nhu cầu do BA suy ra vẫn là giả thuyết cho đến khi có căn cứ phù hợp. Quyền xác nhận mục tiêu, quy tắc hoặc phạm vi cũng cần đúng vai trò, không chỉ người đầu tiên nêu ý kiến.

## 4. Dùng bảng phân tách để giữ đề nghị mà vẫn mở lựa chọn

| Nội dung | Cần ghi |
|---|---|
| Đề nghị ban đầu | Giữ nghĩa và nguồn, không biến thành cam kết |
| Nhu cầu đã hiểu | Ai cần gì và trong tình huống nào? |
| Bằng chứng | Quan sát, hồ sơ, dữ liệu hoặc lời kể có phạm vi |
| Kết quả cần đạt | Cách biết khoảng thiếu đã được xử lý |
| Quy tắc/ràng buộc | Điều phải giữ, nguồn và trạng thái xác nhận |
| Phương án | Cách đáp ứng có thể gồm hoặc khác đề nghị đầu |
| Giả định | Vì sao từng hướng có thể tạo kết quả? |
| Câu hỏi/việc tiếp | Bằng chứng cần bổ sung và người tham gia |

Bảng giúp không đánh mất ý tưởng ban đầu trong quá trình khái quát. Nó cũng tránh biến “nhu cầu” thành một câu quá chung như “cần hiệu quả hơn” mà không còn kiểm chứng được.

## 5. Ví dụ giả lập: yêu cầu hoàn tiền gửi trùng

### 5.1. Dữ kiện nghiệp vụ

- Đơn hàng `O900` trị giá **900.000 đồng**.
- Có hai yêu cầu hoàn độc lập: `R01` với **300.000 đồng**, `R02` với **200.000 đồng**.
- **Yêu cầu thứ hai R02 được gửi trùng** một lần với cùng định danh và nội dung.
- Cặp `(order_id, request_id)` nhận diện một yêu cầu nghiệp vụ trong bài.

Nhật ký nhận có ba dòng: R01–300.000, R02–200.000 và R02–200.000 gửi lại. Mỗi dòng là một lần nhận, không phải một giao dịch thành công.

Sổ giao dịch đã đối soát tại mốc T0 xác nhận:

| Giao dịch | Yêu cầu | Số tiền, đồng | Trạng thái |
|---|---|---:|---|
| F01 | R01 | 300.000 | SUCCEEDED |
| F02 | R02 | 200.000 | SUCCEEDED |

Mỗi mã giao dịch có một dòng; SUCCEEDED xác nhận thành công. Bài xác nhận không có giao dịch hoàn, khoản đang chờ hoặc điều chỉnh khác tại T0. Phần giá trị đơn chưa hoàn bằng giá trị đơn trừ tổng hoàn thành công; nó chưa xác định quyền được hoàn thêm theo chính sách thực tế.

Một báo cáo hiển thị **700.000 đồng** tiền đã hoàn. Trong bài, công thức báo cáo đã được cung cấp và kiểm tra: cộng số tiền trên từng dòng nhật ký nhận của đơn, không dựa vào sổ giao dịch.

### 5.2. Đề nghị ban đầu

Người hỗ trợ nói:

> “Báo cáo ghi 700.000 đồng, chắc đã hoàn thừa. Hãy thêm duyệt tay và cấm gửi lại để không xảy ra nữa.”

Cần tách:

| Phần | Cách hiểu theo bằng chứng |
|---|---|
| Báo cáo ghi 700.000 | Hiện tượng được dữ kiện bài xác nhận |
| Đã hoàn thừa | Nhận định không được sổ đầy đủ hỗ trợ; chỉ có 500.000 đồng thành công |
| Thêm duyệt tay | Phương án tác động vào việc cho phép xử lý; chưa chứng minh sửa công thức báo cáo |
| Cấm gửi lại | Phương án có thể ảnh hưởng xử lý khi chưa nhận phản hồi; cần làm rõ nhu cầu và đánh đổi |
| Không xảy ra nữa | Kết quả mong muốn quá chung; cần nói rõ sai số báo cáo hay giao dịch lặp |

```text
Tiền hoàn thành công = 300.000 + 200.000 = 500.000 đồng
Phần giá trị đơn chưa hoàn = 900.000 − 500.000 = 400.000 đồng
```

Số 700.000 là tổng tiền ghi trên ba lần nhận. Công thức đã cho chứng minh cơ chế đếm thêm lần gửi lại trong báo cáo. Chưa có căn cứ kết luận tiền đã chuyển ba lần hoặc thêm cấp duyệt là cách đáp ứng phù hợp.

### 5.3. Nhu cầu có thể làm rõ từ trường hợp

Có thể đề xuất để xác nhận:

- Người hỗ trợ cần biết đúng tiền đã hoàn và nguồn xác nhận để trả lời, đối soát.
- Người gửi cần có cách biết trạng thái của cùng yêu cầu khi phản hồi chưa rõ.
- Chủ quy trình cần thông tin phân biệt lần nhận, yêu cầu và giao dịch để không ra quyết định từ số đếm sai.

Nhu cầu thứ hai cần khảo sát tình huống phản hồi trong thực tế; bài chưa cho lý do gửi lại. Không được tự nói khách bấm do màn hình chậm nếu chưa có dữ kiện.

Quy tắc nhận diện cùng yêu cầu trong bài được giữ. Đề nghị về cách phản hồi, báo cáo hoặc kiểm soát cần được phân tích trong phạm vi cụ thể.

## 6. So sánh hướng đáp ứng mà không chọn vội

Với sai số báo cáo đã được chứng minh, có thể xem các hướng như thống nhất định nghĩa và sửa nguồn/công thức hiện có, hoặc tổ chức lại việc đối soát và cung cấp trạng thái nếu có khoảng thiếu rộng hơn. Chưa có dữ liệu chi phí và khả năng thực hiện thì chưa thể kết luận hướng nào tối ưu.

| Hướng | Liên hệ với nhu cầu | Điều cần kiểm chứng |
|---|---|---|
| Sửa định nghĩa và công thức báo cáo hiện có | Trực tiếp xử lý số “tiền đã hoàn” tính sai đơn vị trong mẫu | Nguồn giao dịch, trạng thái, lịch sử, nơi dùng chung và dữ liệu thiếu/trễ |
| Bổ sung khả năng tra cứu cùng yêu cầu | Có thể giúp biết kết quả khi phản hồi chưa rõ | Ai cần, kênh nào, khóa nào, trạng thái và ngoại lệ nào? |
| Thêm duyệt tay | Có thể phục vụ một nhu cầu kiểm soát khác nếu được chứng minh | Có giao dịch sai do thiếu duyệt không; công thức báo cáo có được sửa không; công việc tăng ra sao? |
| Cấm mọi lần gửi lại | Có thể giảm số bản tin nhận lại nhưng chưa đáp ứng việc biết kết quả | Làm gì khi phản hồi thất lạc hoặc chưa biết kết quả; có bỏ dở yêu cầu không? |
| Thay hệ thống | Có thể đáp ứng nhiều khả năng nếu có căn cứ rộng hơn | Vấn đề nào ngoài mẫu, khả năng hệ thống hiện có và chi phí chuyển đổi? |

Không cần triển khai mọi hướng để biết thêm duyệt chưa trực tiếp sửa phép cộng báo cáo đã cho. Nhưng cũng không dùng một mẫu đúng hai giao dịch để kết luận mọi tình huống gửi lại đều được hệ thống xử lý an toàn. Cần thêm kịch bản nếu đánh giá độ bền của khả năng đó.

### Cách kiểm tra một phương án

Hỏi lần lượt:

- Nó đáp ứng nhu cầu nào và tác động vào cơ chế nào?
- Có trái quy tắc hoặc lựa chọn đã được xác nhận không?
- Điều gì phải đúng để phương án tạo lợi ích?
- Có tạo công việc, chờ hoặc phụ thuộc mới không?
- Bằng chứng nào đủ để lựa chọn ở phạm vi hiện tại?
- Có hướng đơn giản hơn cần xem xét theo cùng tiêu chí không?

Không chọn phương án chỉ vì nó có nhiều tính năng hoặc được đề nghị đầu tiên. Cũng không tự thay một công cụ đã được giao rõ; nếu cần xem lại, trình căn cứ và tác động theo đúng thẩm quyền.

## 7. Chuyển nhu cầu thành yêu cầu và tiêu chí nghiệm thu

Sau khi nhu cầu và phương án được xác nhận, yêu cầu phải đủ cụ thể để thực hiện. Giữ mở lựa chọn ở giai đoạn khám phá không có nghĩa đặc tả cuối cùng mãi ở mức “báo đúng” hoặc “trải nghiệm tốt”.

### Ví dụ cho báo cáo

Nhu cầu: người sử dụng biết tiền đã hoàn chính xác.

Một yêu cầu có thể là: báo cáo tổng hợp các giao dịch thành công thuộc phạm vi đã thống nhất, theo định danh giao dịch và cách xử lý lịch sử/trạng thái được xác nhận, không cộng thêm chỉ vì một yêu cầu nhận lại.

Tiêu chí cho dữ liệu mẫu: báo cáo O900 tại T0 hiển thị 500.000 đồng, có thể truy về F01/F02; lần nhận lại R02 không làm tăng tổng. Cần thêm trường hợp có hai giao dịch độc lập cùng số tiền để tránh một cách sửa sai như `SUM(DISTINCT amount)`.

### Ví dụ cho gửi lại

Nhu cầu: có cách biết kết quả của cùng yêu cầu và không tạo khoản mới chỉ vì gửi lại.

Một tiêu chí có thể là: khi nhận lại R02 cùng định danh/nội dung sau khi F02 đã thành công, kết quả tham chiếu giao dịch hoặc trạng thái đã có và không phát sinh giao dịch mới; tổng hoàn thành công của ca vẫn là 500.000 đồng.

Cần thêm tình huống đang chờ, phản hồi chậm hoặc xử lý gần đồng thời nếu thuộc phạm vi kiểm chứng giải pháp. Mẫu hiện tại chưa cung cấp hành vi chi tiết cho mọi ngoại lệ, nên phải làm rõ trước khi đặc tả đầy đủ.

## 8. Thực hành: phân tích các cách triển khai được gợi ý

### Đề bài

Dùng toàn bộ dữ kiện O900 ở phần 5. Nhóm có các đề nghị:

| Mã | Đề nghị |
|---|---|
| P01 | Sửa màn hình để luôn hiển thị 500.000 đồng cho O900, không cần sửa công thức |
| P02 | Dùng SUM(DISTINCT amount) trên nhật ký nhận để loại trùng |
| P03 | Thêm cấp duyệt tay trước mọi lần hoàn |
| P04 | Cấm gửi lại mọi yêu cầu, bất kể người gửi đã biết kết quả hay chưa |
| P05 | Thống nhất “tiền đã hoàn”, kiểm tra nguồn giao dịch và sửa tổng hợp theo định danh/trạng thái phù hợp |
| P06 | Làm rõ nhu cầu tra cứu trạng thái của cùng yêu cầu khi chưa có phản hồi |
| P07 | Thay toàn bộ hệ thống vì mẫu có gửi trùng; chưa có bằng chứng lỗi rộng hơn |

Chưa có quyết định lựa chọn bất kỳ đề nghị nào. Bài cũng chưa có dữ liệu về chi phí, khối lượng, cách đối soát ngoài mẫu hoặc trải nghiệm phản hồi của người gửi.

Hãy thực hiện:

1. Viết phát biểu nhu cầu có nguồn và phạm vi, tách khỏi các cách làm P01–P07.
2. Với mỗi đề nghị, chỉ ra nó có tác động trực tiếp tới vấn đề báo cáo đã chứng minh không và cần kiểm tra gì.
3. Giải thích vì sao P01 và P02 có thể cho số đúng ở mẫu nhưng chưa đáp ứng đúng nhu cầu tổng quát.
4. Nêu hai câu hỏi về kiểm soát giao dịch, hai câu hỏi về trải nghiệm/trạng thái và hai câu hỏi về báo cáo.
5. Chọn việc phân tích tiếp theo có căn cứ; không tự kết luận phương án tối ưu khi thiếu dữ liệu.
6. Viết hai tiêu chí nghiệm thu cho hướng sửa báo cáo và một tiêu chí cho gửi lại.

### Tự đối chiếu: nhu cầu và đề nghị

Một phát biểu phù hợp là:

> Trong ca O900 tại T0, người dùng báo cáo cần tổng tiền đã hoàn phản ánh đúng giao dịch thành công, có thể đối chiếu theo nguồn và không bị tăng bởi lần nhận lại của cùng yêu cầu. Nhu cầu theo dõi trạng thái và kiểm soát gửi lại cần được làm rõ thêm theo tình huống thực tế.

P01 chỉ sửa giá trị một trường hợp, có thể che cơ chế vẫn sai ở các đơn hoặc kỳ tiếp theo. P02 loại các số tiền giống nhau, không nhận diện cùng yêu cầu/giao dịch; hai khoản hoàn độc lập cùng giá trị có thể bị tính thiếu. Số đúng tình cờ chưa chứng minh cách làm đúng.

P03 có thể liên quan kiểm soát cho phép hoàn nhưng chưa tác động vào việc báo cáo cộng nhật ký; cần nhu cầu và bằng chứng riêng. P04 giảm hoặc ngăn một hành vi nhưng chưa giúp người gửi biết kết quả, đồng thời không trực tiếp sửa nguồn tổng hợp đã sai. P05 trực tiếp đi vào định nghĩa/cơ chế báo cáo; vẫn cần kiểm tra nguồn thực và phạm vi dùng chung. P06 là công việc làm rõ nhu cầu, chưa là cam kết tính năng. P07 mở rộng rất lớn từ một mẫu; cần căn cứ trước khi đánh giá như một phương án thực tế.

### Tự đối chiếu: câu hỏi kiểm chứng

| Nhóm | Câu hỏi |
|---|---|
| Kiểm soát giao dịch | Có giao dịch phát sinh thêm cho cùng yêu cầu ở trường hợp khác không; trạng thái nào xác nhận? |
| Kiểm soát giao dịch | Khi yêu cầu đang xử lý hoặc phản hồi chậm, cách nhận diện và xử lý gửi lại hiện có là gì? |
| Trải nghiệm/trạng thái | Người gửi cần biết thông tin nào để làm tiếp khi chưa thấy kết quả? |
| Trải nghiệm/trạng thái | Có trường hợp thực tế nào họ phải gửi lại hoặc liên hệ hỗ trợ; lý do và tác động là gì? |
| Báo cáo | Định nghĩa tiền đã hoàn, nguồn, kỳ chốt và trạng thái đang dùng là gì? |
| Báo cáo | Các báo cáo/phép nối liên quan có cùng lỗi đơn vị hoặc lịch sử dữ liệu không? |

Có thể ưu tiên xác nhận định nghĩa và nguồn, kiểm tra nơi dùng công thức rồi chuẩn bị tiêu chí sửa. Song song về công việc, thu thập trường hợp phản hồi để hiểu P06. Không cần nhận ngay việc thay hệ thống hoặc thêm duyệt nếu chưa có căn cứ tương ứng.

### Tự đối chiếu: nghiệm thu

Hai tiêu chí báo cáo có thể là:

- Với sổ đầy đủ của O900 tại T0, tổng hiển thị là 500.000 đồng, truy được về F01/F02 và không tăng khi có thêm lần nhận lại R02 cùng nội dung.
- Với một bộ dữ liệu kiểm tra độc lập có hai giao dịch thành công khác mã nhưng cùng số tiền, cả hai được tính theo định nghĩa; không loại chỉ vì giá trị bằng nhau.

Tiêu chí gửi lại có thể dùng ca R02 đã thành công: lần nhận lại cùng định danh/nội dung tham chiếu kết quả đã có, không tạo khoản hoàn mới. Cần nêu nguồn bằng chứng giao dịch, không chỉ kiểm tra thông báo giao diện.

## 9. Áp dụng với quy trình có ràng buộc bắt buộc

Trong một tình huống phiếu đề nghị chi độc lập, nhu cầu giảm chờ không cho phép tự chọn cách “bỏ kiểm tra để gửi nhanh”. Dữ kiện bắt buộc là kiểm tra số tiền nguyên dương trước; số tiền hợp lệ nhưng thiếu chứng từ phải trả lại trước chọn cấp; chỉ phiếu hợp lệ, đủ chứng từ mới giao trưởng bộ phận dưới 20 triệu đồng hoặc giám đốc từ 20 triệu đồng.

BA có thể khám phá cách hỗ trợ nhập, hướng dẫn chứng từ hoặc xác định người nhận tốt hơn. Nếu muốn thay quy tắc, phải có quyết định có thẩm quyền riêng; không viết một nhu cầu chung để hợp thức hóa cách triển khai trái quy tắc.

Khi đo thời gian chờ và tỷ lệ sai cấp, cần xác nhận nghĩa, tập đo, mẫu số và dữ liệu. Chờ từ giao đến bắt đầu khác thời gian toàn hành trình; phiếu chưa đủ điều kiện không tự thuộc tập giao duyệt đủ điều kiện. Một cách triển khai làm chỉ số tốt lên bằng đổi mẫu số chưa chắc đáp ứng nhu cầu.

## 10. Tự kiểm tra trước khi chấp nhận cách triển khai

- Đề nghị xuất phát từ tình huống và nhu cầu nào, đã được kiểm tra chưa?
- Kết quả mong muốn có thể quan sát và phân biệt với việc “đã xây tính năng” không?
- Quy tắc, ràng buộc đã quyết định và sở thích triển khai có được tách rõ không?
- BA có đang tự suy ra hoặc thay nhu cầu mà chưa xác nhận không?
- Phương án tác động vào đúng cơ chế đã có bằng chứng không?
- Điều chưa biết về lợi ích, công sức, phụ thuộc và tác động đã được nêu chưa?
- Các hướng đáp ứng có được xem theo cùng nhu cầu và tiêu chí không?
- Tiêu chí nghiệm thu có kiểm tra đúng nhu cầu, gồm ca phản ví dụ quan trọng không?

Phân biệt nhu cầu với cách triển khai giúp nhóm giữ được lý do của yêu cầu và không bị khóa nhầm vào một đề nghị ban đầu. Khi một cách làm được chọn, căn cứ và điều kiện rõ sẽ giúp đặc tả, nghiệm thu và đánh giá giá trị nhất quán hơn.