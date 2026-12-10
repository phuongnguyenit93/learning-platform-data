# Biến chưa được khởi tạo, giá trị cũ và cập nhật bị bỏ qua

Nhiều lỗi khó tái hiện không bắt nguồn từ một đầu vào sai mà từ đường đi của dữ liệu trong chương trình. Một biến có thể được đọc trước khi nhận giá trị hợp lệ; một thao tác có thể sử dụng dữ liệu đã cũ; hoặc hai lần cập nhật đồng thời có thể khiến một thay đổi bị ghi đè. Những lỗi này thường chỉ xuất hiện ở một nhánh điều khiển, một thứ tự sự kiện hoặc một thời điểm cụ thể.

Trong thiết kế kiểm thử, cần lần theo dữ liệu từ nơi được tạo hoặc cập nhật đến nơi được sử dụng. Cách tiếp cận này giúp đặt câu hỏi: biến đã có giá trị chưa, giá trị đó có còn đúng với trạng thái hiện tại không, và mọi cập nhật có được bảo toàn không? Bài học tập trung vào ba nhóm lỗi: **biến chưa được khởi tạo**, **giá trị cũ (stale value)** và **cập nhật bị bỏ qua hoặc bị ghi đè (lost update)**. Với mỗi nhóm, cần xác định đường đi dữ liệu, điều kiện kích hoạt, cách tạo tình huống tái hiện và oracle để xác minh kết quả.

Các ví dụ dùng hệ thống đặt hàng, tài khoản và tồn kho để minh họa. Khi áp dụng vào sản phẩm thật, hãy thay các quy tắc giả định bằng yêu cầu, hợp đồng dữ liệu và mô hình trạng thái đã được xác nhận.

## 1. Nhìn lỗi qua đường đi của dữ liệu

Một biến hoặc trường dữ liệu thường trải qua một chuỗi hoạt động:

1. Khai báo hoặc tạo vùng lưu trữ.
2. Nhận giá trị ban đầu hoặc được gán giá trị từ một nguồn.
3. Có thể được cập nhật qua phép gán, phép tính, phản hồi dịch vụ hoặc sự kiện.
4. Được đọc để quyết định nhánh, tính kết quả hoặc tạo phản hồi.
5. Có thể được lưu, truyền sang thành phần khác hoặc ghi vào log.

Trong kiểm thử luồng dữ liệu (*data-flow testing*), các hoạt động này thường được mô tả bằng:

- **Definition (định nghĩa/gán giá trị):** nơi một biến nhận giá trị, ví dụ phép gán, tham số đầu vào, giá trị trả về hoặc kết quả đọc từ cơ sở dữ liệu.
- **Use (sử dụng):** nơi giá trị được đọc, ví dụ trong biểu thức tính toán, điều kiện rẽ nhánh, tham số gọi hàm hoặc nội dung ghi ra.
- **Def-use pair:** cặp gồm một definition và một use mà giá trị được gán tại definition có thể đi tới use theo đường điều khiển hợp lệ.
- **Def-clear path:** đường từ definition đến use mà không có definition khác của cùng biến chen giữa.

Một lỗi dữ liệu có thể xuất hiện khi:

- Không có definition hợp lệ trên đường đi đến use.
- Definition tồn tại nhưng bị bỏ qua ở một nhánh.
- Use nhận giá trị từ definition cũ thay vì giá trị mới nhất cần dùng.
- Một definition mới ghi đè kết quả của definition khác ngoài dự kiến.
- Nhiều luồng cùng đọc và ghi một dữ liệu mà không bảo đảm tính nhất quán.

### 1.1. Ví dụ đơn giản về definition và use

~~~text
discount = 0                 // definition D1
if customer_is_eligible:
    discount = 10000         // definition D2
payable = subtotal - discount // use U1
~~~

Ở đây, biến discount có thể nhận giá trị từ D1 hoặc D2 trước khi được đọc tại U1. Nếu nhánh khách hàng không đủ điều kiện đi qua D1, kết quả có thể đúng. Nếu biến không được gán ở bất kỳ nhánh nào, U1 có thể đọc một giá trị chưa xác định hoặc một giá trị còn sót từ lần xử lý trước, tùy ngôn ngữ và cách quản lý trạng thái.

Khi thiết kế test, không chỉ hỏi kết quả của một trường hợp thông thường. Hãy kiểm tra từng đường điều khiển có thể đi đến use và xác định definition nào cung cấp giá trị trên đường đó.

## 2. Phân biệt biến chưa khởi tạo với giá trị rỗng hoặc giá trị mặc định

“Chưa khởi tạo” không đồng nghĩa với 0, false, chuỗi rỗng, null hoặc một giá trị mặc định. Ý nghĩa cụ thể phụ thuộc vào ngôn ngữ, kiểu dữ liệu, framework và cách cấp phát bộ nhớ.

| Trạng thái | Ý nghĩa có thể có | Điều cần kiểm tra |
|---|---|---|
| Chưa được gán | Chưa có definition hợp lệ trong phạm vi sử dụng | Có thể đọc trước khi gán không? |
| Giá trị mặc định | Runtime hoặc framework tự cung cấp giá trị theo quy tắc | Giá trị mặc định có được nghiệp vụ cho phép không? |
| Null | Có giá trị biểu diễn sự vắng mặt | Nhánh xử lý null có đúng không? |
| Chuỗi rỗng | Có chuỗi với độ dài bằng 0 | Có bị nhầm với thiếu dữ liệu không? |
| 0 hoặc false | Giá trị cụ thể, có thể hợp lệ | Có bị hiểu nhầm là chưa thiết lập không? |
| Giá trị cũ | Đã từng được gán nhưng không còn phản ánh trạng thái hiện tại | Có được làm mới trước khi sử dụng không? |

