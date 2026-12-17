# Đặc tả hoàn tiền từng phần và giới hạn số tiền còn được hoàn

Hoàn một phần đơn hàng không chỉ là trừ một số tiền khỏi giá trị đơn. Giải pháp phải phân biệt yêu cầu trả hàng độc lập với lần gửi lại, giữ đúng tổng đã hoàn và không tạo thêm tiền ra khi người dùng chưa nhận được phản hồi cũ. Một đơn hàng có thể đã giao thành công nhưng mới được hoàn một phần; một thông điệp xung đột không làm khoản hoàn trước đó mất trạng thái thành công.

BA cần đặc tả rõ đối tượng, định danh, trạng thái, điều kiện tiền và bằng chứng nghiệm thu. Bài học dùng một tình huống giả lập xuyên suốt để nối quy tắc với vòng đời đơn, luồng xử lý, hai user story và các ca ranh giới.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Tính số tiền còn được hoàn từ các khoản hoàn độc lập đã thành công.
- Phân biệt trạng thái đơn hàng, yêu cầu hoàn, giao dịch hoàn và lần gửi thông điệp.
- Mô tả hoàn từng phần, gửi lại cùng nội dung, xung đột cùng mã và vượt số dư.
- Viết hai user story có tiêu chí chấp nhận riêng nhưng vẫn giữ điều kiện an toàn khi phát hành.
- Xác định bằng chứng cần có để kiểm chứng không ghi tiền hai lần, kể cả xử lý đồng thời.

## 1. Tình huống và quy tắc nền tảng

Tình huống giả lập **hoan-tien** có dữ kiện:

- Đơn **DH-17** đã thanh toán **900.000 đồng** và giao thành công.
- Khách được hoàn tối đa số tiền đã thanh toán.
- Mỗi lần trả hàng hợp lệ có một mã yêu cầu riêng.
- Khi gửi lại **cùng mã và cùng nội dung**, hệ thống trả lại kết quả đã ghi.
- Nếu **cùng mã nhưng nội dung khác**, bộ phận vận hành phải kiểm tra trước khi xử lý.
- Trong bài, các giao dịch hợp lệ được xác nhận ngay.

Các giá trị tiền đều tính bằng đồng Việt Nam. Bộ dữ liệu của tình huống không có phí, lãi, giao dịch điều chỉnh hoặc một khoản hoàn khác ngoài những dòng được nêu. Không tự thêm chúng vào phép tính.

Trước tiên, số tiền yêu cầu phải là **số nguyên dương**. Giá trị 0, âm hoặc có phần lẻ không đạt điều kiện; không tự làm tròn hoặc đổi giá trị để cho qua. Dữ liệu năm dòng trong bài đều có tiền nguyên dương, nhưng yêu cầu kiểm tra này vẫn cần trong đặc tả đầy đủ.

Quy tắc phân cấp duyệt phiếu ở bối cảnh khác của mô-đun không được tự áp sang hoàn tiền. Bài này chưa cung cấp cấp duyệt theo ngưỡng tiền cho khoản hoàn; không tự thêm một luồng phê duyệt hoặc một chính sách trả hàng mới.

## 2. Tách bốn đối tượng trước khi viết luồng

| Đối tượng | Ý nghĩa trong bài | Ví dụ |
|---|---|---|
| Đơn hàng | Giao dịch gốc có số tiền đã thanh toán và tình trạng giao/hoàn. | DH-17, đã thanh toán 900.000 đồng. |
| Yêu cầu hoàn | Ý định nghiệp vụ độc lập của một lần trả hàng hợp lệ, được nhận diện bằng mã. | HT-01 hoàn 300.000 đồng; HT-02 hoàn 200.000 đồng. |
| Giao dịch hoàn | Kết quả thực hiện tiền cho yêu cầu, có mã giao dịch cùng trạng thái. | Giao dịch thành công gắn với HT-02. |
| Lần gửi/nhận | Một bản truyền yêu cầu qua kênh; có thể là bản gửi lại cùng ý định. | Dòng 2 và dòng 3 cùng HT-02. |

Một yêu cầu có thể được gửi nhiều lần nhưng không được tạo nhiều khoản tiền ra vì việc gửi lại. Đếm số dòng thông điệp khác với đếm số yêu cầu độc lập hoặc giao dịch hoàn thành công.

