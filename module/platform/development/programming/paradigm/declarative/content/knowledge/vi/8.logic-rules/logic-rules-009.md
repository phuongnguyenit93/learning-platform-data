# Thứ tự quy tắc, độ ưu tiên và xung đột trong bộ máy luật nghiệp vụ

## Mục tiêu

Sau bài này, bạn có thể:

- Mô tả cách rule engine kích hoạt và thực thi các quy tắc khi nhiều điều kiện cùng khớp.
- Phân biệt thứ tự khai báo trong tệp luật, độ ưu tiên của quy tắc và chính sách giải quyết xung đột của engine.
- Hiểu agenda, activation và vòng lặp suy luận trong một bộ máy luật hướng dữ kiện.
- Thiết kế quy tắc để tránh hai hành động ghi đè nhau hoặc tạo ra kết quả phụ thuộc thứ tự chạy.
- Chọn cơ chế phù hợp như salience, nhóm quy tắc, hit policy hoặc một quy tắc tổng hợp quyết định.
- Kiểm thử tính xác định, khả năng kết thúc, tác dụng phụ và tính nhất quán khi quy tắc được thực thi.

## 1. Vì sao thứ tự quy tắc quan trọng?

Trong lập trình khai báo bằng luật, người thiết kế mô tả các điều kiện và kết quả cần áp dụng. Ví dụ, một hệ thống xét duyệt đơn hàng có các quy tắc:

- Khách hàng thân thiết được giảm giá.
- Đơn hàng có giá trị lớn được kiểm tra bổ sung.
- Sản phẩm đang bị thu hồi không được phép bán.
- Đơn hàng có dấu hiệu gian lận phải chuyển sang trạng thái chờ.

Khi một đơn hàng thỏa nhiều điều kiện, nhiều quy tắc có thể cùng được kích hoạt. Bộ máy luật (*rule engine*) cần quyết định quy tắc nào được thực thi trước, quy tắc nào có thể bị loại bỏ, và dữ liệu thay đổi sau mỗi hành động sẽ ảnh hưởng thế nào tới những quy tắc còn lại.

Ví dụ, hai quy tắc cùng cập nhật mức giảm giá:

```text
Rule A: khách hàng VIP -> discount = 10%
Rule B: đơn hàng lớn -> discount = 15%
```

Nếu một đơn hàng vừa thuộc khách hàng VIP vừa đủ lớn, kết quả cuối là 10% hay 15%? Có được cộng hai mức giảm thành 25% không? Hay chính sách chỉ cho phép một ưu đãi? Nếu hệ thống không định nghĩa rõ, kết quả có thể phụ thuộc thứ tự kích hoạt hoặc cách engine xử lý các activation.

Đây là vấn đề về **ngữ nghĩa nghiệp vụ**, không chỉ là vấn đề sắp xếp câu lệnh. Thứ tự thực thi có thể ảnh hưởng tới kết quả khi các quy tắc có tác dụng phụ hoặc cập nhật cùng một trạng thái.

## 2. Quy tắc, điều kiện khớp và activation

Một quy tắc nghiệp vụ thường có hai phần:

- **Điều kiện** (*condition*): xác định khi nào quy tắc được áp dụng.
- **Hành động** (*consequence/action*): xác định việc cần làm khi điều kiện khớp.

Có thể mô tả khái quát:

```text
RULE DiscountForVip
WHEN customer.isVip = true
THEN order.discountRate = 0.10
```

Trong một engine hướng dữ kiện (*forward-chaining rule engine*), quy trình thường diễn ra như sau:

1. Ứng dụng đưa facts vào working memory.
2. Engine so khớp điều kiện của các quy tắc với facts hiện có.
3. Mỗi tổ hợp điều kiện khớp tạo ra một activation.
4. Các activation đủ điều kiện được đưa vào agenda hoặc conflict set.
5. Engine chọn một activation theo chính sách giải quyết xung đột.
6. Engine thực thi consequence của activation đó.
7. Nếu facts thay đổi, engine cập nhật các điều kiện khớp và agenda.
8. Quá trình tiếp tục cho tới khi không còn activation phù hợp hoặc đạt điều kiện dừng.

Sơ đồ khái quát:

