# Thiết kế hộp đen, hộp trắng và dựa trên kinh nghiệm

Thiết kế kiểm thử là quá trình chuyển yêu cầu, quy tắc nghiệp vụ và rủi ro thành những phép thử có thể thực hiện và đánh giá được. Một test case tốt xác định rõ điều kiện ban đầu, dữ liệu đầu vào, hành động, kết quả mong đợi và yêu cầu hoặc rủi ro mà nó kiểm chứng. Chất lượng thiết kế không được đo bằng số lượng test case đơn thuần, mà bằng khả năng phát hiện lỗi quan trọng với phạm vi bao phủ có lý do rõ ràng.

Ba cách tiếp cận thường dùng là **thiết kế hộp đen**, **thiết kế hộp trắng** và **thiết kế dựa trên kinh nghiệm**. Mỗi cách nhìn hệ thống từ một nguồn thông tin khác nhau. Hộp đen tập trung vào hành vi được đặc tả; hộp trắng tập trung vào cấu trúc bên trong; cách tiếp cận dựa trên kinh nghiệm khai thác hiểu biết của người kiểm thử, lịch sử lỗi và những tình huống dễ bị bỏ sót. Có thể kết hợp cả ba trong cùng một dự án hoặc thậm chí trong cùng một nhóm test case.

Sau bài học, người học có thể:

- Phân biệt ba cách tiếp cận và chọn cách phù hợp với mục tiêu kiểm thử.
- Dùng phân lớp tương đương, phân tích giá trị biên, bảng quyết định và chuyển trạng thái để thiết kế kiểm thử hộp đen.
- Đọc cấu trúc điều khiển và luồng dữ liệu để thiết kế kiểm thử hộp trắng.
- Dùng dự đoán lỗi, checklist và kiểm thử thăm dò một cách có chủ đích.
- Kết hợp các kỹ thuật, ưu tiên theo rủi ro và truy vết test case về yêu cầu.

## 1. Ba cách tiếp cận nhìn hệ thống từ đâu?

| Cách tiếp cận | Cơ sở thiết kế | Câu hỏi trọng tâm | Thường hữu ích khi |
|---|---|---|---|
| Hộp đen (black-box) | Yêu cầu, đặc tả, quy tắc nghiệp vụ, hợp đồng API và hành vi quan sát được | Với đầu vào và trạng thái này, hệ thống phải làm gì? | Kiểm thử chức năng, API, tích hợp, chấp nhận và xác minh quy tắc nghiệp vụ |
| Hộp trắng (white-box) | Mã nguồn, thiết kế chi tiết, luồng điều khiển và luồng dữ liệu | Những câu lệnh, nhánh, điều kiện hoặc đường đi nào cần được thực thi? | Kiểm thử đơn vị, thành phần, logic phức tạp và các nhánh có rủi ro cao |
| Dựa trên kinh nghiệm (experience-based) | Kiến thức miền nghiệp vụ, kinh nghiệm kiểm thử, lỗi từng gặp, heuristic và quan sát trong khi chạy thử | Điều gì có thể sai dù đặc tả hoặc bộ test hiện tại chưa đề cập? | Yêu cầu chưa đầy đủ, sản phẩm phức tạp, lỗi khó dự đoán và kiểm thử thăm dò |

### 1.1. Thiết kế hộp đen

Người kiểm thử xem hệ thống như một hộp nhận đầu vào và tạo ra đầu ra. Họ không cần biết mã nguồn được viết thế nào để suy ra hành vi cần kiểm chứng. Nguồn thông tin có thể là tài liệu yêu cầu, user story, tiêu chí chấp nhận, quy tắc nghiệp vụ, hợp đồng API hoặc mô tả giao diện.

Ví dụ, yêu cầu “sau năm lần nhập sai mật khẩu liên tiếp, tài khoản bị khóa trong 15 phút” cho phép thiết kế test case từ số lần nhập sai, trạng thái tài khoản và thời điểm thử đăng nhập. Người kiểm thử có thể xác minh hành vi qua giao diện hoặc API mà không cần biết hệ thống lưu bộ đếm trong bộ nhớ, cơ sở dữ liệu hay một dịch vụ riêng.

Ưu điểm của hộp đen là bám sát góc nhìn người dùng và yêu cầu. Cách này giúp phát hiện thiếu sót trong chức năng, dữ liệu, quy tắc nghiệp vụ và hợp đồng giữa các hệ thống. Giới hạn của nó là một bộ test có kết quả đầu ra đúng vẫn có thể chưa đi qua một nhánh mã quan trọng. Vì vậy, kiểm thử hộp đen không tự chứng minh rằng cấu trúc bên trong đã được bao phủ đầy đủ.

### 1.2. Thiết kế hộp trắng

Người kiểm thử sử dụng hiểu biết về cấu trúc bên trong để tạo dữ liệu và đường thực thi phù hợp. Họ có thể xem mã nguồn, sơ đồ thiết kế, điều kiện rẽ nhánh, vòng lặp, lời gọi hàm và cách dữ liệu được tạo, thay đổi hoặc sử dụng.

Ví dụ, mã đăng nhập có nhánh xử lý tài khoản không tồn tại, nhánh tài khoản đang bị khóa, nhánh hết hạn khóa, nhánh mật khẩu sai và nhánh mật khẩu đúng. Thiết kế hộp trắng đặt mục tiêu thực thi các nhánh đó và kiểm tra tác động của chúng lên bộ đếm số lần sai cũng như thời điểm mở khóa.

Hộp trắng giúp phát hiện nhánh chưa được chạy, điều kiện xử lý sai, biến bị cập nhật không đúng hoặc lỗi chỉ xuất hiện trong một đường thực thi. Tuy nhiên, đạt độ bao phủ mã cao không đồng nghĩa chức năng đáp ứng đúng yêu cầu. Một test có thể chạy qua mọi câu lệnh nhưng vẫn không kiểm tra đúng kết quả nghiệp vụ, thông báo hoặc trải nghiệm người dùng.