Cùng số tiền chưa đủ chứng minh trùng: hai lần trả hàng độc lập có thể cùng giá trị. Ngược lại, cùng mã nhưng tiền khác không phải yêu cầu mới được phép thực hiện ngay; đó là xung đột cần vận hành kiểm tra.

### Phạm vi định danh phải được làm rõ

Dữ kiện bài gắn HT-01, HT-02, HT-03 với DH-17. Khi triển khai thật, cần xác nhận mã yêu cầu duy nhất toàn hệ thống hay trong phạm vi nào, ai tạo và có giữ nguyên khi gửi lại không. Mã đơn hàng phải được liên kết với yêu cầu để không hoàn nhầm đơn hoặc khách.

Không tự suy rằng chỉ cần ghép bất kỳ trường nào là đã có định danh an toàn. Hợp đồng giao tiếp và nơi giữ kết quả phải thống nhất phạm vi mã, nội dung được so sánh cùng cách xử lý dữ liệu xung đột.

### “Cùng nội dung” cần có ý nghĩa nghiệp vụ

Số tiền là một thành phần rõ trong bài. Với hệ thống thật, cần xác định các trường có ý nghĩa như đơn gốc, tiền, đơn vị tiền, phần trả hàng và đích hoàn theo chính sách áp dụng. Không dùng thời điểm gửi hoặc mã lần truyền thay đổi để biến một bản gửi lại thành yêu cầu mới.

Cũng không chỉ so văn bản của thông điệp nếu khác cách trình bày nhưng cùng ý nghĩa. Cách chuẩn hóa và so sánh cần được đặc tả cùng nhóm hệ thống, giữ nguyên kết quả nghiệp vụ đã xác nhận.

## 3. Tính đúng giới hạn còn được hoàn

Trong phạm vi dữ liệu của bài:

```text
Tổng đã hoàn = Tổng tiền của các giao dịch hoàn độc lập đã thành công

Số tiền còn được hoàn = Số tiền đã thanh toán − Tổng đã hoàn

Với yêu cầu mới:
  0 < số tiền yêu cầu ≤ số tiền còn được hoàn
  và số tiền phải là số nguyên.
```

Bản gửi lại của cùng yêu cầu đã thành công không được cộng vào tổng thêm lần nữa. Bản xung đột đang cần kiểm tra và yêu cầu bị từ chối vì vượt số dư không làm tăng tổng đã hoàn.

Các điều kiện cần giữ:

- Tổng tiền hoàn thành công không vượt 900.000 đồng của DH-17.
- Số còn được hoàn không âm.
- Mỗi yêu cầu đã hoàn chỉ có một lần ghi nhận tiền ra theo ý nghĩa nghiệp vụ của bài.
- Cùng mã, cùng nội dung trả lại cùng kết quả và cùng mã giao dịch đã ghi.
- Sửa nội dung của một bản gửi không được ghi đè âm thầm giao dịch cũ.

### Vì sao không kiểm tra số dư như yêu cầu mới trước khi nhận diện gửi lại?

Giả sử một yêu cầu 300.000 đồng đã thành công, sau đó các khoản hoàn khác làm số còn lại nhỏ hơn 300.000 đồng. Gửi lại cùng mã, cùng nội dung phải nhận kết quả cũ, không bị đánh giá như đang xin hoàn thêm 300.000 đồng.

Vì vậy, sau kiểm tra dữ liệu đầu vào phù hợp, phải xác định yêu cầu đã được ghi nhận hay chưa. Chỉ yêu cầu mới được xét để tạo thêm giao dịch dựa trên số còn lại. Với cùng mã khác nội dung, đi vào nhánh xung đột trước khi cân nhắc có tiền để hoàn thêm hay không.

Dữ kiện năm dòng hiện chưa tạo trường hợp số dư nhỏ hơn bản gửi lại. Ví dụ bổ sung trên giải thích cơ chế, không thay dữ liệu hoặc kết quả của tình huống chính.

## 4. Mô tả vòng đời đơn và giao dịch ở hai mức riêng

### 4.1. Vòng đời đơn từ đặt hàng đến hoàn tiền