Ví dụ số lượng bằng 0 có thể là kết quả hợp lệ khi giỏ hàng rỗng. Nếu code dùng điều kiện “nếu quantity là false thì lấy mặc định 1”, chương trình có thể biến giỏ hàng rỗng thành một đơn có một sản phẩm. Test phải phân biệt 0 hợp lệ với trường hợp không có giá trị.

### 2.1. Ngữ nghĩa phụ thuộc ngôn ngữ và nền tảng

Một số ngôn ngữ hoặc kiểu dữ liệu buộc biến phải được gán trước khi đọc; một số cho phép giá trị mặc định; một số biểu diễn giá trị chưa có bằng null, undefined hoặc một trạng thái riêng. Biến thành viên, biến cục bộ, phần tử mảng, trường trong object và dữ liệu từ deserialization cũng có thể có quy tắc khác nhau.

Vì vậy, test design không nên dựa vào giả định rằng mọi biến chưa khởi tạo đều trả về cùng một giá trị. Hãy đọc hợp đồng kiểu dữ liệu và xác định:

- Runtime có cho phép đọc trước khi gán không?
- Nếu có, giá trị quan sát được là gì?
- Có cảnh báo hoặc exception không?
- Giá trị mặc định có được ghi vào cơ sở dữ liệu hoặc trả qua API không?
- Có thể phân biệt “chưa có dữ liệu” với “đã có dữ liệu bằng 0” không?

Mục tiêu nghiệp vụ vẫn phải rõ: hệ thống cần từ chối, dùng giá trị mặc định được quy định, hoặc giữ trạng thái chưa hoàn tất.

## 3. Cách phát hiện đường đi có thể đọc biến trước khi gán

Để thiết kế test, hãy xác định tất cả đường đi từ điểm bắt đầu đến nơi sử dụng biến.

Một quy trình phân tích:

1. Chọn biến hoặc trường có ảnh hưởng đến quyết định, tính toán hoặc trạng thái.
2. Liệt kê tất cả nơi biến được gán, bao gồm tham số, giá trị mặc định, kết quả truy vấn và callback.
3. Liệt kê nơi biến được đọc.
4. Lần theo các nhánh điều khiển giữa definition và use.
5. Tìm đường đi đến use mà không đi qua definition cần thiết.
6. Xác định dữ liệu và điều kiện kích hoạt đường đi đó.
7. Viết test xác minh hệ thống xử lý đúng theo hợp đồng.

### 3.1. Ví dụ biến chỉ được gán trong một nhánh

~~~text
if request.has_shipping_address:
    shipping_fee = calculate_fee(request.address)

total = subtotal + shipping_fee
~~~

Nếu request không có địa chỉ giao hàng, biến shipping_fee không được gán trong nhánh đó nhưng vẫn được sử dụng khi tính total. Tùy ngôn ngữ, đây có thể là lỗi biên dịch, exception lúc chạy hoặc sử dụng một giá trị mặc định/giá trị cũ.

Các câu hỏi thiết kế test:

- Địa chỉ giao hàng có bắt buộc không?
- Nếu không có địa chỉ, phí giao hàng phải là 0, chưa xác định hay phải từ chối?
- Hệ thống có dùng phương thức giao hàng khác như nhận tại cửa hàng không?
- Có đường nào khởi tạo phí trước khi đi vào điều kiện không?
- Kết quả total có được lưu trước khi validation hoàn tất không?

Nếu nghiệp vụ quy định nhận tại cửa hàng không tính phí giao hàng, test cần xác minh rõ phí bằng 0 và tổng tiền đúng. Không nên chỉ kiểm tra rằng request không gây exception.

### 3.2. Ví dụ biến được gán không đầy đủ trong switch hoặc match

~~~text
switch payment_method:
    case CARD:
        fee = card_fee
    case BANK_TRANSFER:
        fee = transfer_fee

payable = amount + fee
~~~

Nếu có phương thức mới như WALLET nhưng nhánh không được bổ sung, fee có thể không có giá trị đúng. Test nên bao phủ mọi giá trị enum được hỗ trợ, nhánh mặc định và giá trị ngoài enum nếu API có thể nhận.

Khi yêu cầu thêm một phương thức thanh toán, cần cập nhật cả:

- Danh sách giá trị hợp lệ.
- Nhánh gán fee.
- Expected result cho phương thức mới.
- Test cho nhánh mặc định hoặc phương thức không được hỗ trợ.

### 3.3. Ví dụ biến tạm bị dùng lại giữa các vòng lặp

~~~text
last_error = null
for item in items:
    if invalid(item):
        last_error = describe_error(item)
    process(item)
return last_error
~~~

Nếu biến được dự định lưu lỗi của từng item nhưng không được đặt lại trong mỗi vòng, kết quả của item trước có thể ảnh hưởng item sau. Ngược lại, nếu biến cần lưu lỗi đầu tiên nhưng lại bị đặt lại, lỗi quan trọng có thể bị mất.

Test nên có chuỗi dữ liệu với thứ tự khác nhau:

- Hợp lệ rồi không hợp lệ.
- Không hợp lệ rồi hợp lệ.
- Hai phần tử liên tiếp cùng không hợp lệ.
- Danh sách rỗng.
- Chỉ một phần tử.

Kết quả mong đợi phải theo chính sách: giữ lỗi đầu tiên, lỗi cuối cùng, danh sách tất cả lỗi hay dừng ngay ở lỗi đầu tiên.

## 4. Phân biệt biến chưa khởi tạo với giá trị cũ

Biến chưa khởi tạo chưa có giá trị hợp lệ cho lần sử dụng hiện tại. Giá trị cũ đã từng được gán, nhưng dữ liệu không được cập nhật khi trạng thái hoặc nguồn dữ liệu đã thay đổi.

Ví dụ:

- Biến chưa khởi tạo: phí giao hàng chưa được tính nhưng đã được dùng.
- Giá trị cũ: phí giao hàng được tính cho địa chỉ A, sau đó người dùng đổi sang địa chỉ B nhưng hệ thống vẫn dùng phí của A.