### 1.3. Thiết kế dựa trên kinh nghiệm

Người kiểm thử dùng kiến thức và phán đoán để xác định những trường hợp có khả năng gây lỗi. Nguồn kinh nghiệm có thể đến từ lỗi sản xuất trước đây, hiểu biết về người dùng, đặc điểm công nghệ, những điểm mơ hồ trong yêu cầu hoặc hành vi bất thường quan sát được khi khám phá sản phẩm.

Ví dụ, ngoài các trường hợp đăng nhập đúng và sai đã nêu trong yêu cầu, người kiểm thử có thể thử gửi hai yêu cầu đăng nhập sai gần như đồng thời, đổi múi giờ máy khách, gửi lại yêu cầu sau khi trình duyệt quay lại trang cũ hoặc dùng tên đăng nhập có khoảng trắng ở đầu và cuối. Các tình huống này thường bộc lộ lỗi đồng bộ, xử lý thời gian, chuẩn hóa dữ liệu hoặc quản lý phiên.

Ưu điểm là có thể phát hiện vấn đề mà đặc tả chưa dự đoán. Điểm hạn chế là kết quả phụ thuộc vào năng lực và góc nhìn của người kiểm thử; nếu không ghi lại giả thuyết, dữ liệu và kết quả, việc lặp lại hoặc chuyển giao sẽ khó khăn. Vì vậy, kinh nghiệm cần được chuyển thành checklist, ghi chú thăm dò và test hồi quy khi phát hiện lỗi.

Ba cách tiếp cận không phải ba cấp độ chất lượng và cũng không tương ứng với ba công cụ riêng biệt. Một test tự động có thể là hộp đen nếu nó chỉ kiểm tra hợp đồng API; một test thủ công có thể là hộp trắng nếu người kiểm thử chủ động chọn dữ liệu để thực thi một nhánh cụ thể. Việc phân loại phụ thuộc vào **cơ sở dùng để thiết kế test**, không phụ thuộc vào test được chạy thủ công hay tự động.

## 2. Dùng một yêu cầu chung để thiết kế kiểm thử

Xét ví dụ minh họa về chức năng đăng nhập. Các quy tắc của ví dụ được giả định rõ như sau:

1. Người dùng có tài khoản hợp lệ và nhập đúng mật khẩu thì đăng nhập thành công.
2. Mỗi lần nhập sai mật khẩu làm tăng bộ đếm số lần sai liên tiếp.
3. Khi lần nhập sai thứ năm xảy ra, tài khoản bị khóa trong 15 phút.
4. Trong thời gian khóa, mọi lần đăng nhập đều bị từ chối, kể cả khi mật khẩu đúng.
5. Khi thời điểm hiện tại bằng hoặc lớn hơn `lockedUntil`, thời gian khóa đã hết và người dùng có thể đăng nhập lại.
6. Đăng nhập thành công đặt bộ đếm số lần sai về 0.
7. Tên đăng nhập không tồn tại và mật khẩu sai của một tài khoản tồn tại dùng cùng thông báo lỗi công khai để tránh tiết lộ tài khoản có tồn tại hay không.

Trong ví dụ này, `failedAttempts` là số lần nhập sai liên tiếp trước lần thử hiện tại; `lockedUntil` là thời điểm kết thúc khóa hoặc rỗng nếu tài khoản không bị khóa. Mốc hết hạn được tính theo đồng hồ phía máy chủ. Quy tắc này giúp test case có kết quả rõ ràng, đặc biệt tại thời điểm đúng bằng `lockedUntil`.

## 3. Thiết kế hộp đen từ hành vi được yêu cầu

Hộp đen thường bắt đầu bằng việc phân tích đầu vào, trạng thái và kết quả quan sát được. Không nhất thiết áp dụng mọi kỹ thuật cho mọi chức năng. Hãy chọn kỹ thuật phù hợp với hình dạng của quy tắc: dữ liệu có nhóm tương đương thì dùng phân lớp; có ngưỡng thì kiểm tra biên; có nhiều điều kiện kết hợp thì dùng bảng quyết định; có trạng thái và sự kiện làm thay đổi trạng thái thì dùng chuyển trạng thái.

### 3.1. Phân lớp tương đương

Phân lớp tương đương chia miền đầu vào thành các nhóm mà các giá trị trong cùng nhóm được kỳ vọng xử lý giống nhau. Thay vì thử mọi giá trị, người kiểm thử chọn một hoặc vài đại diện có ý nghĩa trong mỗi nhóm. Cần phân biệt lớp hợp lệ và không hợp lệ; với những quy tắc có nhiều chiều dữ liệu, mỗi chiều có thể có các lớp riêng.

Với chức năng đăng nhập, có thể phân lớp như sau:

| Chiều dữ liệu hoặc trạng thái | Các lớp tương đương tiêu biểu | Hướng kiểm tra |
|---|---|---|
| Tên đăng nhập | Tài khoản tồn tại; tài khoản không tồn tại; rỗng; sai định dạng | Xác minh xử lý tài khoản và thông báo phù hợp |
| Mật khẩu | Đúng; sai; rỗng; có ký tự Unicode hoặc khoảng trắng | Xác minh xác thực và quy tắc chuẩn hóa đã đặc tả |
| Trạng thái khóa | Không khóa; đang khóa; đã hết hạn khóa | Xác minh quyết định cho phép hoặc từ chối đăng nhập |
| Bộ đếm lỗi trước lần thử | Từ 0 đến 3; bằng 4; đã ở trạng thái khóa | Xác minh tăng bộ đếm và thời điểm kích hoạt khóa |