Các nhãn trước hoàn tiền dưới đây là khung minh họa để thể hiện bối cảnh; bài không cung cấp toàn bộ chính sách đặt hàng, hủy hoặc thanh toán thất bại. Đối với DH-17, điểm bắt đầu phân tích chi tiết là **đã thanh toán và giao thành công**.

```mermaid
flowchart LR
    A[Đơn được đặt] --> B[Đã thanh toán]
    B --> C[Giao thành công]
    C -->|Có khoản hoàn hợp lệ, tổng nhỏ hơn 900.000| D[Hoàn một phần]
    D -->|Có thêm khoản hợp lệ, tổng vẫn nhỏ hơn 900.000| D
    D -->|Khoản hợp lệ làm tổng bằng 900.000| E[Hoàn toàn bộ]
    C -->|Khoản hợp lệ làm tổng bằng 900.000| E
```

Đã giao thành công không bị xóa khỏi lịch sử chỉ vì có hoàn tiền. Khi biểu diễn trạng thái tổng hợp, cần giữ khả năng hiểu cả tình trạng giao hàng lẫn tình trạng hoàn. Có thể dùng hai thuộc tính hoặc mô hình khác phù hợp; không nhất thiết ép tất cả vào một nhãn duy nhất.

Trong tình huống, sau hai khoản hoàn 300.000 và 200.000 đồng, đơn ở tình trạng **hoàn một phần**, còn được hoàn 400.000 đồng. Bản gửi lại, xung đột và yêu cầu vượt số dư không làm đơn thành hoàn toàn bộ.

### 4.2. Trạng thái từng yêu cầu/giao dịch

| Tình trạng | Ý nghĩa cần giữ |
|---|---|
| Mới tiếp nhận/chờ đánh giá. | Chưa được coi đã ghi tiền ra chỉ vì có thông điệp. |
| Thành công. | Giao dịch hợp lệ đã được xác nhận ngay theo giả định bài; có kết quả và mã giao dịch. |
| Gửi lại cùng nội dung. | Trả kết quả thành công cũ; không phải giao dịch thành công thứ hai. |
| Xung đột cần kiểm tra. | Lần gửi cùng mã khác nội dung được chuyển vận hành; chưa thực hiện thêm tiền. |
| Bị từ chối vì vượt số dư. | Yêu cầu mới không đạt giới hạn; không tạo khoản hoàn thành công. |

Không đổi HT-02 từ thành công thành thất bại vì một bản gửi khác tiền đến sau. Giao dịch gốc HT-02 vẫn thành công 200.000 đồng; **lần gửi xung đột** là điều đang cần kiểm tra.

Mô hình lưu kết quả cho yêu cầu bị từ chối, cách gửi lại sau từ chối và quyết định khi vận hành giải quyết xung đột cần được xác nhận khi áp dụng thật. Bài chỉ cho biết kết quả tại từng dòng; không tự thêm cơ chế cho sửa mã rồi thực hiện tiếp hoặc mặc định vận hành sẽ chấp thuận khoản chênh lệch.

## 5. Luồng xử lý hoàn tiền trong phạm vi bài

### 5.1. Các bước và nhánh

| Bước | Hành vi cần có | Kết quả hoặc nhánh |
|---|---|---|
| 1 | Nhận yêu cầu cùng mã đơn gốc, mã yêu cầu, nội dung và số tiền. | Giữ liên kết đủ để đối chiếu đúng đơn và yêu cầu. |
| 2 | Kiểm tra số tiền nguyên dương và dữ liệu nhận diện theo giao tiếp đã xác nhận. | Không hợp lệ thì không ghi tiền ra; không tự đổi giá trị. |
| 3 | Tìm kết quả/nội dung đã ghi cho mã yêu cầu trong phạm vi định danh. | Đã có cùng nội dung: trả kết quả cũ và cùng mã giao dịch, không hoàn thêm. |
| 4 | Nếu đã có mã nhưng nội dung khác, nhận diện xung đột. | Chuyển vận hành kiểm tra trước xử lý; giữ khoản thành công cũ, không ghi thêm tiền. |
| 5 | Với yêu cầu mới, xác định số tiền còn được hoàn từ các khoản thành công độc lập. | Nếu yêu cầu vượt số còn lại: từ chối, số dư không đổi. |
| 6 | Với yêu cầu mới đạt điều kiện, thực hiện và ghi nhận một khoản hoàn cùng kết quả. | Trong bài, giao dịch hợp lệ được xác nhận ngay. |
| 7 | Cập nhật tổng đã hoàn, số còn lại và tình trạng hoàn của đơn theo kết quả. | Nhỏ hơn tổng đã trả: hoàn một phần; bằng tổng: hoàn toàn bộ. |
| 8 | Trả kết quả có định danh và thông tin nghiệp vụ phù hợp. | Phân biệt đã thực hiện, trả kết quả cũ, xung đột và từ chối. |