```text
Facts / Working Memory
          |
          v
    Match conditions
          |
          v
    Create activations
          |
          v
    Agenda / Conflict Set
          |
          v
 Resolve conflict policy
          |
          v
    Fire one activation
          |
          v
 Update facts and matches
          |
          +------> quay lại bước match
          |
          v
 No eligible activation
          |
          v
       Finished
```

Một activation không hoàn toàn đồng nghĩa với một quy tắc. Một quy tắc có thể khớp với nhiều tổ hợp facts và tạo nhiều activation. Vì vậy, một quy tắc có thể được thực thi nhiều lần trong cùng một phiên làm việc nếu điều kiện và trạng thái cho phép.

## 3. Thứ tự khai báo không đồng nghĩa thứ tự thực thi

Trong một tệp luật, các quy tắc thường được viết lần lượt. Nhưng vị trí của quy tắc trong tệp không nhất thiết quyết định thứ tự engine thực thi.

Ví dụ:

```text
rule "Check VIP"
when
    Customer(isVip == true)
then
    ...
end

rule "Check Large Order"
when
    Order(total > 1000000)
then
    ...
end
```

Việc "Check VIP" xuất hiện trước "Check Large Order" không tự động có nghĩa nó sẽ chạy trước. Engine có thể áp dụng một chính sách khác dựa trên độ ưu tiên, thời điểm activation được tạo, nhóm agenda hoặc cấu hình.

Cần phân biệt ba khái niệm:

| Khái niệm | Ý nghĩa |
|---|---|
| Thứ tự khai báo | Vị trí quy tắc xuất hiện trong tệp hoặc bảng luật |
| Độ ưu tiên | Giá trị hoặc thuộc tính dùng để xếp hạng quy tắc/activation |
| Chính sách giải quyết xung đột | Cách engine chọn activation tiếp theo khi có nhiều lựa chọn |

Một số engine hoặc bảng quyết định có thể định nghĩa rõ rằng thứ tự hàng là có ý nghĩa. Khi đó thứ tự khai báo là một phần hợp đồng. Nhưng không được giả định điều này cho mọi rule engine.

## 4. Agenda và conflict resolution

**Agenda** là nơi engine quản lý các activation đang chờ thực thi. Khi nhiều quy tắc cùng khớp, engine có thể có nhiều activation trong agenda. Tập lựa chọn này thường được gọi là conflict set.

Engine cần một chính sách để chọn activation tiếp theo. Các chiến lược thường gặp gồm:

- Độ ưu tiên của quy tắc.
- Độ mới của facts hoặc activation.
- Độ cụ thể của điều kiện.
- Thứ tự tạo activation.
- Nhóm quy tắc đang được phép hoạt động.
- Cơ chế ưu tiên hoặc loại trừ do ứng dụng cấu hình.

Không có một chính sách duy nhất đúng cho mọi engine. Thứ tự phá hòa khi hai activation có cùng ưu tiên cũng có thể phụ thuộc triển khai, phiên bản hoặc cấu hình. Nếu nghiệp vụ phụ thuộc vào một thứ tự cụ thể, cần khai báo chính sách rõ ràng và kiểm thử nó.

### 4.1. Salience: độ ưu tiên của quy tắc

Một số engine như Drools hỗ trợ thuộc tính `salience` để điều chỉnh độ ưu tiên. Giá trị salience cao hơn thường được chọn trước giá trị thấp hơn.

Ví dụ DRL:

```java
rule "Block recalled product"
    salience 100
when
    $order : Order()
    Product(recalled == true, id == $order.productId)
then
    modify($order) {
        setStatus("REJECTED")
    }
end

rule "Apply VIP discount"
    salience 20
when
    $order : Order(status == "NEW")
    Customer(isVip == true, id == $order.customerId)
then
    modify($order) {
        setDiscountRate(0.10)
    }
end
```

Ý tưởng là quy tắc chặn sản phẩm thu hồi có độ ưu tiên cao hơn quy tắc ưu đãi VIP.

Cần hiểu giới hạn của salience:

- Salience điều khiển thứ tự activation được chọn, không tự định nghĩa toàn bộ chính sách nghiệp vụ.
- Salience bằng nhau vẫn cần cơ chế phá hòa của engine.
- Quy tắc ưu tiên cao có thể thay đổi facts khiến activation khác không còn hợp lệ.
- Salience không tự bảo đảm rằng hai hành động ghi vào cùng một trường sẽ được hợp nhất đúng.
- Giá trị salience quá nhiều mức có thể khiến thứ tự khó hiểu và khó bảo trì.