Không nên coi mọi giá trị trong một lớp là chắc chắn giống nhau nếu có quy tắc khác làm thay đổi kết quả. Chẳng hạn, mật khẩu đúng của tài khoản đang bị khóa vẫn phải bị từ chối theo quy tắc số 4. Vì vậy, lớp “mật khẩu đúng” cần được kết hợp với lớp trạng thái tài khoản khi thiết kế test case.

Phân lớp tương đương giảm số lượng dữ liệu cần thử, nhưng không thay thế việc phân tích giá trị biên. Những lỗi lệch một đơn vị thường nằm ngay tại ranh giới giữa hai lớp.

### 3.2. Phân tích giá trị biên

Phân tích giá trị biên tập trung vào giá trị tại ranh giới, ngay dưới ranh giới và ngay trên ranh giới. Kỹ thuật này đặc biệt hữu ích khi quy tắc có ngưỡng số lượng, độ dài, dung lượng, thời gian hoặc giới hạn số lần thao tác.

Với yêu cầu khóa sau năm lần nhập sai, bộ đếm có ranh giới tại 5. Các trường hợp quan trọng gồm:

- Trước lần thử hiện tại có 3 lần sai; nhập sai lần nữa tạo thành lần thứ 4: tài khoản vẫn chưa bị khóa.
- Trước lần thử hiện tại có 4 lần sai; nhập sai lần nữa tạo thành lần thứ 5: tài khoản phải bị khóa.
- Khi đã bị khóa, thử đăng nhập tại thời điểm `lockedUntil - 1` đơn vị thời gian nhỏ nhất mà hệ thống hỗ trợ: vẫn bị từ chối.
- Thử đúng tại `lockedUntil`: thời gian khóa đã hết theo quy tắc `now >= lockedUntil`.
- Thử sau `lockedUntil`: có thể đăng nhập nếu thông tin xác thực hợp lệ.

Đơn vị thời gian cần phù hợp với độ chính xác của hệ thống. Nếu ứng dụng lưu thời điểm đến mili giây thì có thể thử `T - 1 ms`, `T` và `T + 1 ms`. Nếu hệ thống chỉ hỗ trợ độ chính xác đến giây, hãy dùng giây làm đơn vị. Không nên ghi một mốc biên mơ hồ như “gần 15 phút”.

Với giới hạn có hai phía, chẳng hạn trường nhập nhận độ dài từ 8 đến 64 ký tự, các giá trị điển hình là 7, 8, 9, 63, 64 và 65 ký tự. Với ngưỡng chỉ có một phía, hãy kiểm tra ngay dưới, đúng tại và ngay trên ngưỡng. Giá trị biên phải được xác định từ đặc tả, bao gồm việc giới hạn có tính bao hàm hay không.

### 3.3. Bảng quyết định

Bảng quyết định biểu diễn các tổ hợp điều kiện và hành động tương ứng. Kỹ thuật này phù hợp khi kết quả phụ thuộc vào nhiều điều kiện nghiệp vụ, đặc biệt khi thứ tự ưu tiên giữa các điều kiện có ý nghĩa.

Bảng dưới đây dùng các điều kiện: tài khoản có tồn tại, tài khoản còn trong thời gian khóa, mật khẩu đúng và số lần sai trước lần thử hiện tại đã là 4 hay chưa. Dấu “—” nghĩa là điều kiện đó không ảnh hưởng đến quy tắc trong cột tương ứng.

| Điều kiện / Hành động | R1 | R2 | R3 | R4 | R5 |
|---|---:|---:|---:|---:|---:|
| Tài khoản tồn tại? | Không | Có | Có | Có | Có |
| Đang trong thời gian khóa? | — | Có | Không | Không | Không |
| Mật khẩu đúng? | — | — | Không | Không | Có |
| Bộ đếm trước lần thử bằng 4? | — | — | Không | Có | — |
| **Hành động mong đợi** | Từ chối, thông báo chung | Từ chối | Tăng bộ đếm, chưa khóa | Tăng bộ đếm và khóa 15 phút | Đăng nhập, đặt bộ đếm về 0 |

Bảng cho thấy điều kiện khóa đang có hiệu lực được xét trước mật khẩu. Khi tài khoản đang khóa, mật khẩu đúng cũng không làm đăng nhập thành công. Hai quy tắc R3 và R4 tách nhau tại ngưỡng bộ đếm: R3 chưa chạm ngưỡng, R4 tạo ra lần sai thứ năm.

Khi lập bảng quyết định cho yêu cầu thực tế, cần rà soát các tổ hợp bị bỏ sót, tổ hợp không thể xảy ra và những điều kiện có thể rút gọn. Không nên tạo một cột cho mọi tổ hợp nhị phân nếu nhiều tổ hợp không hợp lệ hoặc dẫn đến cùng hành động. Tuy nhiên, việc rút gọn phải có căn cứ từ quy tắc, không được xóa mất trường hợp rủi ro.

### 3.4. Kiểm thử chuyển trạng thái

Kiểm thử chuyển trạng thái xem hệ thống như một tập hợp trạng thái và sự kiện làm thay đổi trạng thái. Một test case kiểm tra trạng thái ban đầu, sự kiện, trạng thái kế tiếp và kết quả quan sát được. Kỹ thuật này hữu ích cho quy trình đăng nhập, giỏ hàng, đơn hàng, thanh toán, đăng ký, phiên làm việc và quy trình phê duyệt.

Với ví dụ đăng nhập, có thể mô hình hóa hai trạng thái chính:

- `ACTIVE`: tài khoản không ở trong thời gian khóa.
- `LOCKED`: thời điểm hiện tại nhỏ hơn `lockedUntil`.