Bảng không quyết định cách khóa dữ liệu, cấu trúc kho hoặc giao thức thanh toán. Nó đặc tả kết quả cần bảo vệ; nhóm hệ thống cùng nghiệp vụ tiếp tục làm rõ cách thực hiện, nhất là khi có nhiều yêu cầu đến đồng thời.

### 5.2. Đồng thời là nơi đặc tả dễ thiếu

Còn 400.000 đồng, hai yêu cầu mới độc lập cùng xin 300.000 đồng không được cùng dựa vào số dư cũ rồi đều thành công. Sau một khoản thành công 300.000 đồng, còn 100.000 đồng; yêu cầu 300.000 đồng kia không còn đủ giới hạn.

Tương tự, hai bản cùng HT-02 đến gần như đồng thời không được cùng tạo hai khoản tiền ra trước khi phát hiện trùng. Yêu cầu kiểm tra là **quyết định cho phép ghi tiền và việc ghi nhận phải bảo vệ giới hạn cùng tính duy nhất xuyên suốt xử lý**. Chỉ kiểm tra trước rồi cập nhật sau một cách không phối hợp có thể không đủ.

BA không cần chọn ngay kỹ thuật khóa hoặc giao dịch cơ sở dữ liệu, nhưng phải nêu kết quả nghiệp vụ và ca đồng thời cần kiểm chứng. Nếu hệ thống thật có trạng thái đang xử lý hoặc tiền được giữ chỗ trước xác nhận, mô hình số dư cần phân tích thêm; không lấy công thức chỉ có khoản thành công của bài để bỏ phần chưa hoàn tất đó.

## 6. Bài thực hành: đơn hàng được hoàn tiền hai lần

### Đề bài và dữ liệu

*Tình huống giả lập hoan-tien. Dùng dữ liệu và tự làm trước khi xem phần tự đối chiếu.*

Đơn **DH-17** đã thanh toán **900.000 đồng** và giao thành công. Khách được hoàn tối đa số tiền đã thanh toán. Mỗi lần trả hàng hợp lệ có một mã yêu cầu riêng. Khi gửi lại cùng mã và cùng nội dung, hệ thống trả lại kết quả đã ghi. Nếu cùng mã nhưng nội dung khác, bộ phận vận hành phải kiểm tra trước khi xử lý. Trong bài, các giao dịch hợp lệ được xác nhận ngay.

| Thứ tự nhận | Mã yêu cầu | Số tiền (đồng) | Tình huống |
|---|---|---:|---|
| 1 | HT-01 | 300.000 | Trả mặt hàng thứ nhất. |
| 2 | HT-02 | 200.000 | Trả mặt hàng thứ hai. |
| 3 | HT-02 | 200.000 | Thiết bị gửi lại do mất phản hồi. |
| 4 | HT-02 | 250.000 | Cùng mã, khác số tiền. |
| 5 | HT-03 | 400.001 | Yêu cầu mới. |

Thực hiện:

1. Vẽ vòng đời đơn từ đặt hàng đến hoàn tiền; phân biệt phần bối cảnh với phần quy tắc đã có dữ kiện.
2. Ghi rõ tình trạng đơn, trạng thái từng yêu cầu/giao dịch và số còn được hoàn sau mỗi dòng. Giữ riêng giao dịch gốc HT-02 với lần gửi xung đột.
3. Viết hai user story có thể nghiệm thu riêng: hoàn từng phần và gửi lại yêu cầu. Nêu tiêu chí bằng dữ liệu cụ thể, kể cả trường hợp biên.
4. Thử một yêu cầu mới đúng **400.000 đồng** sau năm dòng; xác định tổng, số dư và tình trạng đơn. Không cộng ca thử này vào kết quả sau năm dòng ban đầu.
5. Nếu phát hiện rủi ro ghi tiền trùng giữa sprint, chỉ ra phần bắt buộc xử lý trước khi mở luồng hoàn cho khách và phần có thể cân nhắc để sau.
6. Đề xuất bằng chứng nghiệm thu cùng cách đo sau thay đổi. Không dùng số lần nhận để tính số khoản hoàn độc lập.