Dùng salience khi thứ tự thực thi thực sự là một phần của chính sách. Nếu các quy tắc nên độc lập, hãy thiết kế điều kiện và kết quả để chúng không phụ thuộc thứ tự.

### 4.2. Độ cụ thể không tự động là độ ưu tiên

Một quy tắc có điều kiện hẹp hơn có vẻ cụ thể hơn:

```text
Rule A: mọi khách hàng được miễn phí vận chuyển
Rule B: khách hàng ở vùng xa phải trả phí vận chuyển
```

Không phải engine nào cũng tự hiểu rằng Rule B nên thắng Rule A vì nó cụ thể hơn. Một số engine có chiến lược ưu tiên theo độ cụ thể, nhưng đó là chính sách cụ thể của engine hoặc framework.

Nếu quy tắc vùng xa phải ghi đè chính sách chung, hãy thể hiện điều đó bằng một cơ chế rõ ràng: ưu tiên, điều kiện loại trừ, decision table có hit policy phù hợp, hoặc bước tính quyết định cuối cùng.

## 5. Nhóm quy tắc và điều khiển phạm vi thực thi

Khi có nhiều nhóm luật phục vụ các giai đoạn nghiệp vụ khác nhau, agenda group hoặc cơ chế tương đương giúp giới hạn nhóm được xét thực thi.

Trong Drools, `agenda-group` chia các quy tắc thành nhóm. Một nhóm cần được đặt focus thì các quy tắc trong nhóm mới được ưu tiên xử lý theo cơ chế agenda.

Ví dụ:

```java
rule "Validate customer"
    agenda-group "validation"
when
    Customer(status == "NEW")
then
    ...
end

rule "Calculate discount"
    agenda-group "pricing"
when
    Order(status == "VALIDATED")
then
    ...
end
```

Ứng dụng có thể điều khiển focus của agenda group để xử lý các giai đoạn:

```java
session.getAgenda().getAgendaGroup("validation").setFocus();
session.fireAllRules();

session.getAgenda().getAgendaGroup("pricing").setFocus();
session.fireAllRules();
```

Đây là ví dụ phụ thuộc Drools. API và hành vi cụ thể cần đối chiếu phiên bản đang dùng.

Nhóm quy tắc giúp tách giai đoạn, nhưng không tự giải quyết xung đột bên trong cùng nhóm. Nếu hai quy tắc trong nhóm cùng cập nhật một trường, vẫn cần định nghĩa chính sách rõ ràng.

### 5.1. Activation group: chọn một quy tắc thắng

Drools có `activation-group` để gom các quy tắc loại trừ lẫn nhau. Khi một quy tắc trong nhóm được kích hoạt và thực thi, các activation còn lại trong cùng nhóm có thể bị hủy theo ngữ nghĩa của engine.

Ví dụ:

```java
rule "Reject sanctioned application"
    salience 100
    activation-group "loan-decision"
when
    $app : Application(sanctionsMatch == true)
then
    modify($app) {
        setDecision("REJECTED")
    }
end

rule "Approve qualified application"
    salience 10
    activation-group "loan-decision"
when
    $app : Application(score >= 700)
then
    modify($app) {
        setDecision("APPROVED")
    }
end
```

Trong ví dụ, một hồ sơ vừa có điểm cao vừa khớp danh sách hạn chế sẽ khớp cả hai quy tắc. Salience khiến quy tắc từ chối được chọn trước; khi nó fire, các activation còn lại trong activation group bị hủy theo ngữ nghĩa Drools.

Lưu ý quan trọng: activation group hủy các activation còn lại trong nhóm của agenda, không tự tạo một nhóm loại trừ riêng cho từng hồ sơ. Nếu xử lý nhiều Application trong cùng một session, activation của hồ sơ này có thể ảnh hưởng activation của hồ sơ khác. Chỉ dùng cách này khi phạm vi nhóm khớp với phạm vi nghiệp vụ, chẳng hạn một lần đánh giá một hồ sơ trong một session riêng. Nếu cần giải quyết xung đột độc lập cho từng đối tượng trong một batch, hãy tạo candidate facts có khóa đối tượng rồi tổng hợp quyết định theo từng khóa.