| Trạng thái hiện tại | Sự kiện / Điều kiện | Trạng thái kế tiếp | Kết quả mong đợi |
|---|---|---|---|
| ACTIVE | Mật khẩu đúng | ACTIVE | Đăng nhập thành công, bộ đếm về 0 |
| ACTIVE | Mật khẩu sai, số lần sai sau cập nhật nhỏ hơn 5 | ACTIVE | Từ chối, tăng bộ đếm |
| ACTIVE | Mật khẩu sai, số lần sai sau cập nhật bằng 5 | LOCKED | Từ chối, đặt `lockedUntil` bằng hiện tại cộng 15 phút |
| LOCKED | Thử đăng nhập trước `lockedUntil` | LOCKED | Từ chối, không xác thực thành công |
| LOCKED | Thời điểm hiện tại bằng hoặc sau `lockedUntil` | ACTIVE | Hết khóa; tiếp tục xử lý thông tin xác thực |

Sơ đồ trạng thái rút gọn:

```mermaid
stateDiagram-v2
    [*] --> ACTIVE
    ACTIVE --> ACTIVE: Đăng nhập đúng / đặt bộ đếm = 0
    ACTIVE --> ACTIVE: Sai mật khẩu, số lần sai < 5
    ACTIVE --> LOCKED: Sai mật khẩu lần thứ 5
    LOCKED --> LOCKED: Thử trước lockedUntil
    LOCKED --> ACTIVE: now >= lockedUntil
```

Để kiểm thử đầy đủ hơn, có thể xem xét bao phủ từng trạng thái, từng chuyển tiếp và các chuỗi chuyển tiếp. Chỉ kiểm tra mỗi trạng thái một lần là chưa đủ: lỗi có thể nằm ở một chuyển tiếp cụ thể hoặc ở thứ tự sự kiện. Ví dụ, hệ thống có thể xử lý đúng trạng thái `LOCKED` khi vừa khóa nhưng sai khi thời gian khóa đã hết.

### 3.5. Từ kỹ thuật đến test case có thể thực hiện

Các kỹ thuật hộp đen tạo ra những trường hợp cần kiểm tra. Khi chuyển thành test case, hãy ghi rõ dữ liệu và trạng thái trước khi chạy để người khác có thể tái tạo kết quả.

| ID | Yêu cầu | Kỹ thuật chính | Tiền điều kiện và dữ liệu | Kết quả mong đợi |
|---|---|---|---|---|
| TC-LOGIN-001 | R1, R6 | Phân lớp tương đương | Tài khoản hợp lệ; bộ đếm đang là 2; nhập đúng mật khẩu | Đăng nhập thành công; bộ đếm về 0 |
| TC-LOGIN-002 | R2 | Phân lớp tương đương | Tài khoản hợp lệ; bộ đếm là 3; nhập sai mật khẩu | Bị từ chối; bộ đếm thành 4; chưa khóa |
| TC-LOGIN-003 | R2, R3 | Giá trị biên, bảng quyết định | Tài khoản hợp lệ; bộ đếm là 4; nhập sai mật khẩu | Bị từ chối; bộ đếm thành 5; `lockedUntil` bằng thời điểm hiện tại cộng 15 phút |
| TC-LOGIN-004 | R4 | Bảng quyết định, chuyển trạng thái | Tài khoản đang khóa; nhập đúng mật khẩu trước `lockedUntil` | Bị từ chối; trạng thái vẫn là `LOCKED` |
| TC-LOGIN-005 | R5 | Giá trị biên, chuyển trạng thái | Tài khoản đang khóa; thời điểm hiện tại đúng bằng `lockedUntil`; nhập đúng mật khẩu | Hết khóa; đăng nhập thành công; bộ đếm về 0 |
| TC-LOGIN-006 | R5 | Giá trị biên, chuyển trạng thái | Tài khoản đang khóa; thời điểm hiện tại sau `lockedUntil`; nhập sai mật khẩu | Hết khóa; lần sai mới được tính là lần đầu, bộ đếm thành 1 |
| TC-LOGIN-007 | R7 | Phân lớp tương đương | Thử với tên đăng nhập không tồn tại | Thông báo công khai giống trường hợp tài khoản tồn tại nhưng mật khẩu sai |
| TC-LOGIN-008 | R4, R5 | Giá trị biên | Với mỗi lần thiết lập tài khoản đang khóa độc lập, nhập đúng mật khẩu tại `lockedUntil - 1 ms`, `lockedUntil` hoặc `lockedUntil + 1 ms` nếu hệ thống hỗ trợ mili giây | Trước mốc thì bị từ chối; tại và sau mốc thì đăng nhập thành công |

Các test case trên là ví dụ thiết kế, không phải toàn bộ bộ kiểm thử cần có cho một hệ thống xác thực thực tế. Khi triển khai, cần bổ sung ID yêu cầu thật, môi trường, tài khoản thử, dữ liệu kiểm soát thời gian và kết quả thực thi. Nếu một test case kiểm tra nhiều quy tắc, hãy ghi tất cả ID liên quan để truy vết hai chiều.

## 4. Thiết kế hộp trắng từ cấu trúc bên trong

Thiết kế hộp trắng bắt đầu sau khi đã hiểu luồng điều khiển và cách dữ liệu thay đổi. Mục tiêu không chỉ là làm cho mã được chạy, mà là chọn dữ liệu khiến các nhánh quan trọng thực thi và xác minh trạng thái sau mỗi đường đi.

Ví dụ giả mã cho logic đăng nhập:

```text
function login(user, password, now):
    if user is null:
        return genericFailure

    if user.lockedUntil is not null and now < user.lockedUntil:
        return genericFailure

    if user.lockedUntil is not null and now >= user.lockedUntil:
        user.failedAttempts = 0
        user.lockedUntil = null

    if password does not match user.passwordHash:
        user.failedAttempts = user.failedAttempts + 1

        if user.failedAttempts >= 5:
            user.lockedUntil = now + 15 minutes
            return genericFailure

        return genericFailure

    user.failedAttempts = 0
    return success
```