Bài chưa yêu cầu tự quyết chính sách cho phép/không cho phép trả một mặt hàng cụ thể; dữ kiện đã nêu các lần trả hợp lệ. Nếu áp dụng thật, các điều kiện trả hàng, người quyết định và nguồn xác nhận cần được khảo sát, không suy từ phép tính số dư.

### Tự đối chiếu: tiền và trạng thái sau mỗi dòng

Để minh họa liên kết kết quả, gọi mã giao dịch thành công của HT-01 là **GD-01**, của HT-02 là **GD-02**. Đây là nhãn giả lập bổ sung cho việc trình bày, không phải dữ kiện về cách sinh mã của hệ thống thật.

| Dòng | Kết quả lần nhận | Trạng thái yêu cầu/giao dịch cần giữ | Tổng hoàn thành công | Còn được hoàn | Tình trạng đơn |
|---|---|---|---:|---:|---|
| Trước dòng 1 | Chưa có khoản hoàn trong dữ liệu. | DH-17 đã thanh toán, giao thành công. | 0 | 900.000 | Chưa hoàn tiền. |
| 1 | HT-01 hợp lệ, hoàn 300.000 đồng. | HT-01/GD-01 thành công. | 300.000 | 600.000 | Hoàn một phần. |
| 2 | HT-02 hợp lệ, hoàn 200.000 đồng. | HT-02/GD-02 thành công; HT-01 giữ thành công. | 500.000 | 400.000 | Hoàn một phần. |
| 3 | Trả lại kết quả đã ghi của HT-02. | Vẫn GD-02, một khoản thành công 200.000 đồng; không có giao dịch tiền mới. | 500.000 | 400.000 | Hoàn một phần. |
| 4 | Cùng HT-02 nhưng tiền 250.000 đồng: chuyển vận hành kiểm tra xung đột. | Bản gửi xung đột chưa được xử lý tiền; HT-02/GD-02 gốc vẫn thành công 200.000 đồng. | 500.000 | 400.000 | Hoàn một phần. |
| 5 | HT-03 mới, 400.001 đồng vượt số còn lại 400.000 đồng. | HT-03 bị từ chối vì vượt hạn mức; không có khoản hoàn thành công mới. | 500.000 | 400.000 | Hoàn một phần. |

Số còn được hoàn sau năm dòng lần lượt là **600.000, 400.000, 400.000, 400.000 và 400.000 đồng**. Hai khoản hoàn hợp lệ tổng **500.000 đồng**. Không cộng dòng 3 thành khoản hoàn thứ ba; không ghi thêm 50.000 hoặc 250.000 ở dòng 4 khi chưa có quyết định và dữ kiện cho phép.

Mất phản hồi ở dòng 3 không chứng minh khoản trước chưa thực hiện. Trong dữ kiện, kết quả thành công đã được ghi nên phải trả đúng kết quả đó. Dòng 5 bị từ chối không làm số dư âm một đồng và không tự đổi tiền yêu cầu về 400.000 đồng để thực hiện.

### Tự đối chiếu: ranh giới hoàn toàn bộ

Thực hiện **một ca thử tiếp theo riêng** sau trạng thái của năm dòng: còn được hoàn 400.000 đồng, gửi mã yêu cầu mới chưa được dùng, với nội dung hợp lệ và tiền đúng 400.000 đồng.

```text
Tổng đã hoàn mới = 500.000 + 400.000 = 900.000 đồng
Còn được hoàn = 900.000 − 900.000 = 0 đồng
Tình trạng hoàn của DH-17 = hoàn toàn bộ
```

Ca mới đúng giới hạn được phép; ca 400.001 đồng bị từ chối. Đây là cặp kiểm tra dấu `≤`, không chỉ so sánh một khoản nhỏ với số dư lớn. Mã mới của ca thử phải được phân biệt với HT-03; bài chưa quy định gửi lại một mã đã bị từ chối rồi sửa nội dung được xử lý thế nào.