Activation group phù hợp khi nghiệp vụ xác định chỉ một trong các activation thuộc nhóm được thắng trong phạm vi agenda đó. Nhưng nó không thay thế việc thiết kế điều kiện và phạm vi loại trừ phù hợp. Nếu nhiều quy tắc cùng khớp, engine vẫn cần chọn activation nào được thực thi trước.

Không dùng activation group như một cách che giấu xung đột mà chưa xác định quy tắc nào phải thắng.

### 5.2. Agenda group và activation group khác nhau

| Cơ chế | Mục đích |
|---|---|
| Agenda group | Tổ chức quy tắc theo nhóm và điều khiển nhóm đang được focus |
| Activation group | Gom các quy tắc loại trừ nhau; một activation thắng có thể hủy các activation còn lại trong nhóm |
| Salience | Điều chỉnh độ ưu tiên tương đối của activation |

Tên gọi gần nhau nhưng vai trò khác nhau. Hãy chọn đúng cơ chế theo yêu cầu điều phối.

## 6. Xung đột quy tắc là gì?

Xung đột xuất hiện khi nhiều quy tắc cùng có khả năng tác động lên một quyết định hoặc trạng thái theo những cách không tương thích.

Có thể chia thành một số dạng:

### 6.1. Nhiều quy tắc ghi vào cùng một thuộc tính

```text
Rule VIP:        order.discountRate = 0.10
Rule LargeOrder: order.discountRate = 0.15
```

Nếu cả hai cùng khớp, quy tắc chạy sau có thể ghi đè giá trị trước. Kết quả phụ thuộc thứ tự thực thi nếu không có chính sách hợp nhất.

### 6.2. Một quy tắc cho phép, một quy tắc từ chối

```text
Rule A: khách hàng đủ điểm -> APPROVED
Rule B: tài khoản bị khóa -> REJECTED
```

Nếu một khách hàng vừa đủ điểm vừa bị khóa, hai quy tắc đưa ra kết luận đối nghịch. Hệ thống phải xác định điều kiện nào có quyền ưu tiên. Với nhiều nghiệp vụ, từ chối vì điều kiện an toàn hoặc pháp lý phải có ưu tiên rõ ràng hơn điều kiện thuận lợi.

### 6.3. Quy tắc tạo vòng lặp kích hoạt

```text
Rule A: status = NEW -> set status = REVIEW
Rule B: status = REVIEW -> set status = NEW
```

Hai quy tắc có thể liên tục kích hoạt lẫn nhau. Nếu không có điều kiện dừng, phiên suy luận có thể không kết thúc.

### 6.4. Nhiều quy tắc tạo tác dụng phụ

Ví dụ hai quy tắc cùng gửi thông báo, ghi nhận thanh toán hoặc phát sự kiện cho một đơn hàng. Nếu engine kích hoạt lại do facts thay đổi hoặc phiên làm việc được chạy lại, tác dụng phụ có thể lặp.

Tác dụng phụ bên ngoài thường nguy hiểm hơn việc ghi đè một thuộc tính trong bộ nhớ, vì không dễ hoàn tác. Nên tách quyết định khỏi hành động bên ngoài và dùng cơ chế idempotency hoặc outbox khi cần.

## 7. Các chính sách giải quyết xung đột

Không nên để thứ tự chạy tình cờ trở thành chính sách nghiệp vụ. Có một số cách thiết kế thường dùng.

### 7.1. Quy tắc ưu tiên tường minh

Đặt mức ưu tiên rõ cho từng lớp quyết định. Ví dụ:

| Loại quy tắc | Ưu tiên minh họa |
|---|---:|
| Vi phạm pháp lý hoặc an toàn | 100 |
| Từ chối do rủi ro | 80 |
| Điều kiện đủ tiêu chuẩn | 50 |
| Ưu đãi hoặc lợi ích | 20 |

Đây chỉ là thứ tự minh họa, không phải thang điểm chuẩn. Điều quan trọng là tổ chức nghiệp vụ thống nhất ý nghĩa của các mức ưu tiên và kiểm thử trường hợp nhiều điều kiện cùng khớp.

### 7.2. Điều kiện loại trừ lẫn nhau

Có thể viết lại điều kiện để quy tắc tổng quát không áp dụng khi quy tắc đặc biệt đã đúng:

```text
Rule StandardShipping:
    eligibleForFreeShipping
    AND NOT remoteArea

Rule RemoteAreaShipping:
    remoteArea
```