Đây là giả mã để minh họa điểm cần kiểm tra, không phải cách triển khai bảo mật hoàn chỉnh. Trong hệ thống thật, việc xác minh mật khẩu, lưu bộ đếm và cập nhật thời điểm khóa cần được thực hiện an toàn, nhất quán và phù hợp với kiến trúc.

### 4.1. Bao phủ câu lệnh

Bao phủ câu lệnh (statement coverage) đo tỷ lệ câu lệnh có thể thực thi đã được chạy ít nhất một lần. Nếu một câu lệnh cập nhật bộ đếm chưa từng được thực thi, bộ test chưa bao phủ câu lệnh đó.

Chỉ số này hữu ích để tìm đoạn mã chưa được chạy, nhưng không chứng minh mọi kết quả của điều kiện đã được kiểm tra. Một test có thể chạy qua câu lệnh trong nhánh `if` mà chưa từng chạy nhánh `else`.

### 4.2. Bao phủ nhánh hoặc quyết định

Bao phủ nhánh (branch coverage) kiểm tra mỗi kết quả của quyết định điều khiển đã được thực thi. Với một câu lệnh `if`, thông thường cần có ít nhất một lần điều kiện đúng và một lần điều kiện sai. Với ví dụ đăng nhập, cần có dữ liệu để đi qua cả hai kết quả của các quyết định như `user is null`, điều kiện đang khóa và điều kiện mật khẩu đúng/sai.

Bao phủ nhánh thường cung cấp thông tin tốt hơn bao phủ câu lệnh vì nó buộc kiểm thử đi qua cả hai hướng của một quyết định. Tuy nhiên, nó vẫn không đảm bảo mọi tổ hợp của các điều kiện con đã được kiểm tra.

### 4.3. Bao phủ điều kiện và MC/DC

Bao phủ điều kiện (condition coverage) yêu cầu mỗi điều kiện nguyên tử trong một biểu thức logic nhận cả giá trị đúng và sai ít nhất một lần. Xét biểu thức:

```text
user.lockedUntil is not null AND now < user.lockedUntil
```

Biểu thức gồm hai điều kiện con. Bộ test cần tạo tình huống để điều kiện thứ nhất đúng và sai, đồng thời điều kiện thứ hai đúng và sai trong các lần đánh giá phù hợp. Do ngôn ngữ lập trình có thể dùng đánh giá ngắn mạch, cần thiết kế dữ liệu cẩn thận để điều kiện phía sau thực sự được đánh giá.

MC/DC (Modified Condition/Decision Coverage) yêu cầu chứng minh mỗi điều kiện con có thể tự làm thay đổi kết quả của toàn bộ quyết định trong khi các điều kiện còn lại được giữ phù hợp. Kỹ thuật này được dùng trong những miền có yêu cầu bảo đảm nghiêm ngặt. Nó cần nhiều công sức hơn bao phủ nhánh thông thường và phải được áp dụng theo tiêu chuẩn của miền dự án.

Bao phủ nhánh và bao phủ điều kiện không thể thay thế cho nhau. Một quyết định có nhiều điều kiện con có thể đã đi qua cả nhánh đúng và sai nhưng một điều kiện con vẫn chưa từng nhận một giá trị nào đó.

### 4.4. Bao phủ đường đi và luồng dữ liệu

Bao phủ đường đi (path coverage) xem xét các chuỗi nhánh từ điểm vào đến điểm ra. Với chương trình có nhiều điều kiện, vòng lặp hoặc đệ quy, số đường đi có thể tăng rất nhanh, thậm chí không hữu hạn. Vì vậy, thường cần giới hạn phạm vi bằng các đường đi quan trọng, đường đi cơ bản hoặc rủi ro cụ thể thay vì tuyên bố đã kiểm tra mọi đường đi.

Kiểm thử luồng dữ liệu (data-flow testing) tập trung vào nơi biến được gán giá trị và nơi biến được sử dụng. Trong ví dụ đăng nhập, cần theo dõi `failedAttempts` được khởi tạo, tăng sau mật khẩu sai, đặt về 0 sau đăng nhập thành công hoặc sau khi hết khóa, rồi được dùng để quyết định khóa tài khoản. Một lỗi có thể xuất hiện khi một đường đi quên đặt lại bộ đếm hoặc dùng giá trị cũ.

Nếu có vòng lặp trong mã thực tế, có thể chọn dữ liệu để kiểm tra vòng lặp không chạy lần nào, chạy một lần, chạy nhiều lần và chạm giới hạn phù hợp. Không nên cố kiểm tra mọi số vòng lặp nếu miền đầu vào quá lớn; hãy chọn các trường hợp có khả năng làm lộ lỗi điều kiện dừng, cập nhật biến lặp hoặc xử lý giới hạn.

### 4.5. Lập test từ nhánh mã

Một bộ test hộp trắng cho logic trên có thể bao gồm:

| Mục tiêu cấu trúc | Dữ liệu gợi ý | Điều cần xác minh |
|---|---|---|
| Nhánh tài khoản không tồn tại | `user = null` | Hàm trả lỗi chung và không truy cập thuộc tính của đối tượng rỗng |
| Nhánh đang khóa | `lockedUntil` khác rỗng; `now < lockedUntil` | Hàm từ chối trước khi kiểm tra mật khẩu |
| Nhánh hết khóa | `lockedUntil` khác rỗng; `now >= lockedUntil` | Bộ đếm được đặt lại, `lockedUntil` được xóa rồi xử lý thông tin xác thực |
| Nhánh mật khẩu sai dưới ngưỡng | Mật khẩu sai; bộ đếm sau tăng là 1 đến 4 | Bộ đếm tăng đúng một lần; chưa đặt khóa |
| Nhánh mật khẩu sai tại ngưỡng | Mật khẩu sai; bộ đếm trước là 4 | Bộ đếm thành 5; thời điểm khóa được đặt chính xác |
| Nhánh mật khẩu đúng | Mật khẩu đúng; tài khoản không còn bị khóa | Trả thành công và đặt bộ đếm về 0 |