Sau hoàn toàn bộ, bản gửi lại cùng mã/nội dung của khoản đã thành công vẫn trả kết quả cũ mà không ghi thêm tiền. Một yêu cầu mới nguyên dương không được vượt số còn lại bằng 0. Không biến số tiền 0 thành một giao dịch hoàn mới để vượt điều kiện nguyên dương.

## 7. Hai user story có thể nghiệm thu riêng

User story diễn đạt nhu cầu người dùng, không thay toàn bộ quy tắc hoặc tiêu chí. Hai story dưới đây có phạm vi nghiệm thu riêng; khi phát hành luồng tiền thật, tính không hoàn trùng và giới hạn tổng vẫn phải được bảo vệ cùng nhau.

### Story 1 — Hoàn từng phần trong giới hạn

> Là người vận hành xử lý trả hàng, tôi muốn hoàn số tiền hợp lệ của từng yêu cầu độc lập trong số còn được hoàn để khách nhận đúng khoản được hoàn mà tổng không vượt số đã thanh toán.

Các tiêu chí:

| Điều kiện ban đầu | Thao tác | Kết quả chấp nhận |
|---|---|---|
| DH-17 đã thanh toán 900.000 đồng, giao thành công, chưa hoàn. | Gửi HT-01 hợp lệ 300.000 đồng. | Một giao dịch thành công 300.000 đồng; còn 600.000 đồng; đơn hoàn một phần. |
| Sau HT-01, còn 600.000 đồng. | Gửi HT-02 hợp lệ 200.000 đồng. | Một giao dịch thành công 200.000 đồng; tổng 500.000 đồng; còn 400.000 đồng. |
| Còn 400.000 đồng. | Gửi yêu cầu mới 400.001 đồng. | Báo vượt hạn mức, không ghi tiền ra; tổng/số dư không đổi. |
| Còn 400.000 đồng. | Gửi mã mới hợp lệ đúng 400.000 đồng. | Ghi một khoản 400.000 đồng; số dư 0; đơn hoàn toàn bộ. |
| Một yêu cầu mới có tiền 0, âm hoặc phần lẻ. | Gửi để xử lý. | Không tạo khoản hoàn; không tự đổi/làm tròn tiền để tiếp tục. |

Ca đồng thời phải bảo vệ tổng giới hạn: hai mã mới độc lập không được cùng dùng một số dư cũ để tạo tổng vượt 900.000 đồng. Thiết kế cụ thể cần được nhóm hệ thống xác định, nhưng tiêu chí không vượt tổng là bắt buộc trong phạm vi hành vi.

### Story 2 — Gửi lại mà không ghi tiền thêm

> Là người gửi yêu cầu hoàn khi thiết bị mất phản hồi, tôi muốn gửi lại cùng mã/nội dung và nhận lại kết quả đã ghi để biết kết quả mà không làm khách nhận tiền trùng.

Các tiêu chí:

| Điều kiện ban đầu | Thao tác | Kết quả chấp nhận |
|---|---|---|
| HT-02 đã hoàn thành công 200.000 đồng. | Gửi lại HT-02 cùng nội dung 200.000 đồng. | Cùng kết quả, cùng mã GD-02, chỉ một lần ghi nhận tiền ra cho HT-02; số còn lại 400.000 đồng. |
| HT-02 đã thành công 200.000 đồng. | Gửi HT-02 với 250.000 đồng. | Nhận diện xung đột; vận hành phải kiểm tra trước xử lý; giao dịch gốc không bị ghi đè, không thêm tiền ra. |
| Hai bản cùng yêu cầu/nội dung được tiếp nhận gần nhau. | Xử lý theo điều kiện kiểm tra đã xác định. | Chỉ một giao dịch tiền ra được ghi nhận cho yêu cầu; các bản nhận được liên kết, không nhân đôi khoản hoàn. |
| Số dư đã giảm sau các khoản khác, nhưng yêu cầu cũ thành công còn được nhận diện. | Gửi lại đúng mã/nội dung cũ. | Trả kết quả cũ thay vì coi là một khoản hoàn mới; không kiểm tra để trừ tiền thêm lần nữa. |