Cách này làm rõ miền áp dụng của mỗi quy tắc. Tuy nhiên, khi số điều kiện tăng, việc lặp phủ định giữa nhiều quy tắc có thể khó bảo trì. Nên gom các điều kiện dùng chung hoặc tạo bước phân loại trước.

### 7.3. Tính quyết định trong một bước tổng hợp

Thay vì để nhiều quy tắc ghi vào cùng một trường, các quy tắc có thể tạo ra kết quả ứng viên, rồi một bước tổng hợp chọn quyết định cuối.

```text
Rule A -> CandidateDiscount(10%, reason = VIP)
Rule B -> CandidateDiscount(15%, reason = LARGE_ORDER)
Rule C -> CandidateRestriction(RECALLED_PRODUCT)

Decision step:
    restrictions override discounts
    choose one discount by explicit policy
```

Bước tổng hợp có thể chọn ưu tiên, mức cao nhất, mức thấp nhất, kết hợp theo công thức hoặc từ chối nếu có xung đột không được phép.

Đây thường là thiết kế dễ kiểm thử vì chính sách chọn kết quả được đặt ở một nơi có tên và hợp đồng rõ ràng.

### 7.4. Kết hợp kết quả thay vì ghi đè

Nếu các quy tắc tạo ra các kết luận độc lập, có thể lưu chúng thành tập kết quả:

```text
DecisionFacts:
  - EligibleForDiscount(VIP)
  - EligibleForDiscount(LARGE_ORDER)
  - RequiresManualReview(HIGH_VALUE)
```

Sau đó, một bước riêng tính mức ưu đãi và trạng thái cuối. Cách này giữ được lý do của từng quy tắc và hỗ trợ audit.

Không nên lưu mọi kết quả thành Boolean rời rạc nếu cần biết nguồn gốc, thời điểm hoặc phiên bản quy tắc. Có thể dùng cấu trúc kết quả có mã lý do và thông tin giải thích.

## 8. Decision table và hit policy

Khi nhiều điều kiện và kết quả cần được quản lý có hệ thống, decision table có thể dễ đọc hơn một tập lớn quy tắc rời.

Ví dụ:

| Khách hàng VIP | Đơn hàng lớn | Vùng xa | Kết quả |
|---|---|---|---|
| Có | Không | Không | Giảm 10% |
| Không | Có | Không | Giảm 15% |
| Có | Có | Không | Theo chính sách ưu đãi cao nhất |
| Bất kỳ | Bất kỳ | Có | Tính phí vùng xa |

Một decision table cần quy định điều gì xảy ra khi nhiều hàng cùng khớp. Trong DMN, **hit policy** xác định cách xử lý các hàng khớp.

Một số hit policy thường gặp:

| Hit policy | Ý nghĩa khái quát |
|---|---|
| Unique (U) | Chỉ cho phép tối đa một hàng khớp |
| Any (A) | Có thể nhiều hàng khớp nhưng đầu ra phải tương đương |
| First (F) | Chọn hàng khớp đầu tiên theo thứ tự bảng |
| Priority (P) | Chọn đầu ra có độ ưu tiên cao nhất theo thứ tự ưu tiên được định nghĩa |
| Collect (C) | Thu thập kết quả từ các hàng khớp; có thể có phép tổng hợp |
| Rule Order (R) | Trả kết quả theo thứ tự các hàng khớp |
| Output Order (O) | Trả kết quả theo thứ tự ưu tiên đầu ra |

Khả năng hỗ trợ và cách hiển thị hit policy phụ thuộc công cụ DMN. Đừng nhầm hit policy với salience của một rule engine. Hit policy là hợp đồng chọn kết quả của decision table; salience thường ảnh hưởng thứ tự activation trong agenda.

### 8.1. First không phải lúc nào cũng là ưu tiên nghiệp vụ tốt

First có nghĩa chọn hàng khớp đầu tiên theo thứ tự bảng. Nếu ai đó sắp xếp lại bảng hoặc thêm hàng lên trước, kết quả có thể thay đổi.

Nếu thứ tự là chính sách, hãy ghi rõ điều đó và kiểm thử. Nếu nghiệp vụ có mức ưu tiên riêng cho từng kết quả, Priority có thể thể hiện ý định rõ hơn. Nếu nhiều hàng cùng khớp là lỗi mô hình, Unique giúp phát hiện xung đột thay vì âm thầm chọn một hàng.