Hai lỗi có thể cho cùng một triệu chứng là tổng tiền sai, nhưng nguyên nhân và cách thiết kế test khác nhau.

| Tiêu chí | Biến chưa khởi tạo | Giá trị cũ |
|---|---|---|
| Lịch sử giá trị | Chưa có definition hợp lệ trong đường đi hiện tại | Có definition trước đó |
| Nguyên nhân thường gặp | Nhánh bỏ sót gán, khởi tạo thiếu, đường lỗi | Không làm mới, cache không invalidation, state không đồng bộ |
| Điều kiện kích hoạt | Đi đến use mà không có gán phù hợp | Nguồn đã thay đổi nhưng use vẫn đọc giá trị trước |
| Test trọng tâm | Đi qua nhánh không gán trước use | Thay đổi nguồn rồi xác minh use nhận giá trị mới |
| Oracle | Không có kết quả sai/không xác định; xử lý theo hợp đồng | Kết quả phản ánh phiên bản dữ liệu hiện tại |

### 4.1. Ví dụ giá trị cũ sau khi người dùng sửa dữ liệu

Một khách hàng chọn địa chỉ giao hàng A. Hệ thống tính phí 20.000 đồng và lưu vào state giao diện. Khách đổi địa chỉ sang B, nơi phí là 35.000 đồng. Nếu sự kiện đổi địa chỉ không kích hoạt tính lại phí, màn hình có thể vẫn hiển thị 20.000 đồng.

Kịch bản:

1. Chuẩn bị địa chỉ A với phí 20.000 đồng và địa chỉ B với phí 35.000 đồng.
2. Chọn A và xác minh phí 20.000 đồng.
3. Đổi sang B.
4. Chờ thao tác tính phí hoàn tất theo cơ chế đồng bộ hoặc bất đồng bộ.
5. Xác minh phí hiện tại là 35.000 đồng.
6. Đặt hàng và xác minh số tiền lưu cũng dùng phí 35.000 đồng.

Không chỉ kiểm tra giao diện. Nếu màn hình cập nhật đúng nhưng request gửi đi vẫn chứa phí cũ, lỗi vẫn tồn tại.

### 4.2. Giá trị cũ do cache

Cache có thể giữ dữ liệu để tăng hiệu năng. Khi nguồn dữ liệu thay đổi, cache cần được cập nhật, vô hiệu hóa hoặc hết hạn theo chính sách.

Ví dụ giá sản phẩm thay đổi từ 100.000 lên 120.000 đồng. Nếu trang chi tiết hiển thị giá mới nhưng giỏ hàng dùng cache cũ, người dùng có thể đặt hàng với giá không đúng chính sách.

Test nên xác định:

- Cache key gồm những tham số nào?
- TTL hoặc cơ chế invalidation là gì?
- Thay đổi nào cần làm mới cache?
- Đọc dữ liệu sau update phải thấy phiên bản nào?
- Có cho phép stale-while-revalidate hay không, và trong bao lâu?
- Giao dịch chốt giá lấy dữ liệu từ cache hay nguồn có thẩm quyền?

Nếu sản phẩm cho phép dữ liệu tạm thời cũ, expected result phải nêu rõ giới hạn thời gian và hành vi ở bước giao dịch cuối. Không nên gọi mọi cache cũ là lỗi nếu hợp đồng đã cho phép độ trễ nhất định.

## 5. Xác định stale read trong luồng dữ liệu

Stale read xảy ra khi một thao tác đọc nhận phiên bản dữ liệu cũ hơn phiên bản cần dùng theo yêu cầu nhất quán.

Nguồn stale read có thể là:

- Cache trong bộ nhớ hoặc cache phân tán.
- Bản sao đọc (read replica) cập nhật trễ.
- State của giao diện chưa đồng bộ với API.
- Object trong bộ nhớ không được refresh sau khi cập nhật.
- Kết quả truy vấn được giữ lại quá lâu.
- Một tác vụ bất đồng bộ chưa hoàn tất.
- Một client đọc từ phiên làm việc cũ.

### 5.1. Xác định nguồn có thẩm quyền

Trước khi viết expected result, cần biết nguồn dữ liệu nào quyết định giá trị đúng:

- Cơ sở dữ liệu chính?
- Dịch vụ quản lý sản phẩm?
- Phiên bản mới nhất của cấu hình?
- Event đã được xác nhận?
- Snapshot tại thời điểm bắt đầu giao dịch?

Ví dụ một đơn hàng có thể phải giữ giá đã chốt khi người dùng xác nhận giỏ hàng, ngay cả khi giá catalog thay đổi sau đó. Trong trường hợp này, dùng giá cũ là đúng nếu đó là snapshot hợp lệ. Test stale read phải dựa trên quy tắc thời điểm và nguồn có thẩm quyền, không chỉ so sánh với giá hiện tại trên một màn hình khác.

### 5.2. Dùng phiên bản hoặc timestamp để nhận biết dữ liệu cũ

Nếu hệ thống cung cấp version, revision, updated_at hoặc ETag, test có thể dùng chúng làm bằng chứng:

~~~text
Read version 12
Update source -> version 13
Read again
Expected version: 13 (within the consistency contract)
~~~

Timestamp chỉ là bằng chứng hữu ích nếu đồng hồ và quy tắc cập nhật được xác định. Nếu nhiều hệ thống có clock lệch nhau, version tăng đơn điệu hoặc sequence ID có thể là oracle đáng tin cậy hơn.

### 5.3. Kiểm tra read-after-write

Read-after-write kiểm tra khả năng đọc lại dữ liệu vừa ghi. Hành vi kỳ vọng phụ thuộc hợp đồng nhất quán:

- **Strong consistency:** lần đọc sau khi write thành công phải thấy giá trị mới theo điểm tuyến tính hóa được quy định.
- **Eventual consistency:** có thể có khoảng trễ; cần xác định thời hạn hội tụ và cách quan sát.
- **Session consistency:** cùng phiên có thể thấy dữ liệu mình vừa ghi dù replica khác chưa cập nhật.