Mức độ lưu lịch sử, thời hạn giữ định danh, quy tắc lỗi dữ liệu nhận diện và các loại xung đột cần được làm rõ khi áp dụng thật. Không tự đặt thời hạn xóa kết quả khiến bản gửi lại được coi là mới mà chưa phân tích tác động.

### Nghiệm thu riêng không có nghĩa có thể mở luồng thiếu bảo vệ

Story 1 tập trung vào tính tiền và trạng thái cho yêu cầu độc lập. Story 2 tập trung vào gửi lại/xung đột. Có thể chuẩn bị và chạy các nhóm ca riêng, nhưng người dùng thật có thể gửi lại ngay lần đầu vận hành. Không được mở luồng hoàn tiền nếu hành vi ghi tiền hai lần chưa được ngăn và kiểm chứng.

## 8. Phần nào bắt buộc trước phát hành khi phát hiện rủi ro giữa sprint?

Nếu nhóm phát hiện hai bản cùng HT-02 có thể tạo hai khoản tiền ra, cần xem đây là sai lệch trực tiếp với quy tắc của luồng. Không gắn nhãn “cải tiến sau” chỉ vì story gửi lại nằm ở sprint khác.

Trước khi mở luồng hoàn cho khách, phải có bằng chứng bảo vệ:

- Không ghi tiền thêm cho cùng mã/cùng nội dung; trả đúng kết quả và cùng mã giao dịch đã ghi.
- Cùng mã/khác nội dung chưa được xử lý thêm tiền trước kiểm tra xung đột.
- Yêu cầu mới không vượt số còn lại, kể cả đường xử lý đồng thời có liên quan.
- Tổng và số dư/trạng thái không bị cập nhật khác với kết quả tiền thực sự; có liên kết đủ để đối chiếu.

Có thể cân nhắc tách **phần tra cứu lịch sử cho nhân viên và cảnh báo** sang đợt sau nếu việc trì hoãn không làm thiếu nguồn nhận diện, kết quả đã ghi, khả năng đối soát cần thiết hoặc các điều kiện phát hành đã xác nhận. Một màn hình lịch sử nâng cao khác với dữ liệu cốt lõi phải giữ để trả kết quả cũ.

Nhánh xung đột có thể cần vận hành kiểm tra mà chưa có một màn hình chuyên dụng, nhưng phải có cách nhận diện, giữ an toàn và chuyển trách nhiệm trong phạm vi được phép. Không trì hoãn chính việc phát hiện xung đột hoặc để tự thực hiện tiền rồi cảnh báo sau.

BA ghi rủi ro, tác động, các lựa chọn và điều kiện chưa đạt; phối hợp người có thẩm quyền về sản phẩm, nghiệp vụ, thực hiện và phát hành theo tổ chức. Nếu không kịp bảo vệ, cần xem lại phạm vi, thời điểm hoặc cách mở luồng qua đúng cơ chế. Một mốc sprint không cho phép vi phạm quy tắc tiền.

## 9. Bằng chứng nghiệm thu và cách đo sau thay đổi

### Bằng chứng theo từng khẳng định

| Khẳng định | Bằng chứng cần có trong môi trường phù hợp |
|---|---|
| Hai khoản độc lập tổng 500.000 đồng. | Mã DH-17, HT-01/HT-02, giao dịch thành công, số tiền và số dư sau từng bước. |
| Bản gửi lại không tạo tiền thêm. | Cùng mã/nội dung, kết quả trả lại và cùng mã giao dịch; nguồn ghi tiền ra chỉ một lần cho HT-02. |
| Xung đột không tự thực hiện. | Lần gửi HT-02 250.000 đồng được nhận diện, có chuyển kiểm tra; giao dịch gốc và số dư giữ nguyên. |
| Vượt một đồng bị chặn. | Mã mới 400.001 đồng, số còn lại 400.000 đồng, kết quả từ chối và không có khoản tiền mới. |
| Đúng số dư chuyển hoàn toàn bộ. | Ca riêng mã mới 400.000 đồng, tổng bằng 900.000 đồng, còn 0 và trạng thái tương ứng. |
| Xử lý đồng thời giữ giới hạn và tính duy nhất. | Bài kiểm tra gửi đồng thời, các mã liên kết và nguồn tiền/trạng thái đủ đối chiếu, không chỉ ảnh phản hồi. |