Để kiểm tra thời gian ổn định, nên cho phép test điều khiển đồng hồ thông qua một clock giả hoặc tham số `now` trong tầng logic phù hợp. Tránh phụ thuộc vào thời gian thực đang chạy vì kết quả có thể chập chờn và khó tái tạo. Các thao tác cập nhật bộ đếm và khóa cũng cần được kiểm tra trong bối cảnh đồng thời nếu nhiều yêu cầu có thể đến cùng lúc.

Các chỉ số bao phủ là bằng chứng về những phần cấu trúc đã thực thi, không phải bằng chứng độc lập về tính đúng đắn. Một test có thể đạt bao phủ nhánh cao nhưng chỉ kiểm tra rằng hàm không phát sinh lỗi, trong khi kết quả nghiệp vụ thực tế vẫn sai. Luôn xác minh cả trạng thái và đầu ra mong đợi.

## 5. Thiết kế dựa trên kinh nghiệm

Kinh nghiệm giúp mở rộng bộ kiểm thử vượt ra ngoài các trường hợp đã suy ra trực tiếp từ yêu cầu hoặc mã nguồn. Cách tiếp cận này đặc biệt có giá trị khi tài liệu chưa đầy đủ, sản phẩm tích hợp nhiều thành phần hoặc lỗi phụ thuộc môi trường và cách sử dụng thực tế.

### 5.1. Dự đoán lỗi (error guessing)

Dự đoán lỗi là việc dùng hiểu biết về hệ thống và lỗi từng gặp để tạo tình huống có khả năng làm lộ lỗi. Với chức năng đăng nhập, các giả thuyết có thể gồm:

- Hai yêu cầu sai mật khẩu đến đồng thời có thể khiến bộ đếm chỉ tăng một lần hoặc bỏ qua lần khóa thứ năm.
- Hai máy chủ ứng dụng dùng đồng hồ lệch nhau có thể mở khóa sớm hoặc muộn.
- Người dùng gửi lại yêu cầu do mạng chậm có thể làm bộ đếm tăng nhiều lần ngoài ý muốn.
- Tên đăng nhập có khoảng trắng, chữ hoa/thường hoặc ký tự Unicode có thể được chuẩn hóa không nhất quán giữa lúc đăng ký và đăng nhập.
- Người dùng đang có phiên hợp lệ có thể tiếp tục thao tác sau khi tài khoản bị khóa nếu chính sách phiên chưa được xác định rõ.
- Bộ đếm có thể không được đặt lại sau đăng nhập thành công, hoặc bị đặt lại nhầm khi một yêu cầu khác thất bại.
- Thông báo, mã phản hồi hoặc thời gian xử lý có thể tiết lộ tài khoản có tồn tại hay không.
- Bộ đếm có thể bị mất khi ứng dụng khởi động lại hoặc khi yêu cầu được chuyển sang máy chủ khác.

Mỗi giả thuyết cần được chuyển thành một phép thử có điều kiện, hành động và kết quả mong đợi. Nếu chưa có yêu cầu xác định kết quả, hãy ghi đó là câu hỏi cần làm rõ hoặc rủi ro cần đánh giá; không tự coi giả định của người kiểm thử là quy tắc sản phẩm.

### 5.2. Kiểm thử dựa trên checklist

Checklist tập hợp những điểm thường bị bỏ sót để người kiểm thử rà soát nhất quán. Một checklist đăng nhập có thể gồm:

- Dữ liệu rỗng, sai định dạng, quá dài, có khoảng trắng và ký tự ngoài ASCII.
- Mật khẩu đúng/sai, chữ hoa/thường và cách chuẩn hóa dữ liệu theo đặc tả.
- Ngưỡng bộ đếm trước, tại và sau lần khóa.
- Thời điểm ngay trước, đúng tại và sau thời điểm hết khóa.
- Gửi lặp, gửi đồng thời, mất kết nối và thử lại sau lỗi mạng.
- Trạng thái sau đăng nhập thành công, sau khi khóa và sau khi hết khóa.
- Khả năng tiết lộ thông tin tài khoản qua nội dung phản hồi, mã lỗi hoặc thời gian xử lý.
- Ghi log, theo dõi sự kiện và bảo vệ dữ liệu nhạy cảm.

Checklist cần được điều chỉnh theo sản phẩm và cập nhật khi phát hiện lỗi mới. Một danh sách quá chung có thể khiến người kiểm thử đánh dấu hoàn thành mà không kiểm tra điều kiện cụ thể. Hãy bổ sung dữ liệu hoặc câu hỏi quan sát được cho từng mục quan trọng.

### 5.3. Kiểm thử thăm dò (exploratory testing)

Kiểm thử thăm dò kết hợp học hỏi sản phẩm, thiết kế và thực thi kiểm thử trong cùng một hoạt động. Người kiểm thử không chỉ chạy trước một danh sách test cố định; kết quả của mỗi thao tác được dùng để quyết định bước khám phá tiếp theo.

Một phiên thăm dò nên có mục tiêu hoặc charter cụ thể, ví dụ: “Khám phá tính nhất quán của cơ chế khóa tài khoản khi có yêu cầu đăng nhập lặp và đồng thời”. Trong phiên đó, người kiểm thử:

1. Xác định phạm vi, thời lượng và môi trường.
2. Chuẩn bị tài khoản, dữ liệu và cách quan sát bộ đếm hoặc sự kiện khóa.
3. Thử các chuỗi hành động khác nhau, ghi lại dữ liệu, thời điểm và kết quả.
4. Điều chỉnh hướng khám phá dựa trên dấu hiệu bất thường.
5. Ghi lại lỗi, bằng chứng, câu hỏi còn mở và các trường hợp cần tái kiểm tra.
6. Chuyển lỗi đã xác nhận thành test hồi quy có thể lặp lại.

Ghi chú thăm dò nên đủ cụ thể để người khác tái tạo: phiên bản, môi trường, tài khoản thử, dữ liệu, chuỗi thao tác, kết quả thực tế và bằng chứng. Điều này giữ được giá trị khám phá mà vẫn hỗ trợ truy vết và chia sẻ kiến thức.

## 6. Kết hợp ba cách tiếp cận theo rủi ro

Không có một kỹ thuật duy nhất bảo đảm tìm ra mọi lỗi. Hãy bắt đầu từ yêu cầu và rủi ro, sau đó bổ sung góc nhìn cấu trúc và kinh nghiệm.

Một quy trình thực tế có thể gồm:

1. **Làm rõ yêu cầu:** xác định đầu vào, đầu ra, trạng thái, ngưỡng, ngoại lệ và những điểm chưa được quyết định. Ghi nhận giả định cần xác nhận.
2. **Thiết kế hộp đen:** dùng phân lớp tương đương cho các nhóm dữ liệu, giá trị biên cho ngưỡng, bảng quyết định cho tổ hợp điều kiện và chuyển trạng thái cho quy trình có trạng thái.
3. **Xem xét cấu trúc:** trao đổi với lập trình viên hoặc đọc mã ở phạm vi phù hợp để xác định nhánh quan trọng, điều kiện phức hợp và biến trạng thái cần kiểm tra.
4. **Bổ sung kinh nghiệm:** rà soát lỗi cũ, checklist, tích hợp, đồng thời, thời gian, khả năng phục hồi và những cách sử dụng bất thường.
5. **Ưu tiên theo rủi ro:** tập trung trước vào lỗi có khả năng xảy ra và hậu quả lớn, chẳng hạn bỏ qua khóa tài khoản, khóa nhầm người dùng hoặc làm lộ thông tin xác thực.
6. **Truy vết và cập nhật:** liên kết yêu cầu, rủi ro, kỹ thuật, test case, lần chạy và lỗi. Khi yêu cầu hoặc mã thay đổi, xác định test case cần xem xét lại.

Có thể dùng ma trận đơn giản sau để xác định hướng kiểm thử:

| Rủi ro | Hộp đen | Hộp trắng | Dựa trên kinh nghiệm |
|---|---|---|---|
| Khóa sai ngưỡng | Thử lần sai thứ 4 và thứ 5 | Kiểm tra nhánh `failedAttempts >= 5` | Tìm lỗi tăng bộ đếm lặp hoặc đồng thời |
| Mở khóa sai thời điểm | Thử trước, đúng tại và sau `lockedUntil` | Kiểm tra hai nhánh so sánh thời gian | Kiểm tra lệch đồng hồ, múi giờ và thời gian giữa nhiều máy chủ |
| Bộ đếm không được đặt lại | Đăng nhập thành công sau một số lần sai | Theo dõi các điểm gán và sử dụng `failedAttempts` | Thử nhiều phiên hoặc yêu cầu đến đồng thời |
| Tiết lộ tài khoản | So sánh phản hồi của tài khoản tồn tại và không tồn tại | Kiểm tra các đường trả lỗi và dữ liệu phản hồi | Quan sát khác biệt về thời gian, log và hành vi giao diện |

Ưu tiên có thể được đánh giá bằng xác suất xảy ra và mức độ ảnh hưởng. Một lỗi hiếm nhưng có thể cho phép vượt qua cơ chế bảo vệ tài khoản vẫn có thể có mức ưu tiên cao. Hãy ghi rõ căn cứ đánh giá, tránh dùng một điểm số rủi ro mà không giải thích ý nghĩa.

## 7. Truy vết và quản lý chất lượng test case

Thiết kế test chỉ hữu ích khi nhóm có thể biết mỗi test đang kiểm chứng điều gì và tác động của thay đổi yêu cầu. Một chuỗi truy vết thường có dạng:

```text
Yêu cầu / Quy tắc nghiệp vụ
          |
          v
Rủi ro và điều kiện cần kiểm chứng
          |
          v
Kỹ thuật thiết kế được chọn
          |
          v
Test case (tiền điều kiện, dữ liệu, bước, kết quả)
          |
          v
Lần thực thi, bằng chứng và lỗi liên quan
```

Mỗi test case nên có tối thiểu:

- **ID và mục tiêu:** mã duy nhất và điều cần xác minh.
- **Liên kết yêu cầu/rủi ro:** ID yêu cầu, tiêu chí chấp nhận hoặc rủi ro liên quan.
- **Kỹ thuật thiết kế:** phân lớp, giá trị biên, bảng quyết định, chuyển trạng thái, bao phủ nhánh, dự đoán lỗi hoặc kết hợp.
- **Tiền điều kiện:** trạng thái hệ thống, dữ liệu tài khoản và quyền cần có trước khi chạy.
- **Dữ liệu đầu vào:** giá trị cụ thể, bao gồm thời điểm hoặc trạng thái ban đầu nếu có.
- **Các bước thực hiện:** thao tác theo thứ tự để có thể tái tạo.
- **Kết quả mong đợi:** đầu ra, trạng thái dữ liệu và tác động phụ cần xác minh.
- **Mức ưu tiên và bằng chứng:** mức độ quan trọng, kết quả chạy, log hoặc ảnh chụp phù hợp.