Không nên áp dụng giả định strong consistency cho một dịch vụ được thiết kế eventual consistency. Test phải dùng timeout, polling và điều kiện dừng phù hợp với SLA hoặc hợp đồng, thay vì chờ một khoảng thời gian tùy ý rồi kết luận.

## 6. Cập nhật bị bỏ qua và lost update

Lost update xảy ra khi hai hoặc nhiều thao tác cùng cập nhật dữ liệu dựa trên một phiên bản cũ, rồi một lần ghi đè làm mất thay đổi của lần còn lại.

Ví dụ số dư ban đầu là 100.000 đồng:

1. Giao dịch A đọc 100.000.
2. Giao dịch B cũng đọc 100.000.
3. A trừ 10.000 và ghi 90.000.
4. B trừ 20.000 từ giá trị đã đọc và ghi 80.000.

Kết quả cuối là 80.000, trong khi nếu cả hai khoản trừ được áp dụng, số dư phải là 70.000. Cập nhật của A đã bị ghi đè.

~~~text
Initial balance = 100000
A reads 100000
B reads 100000
A writes 90000
B writes 80000
Final balance observed = 80000
Expected after both debits = 70000
~~~

Lost update khác với việc một yêu cầu bị từ chối hợp lệ. Nếu hệ thống dùng optimistic locking, một giao dịch có thể nhận conflict và phải retry hoặc báo lỗi. Điều cần kiểm tra là thay đổi không bị âm thầm mất.

### 6.1. Các điều kiện dễ tạo lost update

- Hai người dùng chỉnh sửa cùng một bản ghi.
- Hai request cập nhật cùng một số dư hoặc bộ đếm.
- Nhiều worker xử lý cùng một message hoặc cùng một hàng dữ liệu.
- Một thao tác đọc object, sửa một trường rồi ghi cả object, làm mất thay đổi ở trường khác.
- Một job nền ghi snapshot cũ sau khi người dùng đã cập nhật dữ liệu mới.
- API dùng read-modify-write mà không có khóa, version check hoặc phép cập nhật nguyên tử.

### 6.2. Ví dụ hai người cùng sửa hồ sơ

Hồ sơ khách hàng có hai trường: số điện thoại và địa chỉ. Nhân viên A đọc hồ sơ phiên bản 5 rồi sửa số điện thoại. Nhân viên B cũng đọc phiên bản 5 rồi sửa địa chỉ. Nếu mỗi người gửi toàn bộ object và lần ghi sau ghi đè object cũ, cập nhật của người kia có thể mất.

Kết quả mong đợi phụ thuộc hợp đồng:

- Nếu hệ thống hỗ trợ cập nhật từng trường độc lập, cả hai thay đổi cần được bảo toàn.
- Nếu hệ thống dùng optimistic locking, một thao tác có thể bị từ chối do version conflict và yêu cầu tải lại.
- Nếu hệ thống dùng last-write-wins, phải nêu rõ quy tắc và chấp nhận rủi ro dữ liệu bị thay thế theo chính sách.

Test phải kiểm tra hành vi được thiết kế, không mặc định rằng mọi xung đột đều phải tự động hợp nhất.

## 7. Thiết kế test đồng thời có thể tái hiện

Test lost update cần kiểm soát thứ tự đọc và ghi. Nếu chỉ khởi chạy hai request gần nhau, hệ thống có thể xử lý tuần tự và lỗi không xuất hiện.

Một cách thiết kế có kiểm soát:

1. Tạo bản ghi với giá trị ban đầu đã biết.
2. Khởi tạo hai worker hoặc hai phiên độc lập.
3. Cho cả hai đọc cùng một phiên bản ban đầu.
4. Dùng barrier hoặc cơ chế đồng bộ để xác nhận cả hai đã đọc xong.
5. Cho hai worker thực hiện cập nhật theo thứ tự đã định hoặc đồng thời.
6. Đọc trạng thái cuối từ nguồn có thẩm quyền.
7. Xác minh cả giá trị cuối, version, lịch sử và phản hồi của từng request.

Pseudocode:

~~~text
initial = create_counter(value = 10)

worker_A.read(initial.id)
worker_B.read(initial.id)

barrier.wait_until_both_reads_complete()

worker_A.increment(3)
worker_B.increment(5)

wait_for_both_results()
final = read_authoritative_value(initial.id)

assert final.value == 18
~~~

Nếu thao tác là phép tăng nguyên tử, kết quả phải là 18. Nếu API dùng version check, một worker có thể phải retry; khi đó test cần xác minh tổng thay đổi sau khi retry vẫn là 18 và không có thay đổi nào bị âm thầm bỏ qua.

### 7.1. Không dùng sleep làm cơ chế đồng bộ chính

Chờ cố định một khoảng thời gian không bảo đảm hai worker đã đọc xong trước khi ghi. Tốc độ máy, tải hệ thống và scheduler có thể làm thứ tự thay đổi.

Ưu tiên:

- Barrier, latch hoặc semaphore trong harness test.
- Hook hoặc test seam để dừng tại điểm đọc/ghi.
- Correlation ID và log sự kiện có thể quan sát.
- API kiểm tra trạng thái công việc.
- Điều kiện polling có timeout rõ ràng khi kiểm tra xử lý bất đồng bộ.

Sleep ngắn có thể hỗ trợ polling, nhưng không nên là điều kiện duy nhất quyết định thời điểm hai thao tác bắt đầu.

### 7.2. Xác minh cả kết quả của từng thao tác

Không chỉ đọc giá trị cuối. Hãy ghi nhận:

- Mỗi request thành công, bị conflict hay bị retry.
- Version đọc và version ghi.
- Mã phản hồi hoặc lỗi.
- Số lần áp dụng nghiệp vụ.
- Event hoặc audit record tương ứng.
- Giá trị cuối trong nguồn có thẩm quyền.