## 9. Thứ tự thực thi, tính xác định và khả năng lặp lại

Một hệ thống có tính xác định (*deterministic*) khi cùng đầu vào và cùng cấu hình tạo ra cùng kết quả quan sát được.

Nếu hai quy tắc cùng cập nhật một trạng thái nhưng thứ tự phá hòa không được xác định, kết quả có thể thay đổi giữa các lần chạy hoặc giữa các phiên bản engine.

Để tăng tính xác định:

- Xác định chính sách ưu tiên rõ ràng.
- Không dựa vào thứ tự tệp nếu engine không cam kết.
- Tránh nhiều quy tắc cùng ghi vào một trường mà không có bước hợp nhất.
- Tránh dùng thời gian hiện tại, số ngẫu nhiên hoặc trạng thái bên ngoài trong điều kiện nếu không kiểm soát được.
- Ghi nhận phiên bản bộ luật và dữ liệu đầu vào khi cần tái hiện quyết định.
- Kiểm thử nhiều lần trên cùng bộ dữ liệu và cấu hình.

### 9.1. Thứ tự ưu tiên không thay thế tính idempotent

Một hành động idempotent có thể được thực hiện lặp lại mà trạng thái cuối không thay đổi sau lần đầu.

Ví dụ:

```text
set status = APPROVED
```

có thể idempotent nếu việc đặt cùng trạng thái nhiều lần không tạo tác dụng phụ mới.

Ngược lại:

```text
balance = balance + 100
```

không idempotent nếu được thực hiện nhiều lần.

Một rule engine có thể kích hoạt lại quy tắc khi facts thay đổi, hoặc ứng dụng có thể chạy lại cùng phiên xử lý sau lỗi. Vì vậy, hành động cần được thiết kế để không tạo ra kết quả sai khi lặp. Với thanh toán, gửi email hoặc phát sự kiện, nên có khóa idempotency hoặc cơ chế ghi nhận đã xử lý.

### 9.2. Refraction và việc tránh kích hoạt lặp

Một số engine có cơ chế refraction: cùng một tổ hợp facts không được kích hoạt lại liên tục nếu không có thay đổi liên quan hoặc điều kiện tái kích hoạt theo chính sách engine.

Cơ chế cụ thể phụ thuộc hệ thống. Không nên dựa vào refraction để thay thế điều kiện nghiệp vụ rõ ràng hoặc tính idempotent của tác dụng phụ.

Trong Drools, các thuộc tính như `no-loop` có thể ngăn một quy tắc kích hoạt lại do chính consequence của nó tạo ra thay đổi phù hợp. Đây là tùy chọn phụ thuộc Drools; nó không ngăn mọi chu trình giữa nhiều quy tắc khác nhau.

## 10. Vòng lặp suy luận và điều kiện kết thúc

Trong forward chaining, consequence có thể thêm, sửa hoặc rút facts. Các thay đổi này có thể tạo activation mới.

Ví dụ:

```text
Rule A:
  IF status = NEW
  THEN status = REVIEW

Rule B:
  IF status = REVIEW
  THEN status = NEW
```

Nếu hai quy tắc không có điều kiện bổ sung hoặc cơ chế dừng, engine có thể liên tục đổi trạng thái.

Cách khắc phục:

1. Thiết kế trạng thái theo hướng chuyển tiếp một chiều nếu nghiệp vụ cho phép.
2. Thêm điều kiện để quy tắc chỉ chạy khi trạng thái đích chưa được thiết lập.
3. Phân biệt facts đầu vào, facts suy ra và trạng thái đã xử lý.
4. Dùng nhóm hoặc giai đoạn xử lý để giới hạn phạm vi quy tắc.
5. Theo dõi số activation và số lần firing; đặt giới hạn an toàn nếu engine hỗ trợ.
6. Kiểm thử các chu trình phụ thuộc giữa các quy tắc.

Ví dụ chuyển trạng thái một chiều:

```text
NEW -> VALIDATED -> APPROVED
                   -> REJECTED
```

Không cho phép quy tắc tự động chuyển APPROVED ngược về NEW trừ khi nghiệp vụ có một sự kiện riêng và được định nghĩa rõ.

## 11. Tác dụng phụ trong consequence