Truy vết hai chiều đều quan trọng. Từ yêu cầu, nhóm cần tìm được các test case đang xác minh yêu cầu đó. Từ test case, nhóm cần biết lý do nó tồn tại. Khi yêu cầu bị thay đổi hoặc loại bỏ, liên kết này giúp tìm các test cần cập nhật; khi phát hiện lỗi, liên kết giúp xác định khoảng trống trong thiết kế.

Không nên đánh đồng số lượng test case với độ bao phủ. Một test case có thể kiểm tra nhiều yêu cầu nhưng vẫn bỏ sót một ranh giới quan trọng. Ngược lại, nhiều test case gần như giống nhau có thể làm tăng chi phí bảo trì mà không tăng khả năng phát hiện lỗi. Hãy xem xét tính độc lập của dữ liệu, sự khác biệt về kết quả mong đợi và rủi ro mà mỗi test bao phủ.

## 8. Những nhầm lẫn thường gặp

**“Hộp đen là kiểm thử thủ công, hộp trắng là kiểm thử tự động.”** Cách phân loại này không đúng. Phân biệt nằm ở nguồn thông tin dùng để thiết kế test, không phải cách thực thi.

**“Đạt 100% bao phủ câu lệnh nghĩa là không còn lỗi.”** Bao phủ câu lệnh chỉ cho biết các câu lệnh đã chạy. Nó không chứng minh mọi nhánh, tổ hợp điều kiện, dữ liệu biên hoặc kết quả nghiệp vụ đều đúng.

**“Có thể kiểm tra mọi tổ hợp đầu vào.”** Với nhiều chiều dữ liệu, số tổ hợp tăng rất nhanh. Phân lớp, giá trị biên, bảng quyết định, kỹ thuật kết hợp và ưu tiên rủi ro giúp chọn tập đại diện có chủ đích.

**“Dự đoán lỗi là thử ngẫu nhiên.”** Dự đoán lỗi cần dựa trên giả thuyết có căn cứ. Mỗi thử nghiệm nên có mục tiêu, dữ liệu và kết quả cần quan sát; phát hiện có giá trị cần được ghi lại và tái kiểm tra.

**“Một kỹ thuật phù hợp cho mọi yêu cầu.”** Ngưỡng số lượng phù hợp với giá trị biên; nhiều điều kiện nghiệp vụ phù hợp với bảng quyết định; quy trình có trạng thái phù hợp với chuyển trạng thái. Chọn kỹ thuật theo cấu trúc của vấn đề.

**“Test chạy qua là test đạt.”** Test chỉ đạt khi kết quả thực tế khớp với kết quả mong đợi và các trạng thái liên quan được xác minh. Không có oracle rõ ràng thì không thể kết luận đáng tin cậy.

## 9. Tự kiểm tra kiến thức

1. Một yêu cầu quy định phí giao hàng bằng 0 khi đơn hàng đạt một ngưỡng giá trị. Kỹ thuật nào giúp chọn các giá trị ngay dưới, đúng tại và ngay trên ngưỡng? Vì sao?
2. Một quy trình đơn hàng có các trạng thái `NEW`, `PAID`, `SHIPPED` và `CANCELLED`. Vì sao chỉ kiểm tra từng trạng thái một lần chưa đủ để kiểm tra quy trình?
3. Mã nguồn có biểu thức gồm ba điều kiện con. Bao phủ nhánh có tự động chứng minh mỗi điều kiện con đã nhận cả giá trị đúng và sai không?
4. Hãy nêu hai giả thuyết dự đoán lỗi cho chức năng đăng nhập mà yêu cầu chưa mô tả.
5. Nếu một test case được thiết kế từ tiêu chí chấp nhận nhưng chạy bằng mã tự động và chỉ kiểm tra phản hồi API, nó thuộc cách tiếp cận nào?

**Gợi ý trả lời:**

1. Dùng phân tích giá trị biên, vì lỗi thường xảy ra tại ranh giới và do so sánh sai dấu hoặc lệch một đơn vị.
2. Cần kiểm tra chuyển tiếp và chuỗi chuyển tiếp; hệ thống có thể ở đúng từng trạng thái nhưng cho phép một chuyển tiếp không hợp lệ.
3. Không. Bao phủ nhánh kiểm tra kết quả quyết định; bao phủ điều kiện yêu cầu từng điều kiện nguyên tử nhận cả đúng và sai, còn MC/DC kiểm tra ảnh hưởng độc lập của từng điều kiện lên quyết định.
4. Ví dụ: hai yêu cầu sai đồng thời làm bộ đếm cập nhật không nhất quán; đồng hồ máy chủ lệch khiến tài khoản được mở khóa sớm.
5. Hộp đen, vì test được thiết kế từ hành vi và hợp đồng quan sát được; việc tự động hóa không làm thay đổi cách phân loại.

## 10. Ghi nhớ khi thiết kế

- Bắt đầu từ yêu cầu và quy tắc có thể kiểm chứng; làm rõ các điểm mơ hồ trước khi biến chúng thành kết quả mong đợi.
- Dùng hộp đen để kiểm tra hành vi, hộp trắng để kiểm tra cấu trúc và luồng dữ liệu, kinh nghiệm để khám phá rủi ro chưa được mô tả.
- Chọn kỹ thuật theo đặc điểm của quy tắc: nhóm dữ liệu, ngưỡng, tổ hợp điều kiện hoặc trạng thái.
- Xác định dữ liệu, tiền điều kiện và oracle cụ thể để test có thể tái tạo.
- Ưu tiên theo rủi ro và duy trì liên kết giữa yêu cầu, test case, lần chạy và lỗi.
- Dùng số liệu bao phủ để tìm khoảng trống, đồng thời đánh giá kết quả nghiệp vụ và giá trị thực tế của từng test.