Nếu một request bị từ chối do version conflict, đó có thể là hành vi đúng. Nếu cả hai trả thành công nhưng chỉ một thay đổi được lưu, có thể là lost update.

## 8. Phân biệt lost update với duplicate processing

Hai lỗi này đều có thể làm dữ liệu cuối sai khi có nhiều thao tác, nhưng cơ chế khác nhau.

| Lỗi | Mô tả | Ví dụ |
|---|---|---|
| Lost update | Một thay đổi bị ghi đè bởi thay đổi dựa trên dữ liệu cũ | Hai lần cập nhật số dư, lần sau ghi đè lần trước |
| Duplicate processing | Cùng một sự kiện hoặc yêu cầu được xử lý nhiều lần | Callback thanh toán lặp làm cộng tiền hai lần |
| Missed event | Sự kiện hợp lệ không được xử lý | Message bị mất hoặc consumer bỏ qua |
| Out-of-order processing | Sự kiện được xử lý sai thứ tự | Trạng thái Paid bị ghi đè bởi sự kiện Pending đến trễ |

Test nên có oracle riêng:

- Lost update: mọi thay đổi hợp lệ cần được bảo toàn hoặc conflict được báo rõ.
- Duplicate processing: một nghiệp vụ chỉ được áp dụng số lần theo idempotency contract.
- Missed event: mọi sự kiện được xác nhận tiếp nhận phải được xử lý hoặc đưa vào trạng thái có thể phục hồi.
- Out-of-order: trạng thái cuối tuân theo version, sequence hoặc quy tắc ưu tiên sự kiện.

## 9. Giá trị cũ trong state của giao diện và ứng dụng

Ứng dụng giao diện thường giữ state trong bộ nhớ. Giá trị có thể trở nên cũ khi:

- Người dùng đổi lựa chọn nhưng một trường phụ không được cập nhật.
- Component được tái sử dụng mà state không được reset.
- Chuyển sang bản ghi khác nhưng form vẫn giữ giá trị của bản ghi trước.
- Request cũ hoàn thành sau request mới và ghi đè kết quả mới.
- Callback đóng trên một giá trị tại thời điểm tạo (stale closure).

### 9.1. Ví dụ response đến sai thứ tự

Người dùng tìm kiếm từ khóa A, sau đó nhanh chóng tìm kiếm B. Request A mất 2 giây; request B mất 0,5 giây. B trả về trước và hiển thị kết quả B. Sau đó A trả về và ghi đè màn hình bằng kết quả cũ.

Kịch bản:

1. Gửi truy vấn A.
2. Trước khi A hoàn tất, gửi truy vấn B.
3. Cho B hoàn tất trước A.
4. Xác minh giao diện vẫn hiển thị kết quả B sau khi A hoàn tất muộn.

Hành vi đúng có thể được thực hiện bằng request sequence, cancellation hoặc kiểm tra query hiện hành. Test nên kiểm tra kết quả hiển thị và trạng thái nội bộ có thể quan sát, không phụ thuộc vào cách triển khai cụ thể.

### 9.2. Ví dụ form giữ giá trị của bản ghi trước

1. Mở hồ sơ khách hàng A có số điện thoại X.
2. Chuyển sang hồ sơ B có số điện thoại Y.
3. Xác minh form hiển thị Y.
4. Sửa một trường khác và lưu.
5. Xác minh dữ liệu của B không bị ghi đè bằng số điện thoại X.

Test này phát hiện state cũ tồn tại qua lần chuyển bản ghi. Cần kiểm tra cả payload gửi đi, không chỉ nội dung ban đầu trên màn hình.

## 10. Giá trị cũ trong cache và dữ liệu bất đồng bộ

Các hệ thống phân tán thường có nhiều bản sao dữ liệu và tác vụ xử lý nền. Một update có thể được ghi ở dịch vụ chính nhưng chưa được truyền đến cache, search index, read replica hoặc consumer.

Trước khi thiết kế test, hãy phân loại nguồn:

| Thành phần | Vai trò | Rủi ro dữ liệu cũ |
|---|---|---|
| Primary database | Nguồn ghi có thẩm quyền | Transaction hoặc commit chưa hoàn tất |
| Read replica | Phục vụ truy vấn đọc | Replication lag |
| Cache | Giảm tải truy vấn | Invalidation hoặc TTL sai |
| Search index | Phục vụ tìm kiếm | Indexing bất đồng bộ |
| Message consumer | Cập nhật projection hoặc trạng thái | Message trễ, lặp hoặc sai thứ tự |
| UI state | Hiển thị dữ liệu trong phiên | Response cũ ghi đè state mới |

### 10.1. Định nghĩa thời hạn nhất quán

Nếu hợp đồng cho phép độ trễ, hãy ghi rõ:

- Sự kiện nào bắt đầu tính thời gian hội tụ?
- Thời hạn tối đa là bao lâu?
- Đọc từ nguồn nào?
- Có thể đọc được phiên bản cũ trong thời gian đó không?
- Hành động nhạy cảm có phải luôn đọc nguồn chính không?

Ví dụ search index được phép cập nhật trong tối đa 5 giây sau khi sản phẩm được sửa. Test có thể polling index đến khi thấy revision mới hoặc hết 5 giây. Nếu hết thời hạn mà vẫn cũ, test fail. Đừng dùng một lần sleep 5 giây rồi đọc nếu việc polling có thể xác định thời điểm hội tụ chính xác hơn.

### 10.2. Kiểm tra invalidation

Một test cache có thể theo trình tự:

1. Đọc bản ghi để tạo cache.
2. Xác minh giá trị và version ban đầu.
3. Cập nhật bản ghi qua nguồn ghi có thẩm quyền.
4. Đọc lại qua đường truy cập cần kiểm tra.
5. Xác minh giá trị mới xuất hiện trong thời hạn hợp đồng.
6. Đọc từ các đường khác nếu yêu cầu cần nhất quán giữa API, UI và search.