Rule engine thường cho phép consequence thực hiện hành động như cập nhật fact, ghi log hoặc gọi dịch vụ. Nếu consequence gọi trực tiếp hệ thống bên ngoài, thứ tự và số lần kích hoạt trở nên rất quan trọng.

Ví dụ:

```text
Rule PaymentApproved:
  IF order.status = APPROVED
  THEN paymentGateway.charge(order)
```

Nếu rule được kích hoạt lại sau một lần cập nhật hoặc ứng dụng retry phiên làm việc, khoản thanh toán có thể bị gửi nhiều lần.

Một thiết kế an toàn hơn:

1. Quy tắc chỉ tạo quyết định `PaymentAuthorized` hoặc một command có mã định danh.
2. Ứng dụng kiểm tra quyết định và trạng thái giao dịch.
3. Một handler thực hiện thanh toán với idempotency key.
4. Kết quả bên ngoài được ghi nhận thành fact hoặc sự kiện.
5. Engine tiếp tục xử lý dựa trên kết quả đã xác nhận.

Cách tách này giúp kiểm thử phần luật mà không cần gọi dịch vụ thanh toán thật. Nó cũng cho phép retry và audit dễ hơn.

Với hệ thống cần phát sự kiện nhất quán cùng dữ liệu giao dịch, có thể dùng transactional outbox. Quy tắc tạo ý định phát sự kiện trong transaction; tiến trình riêng gửi sự kiện và đánh dấu đã xử lý.

## 12. Kiểm thử thứ tự và xung đột

Kiểm thử rule engine cần nhiều hơn việc xác nhận từng quy tắc riêng lẻ. Xung đột thường chỉ xuất hiện khi nhiều điều kiện cùng đúng.

### 12.1. Kiểm thử từng quy tắc

Với mỗi rule, kiểm tra:

- Điều kiện đúng thì consequence được áp dụng.
- Điều kiện sai thì consequence không chạy.
- Dữ liệu thiếu hoặc NULL được xử lý đúng.
- Quy tắc không thay đổi trường ngoài phạm vi dự kiến.
- Hành động có an toàn khi lặp hay không.

### 12.2. Kiểm thử nhiều quy tắc cùng khớp

Tạo các trường hợp:

| Tình huống | Điều cần xác minh |
|---|---|
| Chỉ Rule A khớp | A được thực thi |
| Chỉ Rule B khớp | B được thực thi |
| A và B cùng khớp | Chính sách xung đột được áp dụng |
| A và B cùng ghi một trường | Kết quả cuối theo hợp đồng |
| A thay đổi fact làm B mất điều kiện | B có bị hủy activation hoặc không được thực thi theo đúng ngữ nghĩa không |
| Một rule tạo điều kiện cho rule khác | Chuỗi suy luận kết thúc đúng |
| Nhiều rule tạo chu trình | Engine dừng hoặc phát hiện giới hạn |

### 12.3. Kiểm thử tính xác định

Chạy cùng bộ facts nhiều lần với cùng phiên bản luật và cấu hình. So sánh:

- Kết quả cuối.
- Danh sách rule đã fire.
- Thứ tự fire nếu thứ tự là một phần hợp đồng.
- Số activation.
- Tác dụng phụ đã phát sinh.

Nếu kết quả cuối đúng nhưng thứ tự fire khác nhau, cần xác định liệu thứ tự có thực sự quan trọng. Không nên khóa test vào thứ tự nội bộ không được engine cam kết.

### 12.4. Kiểm thử thay đổi ưu tiên

Khi sửa salience, agenda group hoặc hit policy, hãy kiểm thử các trường hợp trước và sau thay đổi. Đặc biệt kiểm tra trường hợp nhiều rule cùng khớp và trường hợp rule ưu tiên cao làm thay đổi facts khiến các rule khác không còn hợp lệ.

### 12.5. Kiểm thử hồi quy và giải thích quyết định

Với luật nghiệp vụ quan trọng, lưu bộ ví dụ đầu vào và kết quả kỳ vọng. Khi thay đổi luật, chạy lại toàn bộ bộ ví dụ để phát hiện thay đổi ngoài ý muốn.

Nên ghi lại:

- Phiên bản rule set.
- Facts đầu vào quan trọng.
- Quy tắc đã kích hoạt.
- Quyết định cuối và mã lý do.
- Các rule bị loại hoặc không được áp dụng khi engine hỗ trợ giải thích.