Ghi bản yêu cầu, bản giải pháp, môi trường, dữ liệu, điều kiện chạy, thời điểm, kết quả mong đợi/thực tế và người thực hiện theo phân công. Không dùng dữ liệu khách thật ngoài mục đích; dùng giả lập khi đủ cho kiểm tra.

Chỉ thấy một thông báo “thành công” chưa chứng minh tiền chỉ ghi một lần. Chỉ thấy cùng tổng trên màn hình cũng chưa đủ nếu nguồn hạch toán/giao dịch có bản trùng hoặc dữ liệu chưa cập nhật. Nguồn đối chiếu kết quả tiền phải được xác nhận trong hệ thống thật; bài không tự quy định một kiến trúc thanh toán.

### Đo sau thay đổi

Có thể theo dõi các câu hỏi sau, với kỳ, nguồn, đơn vị đếm và người phụ trách được chốt trước:

- Có yêu cầu nghiệp vụ nào được ghi tiền ra thành công nhiều hơn một lần không? Phân biệt số yêu cầu bị ảnh hưởng với số bản gửi lại.
- Có đơn nào tổng hoàn vượt số đã thanh toán hoặc số dư âm không?
- Có bao nhiêu bản gửi lại được nhận diện và trả đúng kết quả cũ, theo nguồn đủ kiểm chứng?
- Xung đột nào còn đang chờ kiểm tra, tồn tại bao lâu và ai xử lý?
- Người dùng mất bao nhiêu công sức để biết kết quả khi không nhận được phản hồi?

Không dùng việc ít bản gửi lại hơn làm bằng chứng duy nhất về an toàn: có thể kênh gửi lại bị hỏng hoặc không được ghi. Không báo tỷ lệ có mẫu số 0 là 0% nếu chỉ số chưa xác định. Luôn công bố phạm vi, số lượng và thiếu dữ liệu, không tuyên bố không còn lỗi ở mọi hoàn cảnh chỉ vì các ca mẫu đã đạt.

## 10. Tự đánh giá và điều kiện không thể bù bằng điểm

Bài thực hành dùng bốn tiêu chí; mỗi tiêu chí cho **0 điểm nếu thiếu, 1 điểm nếu có nhưng chưa đủ bằng chứng, 2 điểm nếu kiểm tra lại được**. Với tiêu chí chưa đạt tối đa, người chấm ghi rõ ít nhất một điểm cần sửa.

| Tiêu chí | Bằng chứng để đối chiếu |
|---|---|
| 1. Xác định đúng nhu cầu, phạm vi, tác nhân và người ra quyết định. | Tách hoàn tiền/phân công vận hành, nguồn quy tắc và quyền cần xác nhận; không tự gán quyền thiếu căn cứ. |
| 2. Quy tắc và mô hình nhất quán với dữ liệu, kể cả biên. | Năm số dư đúng, giao dịch gốc không bị đổi, ca 400.001 bị chặn và 400.000 được xử lý trong ca riêng. |
| 3. Truy vết yêu cầu đến ca nghiệm thu và bằng chứng thực tế. | Hai story, tiêu chí, mã yêu cầu/giao dịch và nguồn ghi tiền; phân biệt đáp án với kết quả kiểm tra giải pháp. |
| 4. Giải thích lựa chọn, rủi ro còn lại và cách đo sau thay đổi. | Phân định điều bắt buộc trước mở luồng, phần lịch sử/cảnh báo có thể dời và trách nhiệm theo dõi. |

Không chấp nhận lời giải cho phép **hoàn tiền trùng**, gộp nhầm khách, thông báo giao hàng hai lần hoặc duyệt sai thẩm quyền dù tổng điểm cao. Các loại lỗi khác được nêu là điều kiện bảo vệ chung của bộ thực hành; không có nghĩa phải thêm luồng giao hàng hoặc duyệt phiếu vào lời giải DH-17.

Với lỗi hoàn trùng trong bài này, cần sửa quy tắc/luồng cùng cách thực thi rồi chạy lại đúng ca đã để lọt, kể cả ca đồng thời khi liên quan. Điểm đánh giá không thay bằng chứng khoản hoàn chỉ ghi một lần và không vượt số còn được hoàn.