Nếu có nhiều cache key, hãy kiểm tra các biến thể có ý nghĩa như tenant, ngôn ngữ, loại người dùng hoặc quyền. Invalidation sai key có thể chỉ làm một nhóm người dùng nhìn thấy dữ liệu cũ.

## 11. Thiết kế oracle cho ba nhóm lỗi

Oracle là tiêu chí hoặc nguồn bằng chứng dùng để xác định kết quả đúng. Với lỗi luồng dữ liệu, chỉ so sánh một giá trị cuối có thể chưa đủ.

### 11.1. Oracle cho biến chưa khởi tạo

- Không có exception hoặc lỗi runtime ngoài hợp đồng.
- Giá trị được dùng đã được gán theo nhánh hợp lệ.
- Nếu dữ liệu bắt buộc bị thiếu, hệ thống từ chối với lỗi rõ ràng.
- Nếu có giá trị mặc định, giá trị đó đúng theo đặc tả.
- Không lưu hoặc phát tán dữ liệu chưa hợp lệ.

### 11.2. Oracle cho giá trị cũ

- Giá trị đọc phản ánh phiên bản hoặc snapshot được yêu cầu.
- Sau cập nhật, cache hoặc state được làm mới trong thời hạn quy định.
- Response cũ không ghi đè kết quả mới hơn.
- Dữ liệu hiển thị và payload ghi có cùng ngữ nghĩa.
- Giao dịch dùng đúng nguồn có thẩm quyền tại thời điểm chốt.

### 11.3. Oracle cho lost update

- Mọi cập nhật hợp lệ được bảo toàn.
- Nếu có xung đột, hệ thống báo conflict hoặc retry theo hợp đồng.
- Không có thao tác thành công giả khi thay đổi đã bị ghi đè.
- Version hoặc lịch sử thể hiện đúng thứ tự cập nhật.
- Tổng, bộ đếm hoặc số dư cuối tuân theo bất biến nghiệp vụ.

Ví dụ bất biến:

~~~text
final_balance = initial_balance + sum(valid_credits) - sum(valid_debits)
inventory_after = inventory_before - sum(successful_reservations) + sum(releases)
~~~

Các công thức chỉ đúng khi mọi giao dịch trong phạm vi được xác định rõ và không có điều chỉnh khác. Test cần kiểm soát tập sự kiện và nguồn dữ liệu trước khi dùng bất biến làm oracle.

## 12. Thiết kế test theo đường đi definition-use

Không phải lúc nào cũng cần kiểm tra mọi đường điều khiển có thể có. Hãy ưu tiên biến quan trọng, nhánh có rủi ro và các cặp definition-use dễ bị lỗi.

Một kế hoạch có thể gồm:

1. **All-definitions:** mỗi definition có thể đi tới ít nhất một use phù hợp được thực hiện trong test.
2. **All-uses:** với mỗi definition, kiểm tra các use có thể nhận giá trị từ definition đó.
3. **All-du-paths:** kiểm tra các đường def-clear giữa definition và use trong phạm vi khả thi.

Các mức bao phủ này có thể tăng mạnh về số lượng khi có nhiều nhánh và vòng lặp. Chọn mức phù hợp với rủi ro và khả năng kiểm soát đường đi. Đường không thể xảy ra theo ràng buộc cần được ghi nhận, không tính như một đường đã kiểm thử.

### Ví dụ bảng def-use

~~~text
if customer_is_vip:
    discount = 10
else:
    discount = 0

payable = total - discount
~~~

| Definition | Điều kiện | Use | Test dữ liệu |
|---|---|---|---|
| D1: discount = 10 | Khách VIP | U1: payable | Khách VIP, total hợp lệ |
| D2: discount = 0 | Khách thường | U1: payable | Khách thường, total hợp lệ |

Hai test cần xác minh cả nhánh và kết quả tính tiền. Nếu có thêm nhánh như khách bị khóa hoặc VIP hết hạn, cần xác định nhánh đó dùng definition nào trước khi tính payable.

### Trường hợp definition bị ghi đè

~~~text
fee = default_fee       // D1
if express:
    fee = express_fee   // D2
if coupon_applied:
    fee = discounted_fee // D3
total = subtotal + fee  // U1
~~~

Hãy xác định khi express và coupon cùng đúng thì D2 hay D3 phải chi phối, hoặc hai khoản phải được kết hợp theo công thức khác. Nếu đặc tả không rõ thứ tự ưu tiên, cần làm rõ trước khi viết expected result.

## 13. Kết hợp kiểm thử luồng dữ liệu với trạng thái và giá trị biên

Lỗi dữ liệu thường kết hợp với trạng thái và ranh giới:

- Một biến được gán ở trạng thái Draft nhưng không được gán khi đối tượng chuyển sang Submitted.
- Cache chỉ được invalidated khi cập nhật một trường, nhưng không phải khi cập nhật trường khác.
- Hai request cập nhật đồng thời chỉ gây lost update khi giá trị đạt một ngưỡng hoặc khi bản ghi có version cũ.
- Một nhánh lỗi không khởi tạo giá trị trả về khi đầu vào đúng tại biên.

Hãy kết hợp:

- Phân lớp tương đương để chọn trạng thái và loại đầu vào.
- BVA để chọn giá trị sát ngưỡng.
- State transition testing để tạo trạng thái ban đầu và sự kiện.
- Data-flow testing để theo definition và use.
- Risk-based testing để ưu tiên các đường có hậu quả cao.

Ví dụ số dư tài khoản:

1. Tạo tài khoản có số dư 100.000 đồng.
2. Chạy hai giao dịch trừ tiền đồng thời.
3. Chọn số tiền sao cho tổng hai khoản bằng đúng số dư.
4. Kiểm tra số dư không âm và cả hai giao dịch có kết quả đúng theo chính sách.
5. Lặp lại với tổng số tiền lớn hơn số dư một đơn vị tiền nhỏ nhất.