Thông tin này giúp audit và tái hiện quyết định, đặc biệt trong xét duyệt tín dụng, bảo hiểm, giá bán và kiểm soát rủi ro.

## 13. Những hiểu lầm thường gặp

**“Quy tắc viết trước sẽ chạy trước.”** Không đúng trừ khi engine hoặc mô hình quyết định cam kết thứ tự khai báo có ý nghĩa.

**“Salience cao hơn giải quyết mọi xung đột.”** Không đúng. Salience chỉ điều khiển thứ tự activation; nó không tự định nghĩa cách hợp nhất hai kết quả nghiệp vụ.

**“Quy tắc cụ thể hơn tự động thắng quy tắc tổng quát.”** Chỉ đúng nếu engine hoặc chính sách đã định nghĩa rõ cách xếp hạng theo độ cụ thể.

**“Agenda group và activation group giống nhau.”** Không đúng. Một cơ chế điều khiển nhóm đang được focus; cơ chế kia gom các activation loại trừ nhau.

**“Nếu mỗi rule đúng riêng lẻ thì cả bộ luật chắc chắn đúng.”** Không đúng. Xung đột thường xuất hiện khi nhiều rule cùng khớp, ghi cùng trường hoặc tạo vòng lặp.

**“Chỉ cần ngăn rule chạy hai lần.”** Không đủ. Nhiều quy tắc khác nhau có thể tạo cùng tác dụng phụ; ứng dụng cũng có thể retry. Cần idempotency và kiểm soát giao dịch.

**“Giảm số rule sẽ tự làm hệ thống dễ hiểu.”** Không nhất thiết. Điều quan trọng là mỗi rule có phạm vi rõ, kết quả có thể giải thích và xung đột được xử lý tường minh.

**“Engine tối ưu được nên không cần quan tâm thứ tự.”** Không đúng. Engine chỉ được tự do trong phạm vi ngữ nghĩa và chính sách được định nghĩa. Nếu hành động có tác dụng phụ hoặc ghi đè trạng thái, thứ tự vẫn có thể quyết định kết quả.

## 14. Quy trình thiết kế bộ luật có thể dự đoán

Khi xây dựng hoặc sửa một bộ luật nghiệp vụ, hãy đi theo trình tự:

1. **Xác định đầu vào và đầu ra**: facts nào được dùng, quyết định nào được tạo?
2. **Nhóm quy tắc theo mục tiêu**: validation, eligibility, pricing, risk hoặc fulfillment.
3. **Xác định miền áp dụng**: các điều kiện có loại trừ nhau hay có thể cùng đúng?
4. **Đánh dấu trường có thể xung đột**: quy tắc nào cùng ghi vào trạng thái, điểm, mức giá hoặc quyết định?
5. **Chọn chính sách giải quyết**: salience, nhóm, activation group, hit policy hay bước tổng hợp kết quả.
6. **Xác định điều kiện kết thúc**: rule có thể kích hoạt lại hoặc tạo chu trình không?
7. **Tách tác dụng phụ**: ưu tiên tạo quyết định/fact; thực thi hành động bên ngoài qua handler có kiểm soát.
8. **Kiểm thử tổ hợp**: nhiều rule cùng khớp, xung đột, dữ liệu thiếu, retry và chuỗi suy luận.
9. **Quan sát khi chạy**: agenda, số lần fire, thời gian và các thay đổi facts.
10. **Ghi nhận phiên bản và lý do**: giúp audit, giải thích và tái hiện kết quả.

## Kết luận

Thứ tự quy tắc, độ ưu tiên và chính sách giải quyết xung đột là ba khía cạnh liên quan nhưng khác nhau trong một bộ máy luật nghiệp vụ. Thứ tự khai báo chỉ có ý nghĩa khi mô hình hoặc engine quy định; salience và các cơ chế agenda giúp điều phối activation; hit policy của decision table xác định cách chọn kết quả khi nhiều hàng cùng khớp.

Một bộ luật đáng tin cậy phải xác định rõ các trường hợp nhiều quy tắc cùng áp dụng, tránh ghi đè không chủ ý, bảo đảm vòng suy luận có thể kết thúc và kiểm soát tác dụng phụ khi quy tắc được thực thi hoặc retry. Hãy kiểm thử tổ hợp quy tắc, quan sát agenda và lưu dấu vết quyết định để kết quả luôn có thể giải thích và tái hiện.