Test này kết hợp concurrency, boundary và bất biến số dư. Nó giúp phát hiện việc kiểm tra số dư dựa trên một giá trị cũ khiến cả hai giao dịch cùng được chấp nhận.

## 14. Ma trận kịch bản cho ba nhóm lỗi

Một ma trận ngắn giúp xác định dữ liệu và oracle trước khi viết test chi tiết:

| Nhóm lỗi | Điều kiện kích hoạt | Dữ liệu cần chuẩn bị | Kết quả cần xác minh |
|---|---|---|---|
| Biến chưa khởi tạo | Nhánh không gán nhưng vẫn đi đến use | Đầu vào đi qua nhánh thiếu definition | Từ chối hoặc dùng default đúng quy tắc; không có giá trị rác |
| Giá trị cũ | Nguồn đổi nhưng state/cache không được làm mới | Phiên bản trước và sau khác nhau rõ ràng | Use nhận phiên bản đúng theo consistency contract |
| Lost update | Hai thao tác đọc cùng version rồi ghi cạnh tranh | Hai worker, giá trị ban đầu và cập nhật xác định | Cả hai thay đổi được bảo toàn hoặc conflict rõ ràng |

### Ví dụ test case: nhánh thiếu giá trị phí

| Thuộc tính | Giá trị |
|---|---|
| Test ID | TC-DATAFLOW-INIT-001 |
| Mục tiêu | Xác minh luồng nhận tại cửa hàng không dùng phí giao hàng chưa được gán |
| Requirement | REQ-CHECKOUT-SHIPPING-01 |
| Tiền điều kiện | Giỏ hàng có sản phẩm hợp lệ; phương thức nhận tại cửa hàng được hỗ trợ |
| Đầu vào | Fulfillment mode = PICKUP; không có shipping address |
| Bước | Tạo đơn bằng phương thức PICKUP |
| Expected | Phí giao hàng bằng 0 theo chính sách; tổng tiền bằng subtotal sau các điều chỉnh hợp lệ; đơn lưu đúng phương thức |
| Bằng chứng | Request/response, order record, fee và payable |

### Ví dụ test case: stale value sau khi đổi địa chỉ

| Thuộc tính | Giá trị |
|---|---|
| Test ID | TC-DATAFLOW-STALE-002 |
| Mục tiêu | Phí giao hàng được tính lại sau khi địa chỉ đổi |
| Requirement | REQ-CHECKOUT-SHIPPING-02 |
| Tiền điều kiện | Địa chỉ A có phí 20.000; địa chỉ B có phí 35.000; giỏ hàng hợp lệ |
| Đầu vào | Chọn A, sau đó đổi sang B |
| Bước | Chờ tính phí hoàn tất và gửi đơn |
| Expected | UI, payload và bản ghi đơn dùng phí 35.000 theo dữ liệu hiện hành |
| Bằng chứng | Địa chỉ ID, response tính phí, payload và order record |

### Ví dụ test case: lost update ở bộ đếm

| Thuộc tính | Giá trị |
|---|---|
| Test ID | TC-DATAFLOW-LOST-003 |
| Mục tiêu | Không mất cập nhật khi hai request tăng bộ đếm đồng thời |
| Requirement | REQ-COUNTER-ATOMIC-01 |
| Tiền điều kiện | Counter có giá trị 10; hai client có quyền cập nhật |
| Đầu vào | Client A tăng 3; client B tăng 5 |
| Đồng bộ | Cả hai đọc cùng phiên bản trước khi ghi |
| Expected | Giá trị cuối là 18, hoặc một request conflict và retry thành công để tổng cuối vẫn là 18 |
| Bằng chứng | Request ID, version, response, audit/history và giá trị cuối từ nguồn ghi |

## 15. Kiểm tra dữ liệu sau lỗi và khả năng phục hồi

Một lỗi đọc biến hoặc cập nhật không thành công có thể để lại tác động phụ. Test cần xác minh trạng thái sau lỗi:

- Không lưu một phần dữ liệu nếu giao dịch phải atomic.
- Không phát event thành công khi transaction đã rollback.
- Không giữ lock hoặc tài nguyên vô thời hạn.
- Không để cache giữ trạng thái sai sau khi rollback.
- Có thể retry an toàn nếu hợp đồng hỗ trợ.
- Audit log ghi đúng trạng thái thành công, thất bại hoặc conflict.

Ví dụ một request cập nhật hai trường nhưng lỗi khi ghi trường thứ hai. Nếu nghiệp vụ yêu cầu atomic, sau rollback cả hai trường phải giữ giá trị ban đầu. Nếu chỉ một trường được cập nhật, dữ liệu có thể rơi vào trạng thái không nhất quán.

### Retry có thể tạo ra lỗi mới

Retry có thể khắc phục conflict tạm thời nhưng cũng có thể áp dụng một thay đổi hai lần nếu thao tác không idempotent.

Hãy xác minh:

- Request có idempotency key hoặc cơ chế nhận diện trùng không?
- Retry có dùng version mới nhất không?
- Một nghiệp vụ được áp dụng đúng số lần không?
- Nếu kết quả lần đầu không rõ do timeout, retry có tạo bản ghi trùng không?

Không nên chỉ kiểm tra rằng retry cuối cùng trả HTTP 200. Cần xác minh trạng thái và tác động nghiệp vụ thực tế.

## 16. Dùng log, trace và version làm bằng chứng

Để điều tra lỗi luồng dữ liệu, test nên thu thập bằng chứng đủ liên kết các bước:

- Correlation ID hoặc request ID.
- Entity ID và actor ID.
- Version hoặc revision trước/sau.
- Thời điểm đọc và ghi.
- Nguồn dữ liệu (cache, primary, replica, service).
- Kết quả validation và mã phản hồi.
- Event ID, message ID và retry count.
- Giá trị đầu vào, giá trị đã chuẩn hóa và giá trị lưu.

Không ghi dữ liệu nhạy cảm hoặc bí mật vào log chỉ để phục vụ test. Dùng dữ liệu giả lập và cơ chế quan sát được phê duyệt. Nếu log bị lấy mẫu hoặc không bảo đảm thứ tự, hãy dùng thêm trạng thái lưu trữ hoặc audit record làm oracle.

### Dùng trace để dựng lại thứ tự

Với một lỗi concurrency, log chỉ ghi timestamp có thể không đủ nếu đồng hồ giữa các máy lệch nhau. Correlation ID, version, sequence number và sự kiện barrier giúp dựng lại quan hệ trước/sau chính xác hơn.

Một trace hữu ích cần cho biết:

1. Request nào bắt đầu.
2. Request đọc version nào.
3. Request thực hiện phép tính dựa trên giá trị nào.
4. Request ghi version nào hoặc nhận conflict.
5. Kết quả cuối được đọc từ nguồn nào.

## 17. Những sai lầm thường gặp khi kiểm thử luồng dữ liệu

- **Chỉ kiểm tra kết quả cuối:** không biết giá trị sai xuất hiện từ definition, use hay quá trình đồng bộ.
- **Coi null, 0 và chưa khởi tạo là một:** bỏ sót khác biệt của hợp đồng.
- **Chỉ chạy nhánh thông thường:** không đi qua nhánh có thể bỏ sót definition.
- **Dùng một giá trị đại diện cho mọi trạng thái:** bỏ qua state cũ hoặc dữ liệu đã thay đổi.
- **Không thay đổi nguồn dữ liệu:** không tạo điều kiện để stale read xuất hiện.
- **Chỉ kiểm tra giao diện:** payload hoặc dữ liệu lưu vẫn có thể dùng giá trị cũ.
- **Khởi chạy hai request gần nhau rồi kết luận concurrency:** không kiểm soát việc cả hai đã đọc cùng version hay chưa.
- **Dùng sleep cố định làm đồng bộ:** thứ tự chạy vẫn phụ thuộc tải và scheduler.
- **Chỉ xác minh request trả thành công:** không chứng minh mọi cập nhật đã được bảo toàn.
- **Bỏ qua conflict và retry:** không kiểm tra đường phục hồi sau xung đột.
- **Không phân biệt lost update với duplicate processing:** chọn sai oracle.
- **Không kiểm tra tác động sau rollback:** dữ liệu hoặc event có thể đã được ghi một phần.
- **Dùng dữ liệu hoặc log nhạy cảm:** tạo rủi ro bảo mật trong quá trình kiểm thử.

## 18. Checklist thiết kế test

| Nhóm | Câu hỏi rà soát |
|---|---|
| Biến và trường | Biến nào ảnh hưởng đến kết quả hoặc trạng thái? |
| Definition | Mọi nhánh đi đến use có definition hợp lệ không? |
| Use | Giá trị được đọc ở điều kiện, phép tính, lời gọi hay nơi ghi nào? |
| Nhánh | Có nhánh, switch, vòng lặp hoặc callback bỏ sót gán không? |
| Khởi tạo | Chưa khởi tạo có được phân biệt với null, rỗng, 0 và default không? |
| Giá trị cũ | Nguồn dữ liệu có thay đổi trước khi use không? |
| Cache/state | Có invalidation hoặc refresh đúng theo hợp đồng không? |
| Nhất quán | Strong, eventual hay session consistency được yêu cầu? |
| Đồng thời | Hai thao tác có thể đọc cùng version rồi ghi cạnh tranh không? |
| Lost update | Mọi cập nhật được bảo toàn hoặc conflict được báo rõ không? |
| Idempotency | Retry hoặc message lặp có áp dụng nghiệp vụ nhiều lần không? |
| Oracle | Có version, invariant, audit hoặc dữ liệu nguồn để xác minh không? |
| Phục hồi | Rollback, retry và cleanup có để lại trạng thái sai không? |
| Truy vết | Test liên kết với requirement, variable, def-use path và risk ID chưa? |

## 19. Quy trình thực hành

Khi thiết kế test cho biến chưa khởi tạo, giá trị cũ và cập nhật bị bỏ qua, hãy làm theo trình tự:

1. Chọn biến hoặc trường có ảnh hưởng đến quyết định, phép tính hoặc trạng thái.
2. Liệt kê definition, use và các đường điều khiển có thể nối chúng.
3. Tìm nhánh có thể đến use mà không có definition hợp lệ.
4. Phân biệt dữ liệu chưa khởi tạo, default, null, rỗng, 0 và giá trị cũ.
5. Xác định nguồn dữ liệu có thẩm quyền, version và hợp đồng nhất quán.
6. Tạo kịch bản thay đổi nguồn rồi đọc lại để phát hiện stale value.
7. Với cập nhật đồng thời, kiểm soát thứ tự đọc/ghi bằng barrier hoặc hook xác định.
8. Xác minh kết quả từng thao tác, version và bất biến dữ liệu cuối.
9. Kiểm tra conflict, retry, idempotency, rollback và tác động phụ.
10. Thu thập log, trace, request ID và bằng chứng lưu trữ có thể liên kết.
11. Ưu tiên đường đi có hậu quả cao, lịch sử lỗi hoặc thay đổi gần đây.
12. Liên kết test với yêu cầu, definition-use path, trạng thái và rủi ro.

Kiểm thử luồng dữ liệu giúp tìm lỗi ở cách giá trị được tạo, giữ lại, thay đổi và sử dụng. Khi kiểm tra riêng đường đi không có definition, đường đi dùng dữ liệu cũ và đường đi có cập nhật cạnh tranh, nhóm có thể tái hiện những lỗi vốn khó thấy trong test chức năng thông thường. Kết quả cần được xác minh bằng trạng thái, version, bất biến và bằng chứng có thể truy vết, thay vì chỉ dựa vào một thông báo thành công.
