# Phân biệt đạt coverage với assertion đủ sức phát hiện lỗi

## Mục tiêu

Code coverage cho biết phần nào của chương trình đã được thực thi khi chạy test. Assertion cho biết test có kiểm tra kết quả thực tế so với kết quả mong đợi hay không. Hai yếu tố này bổ trợ cho nhau nhưng không thay thế nhau. Một test suite có thể đạt line coverage hoặc branch coverage rất cao mà vẫn bỏ lọt lỗi vì assertion quá yếu, dữ liệu không kích hoạt sai lệch hoặc expected result được tính theo cùng logic sai với chương trình. Ngược lại, một assertion chính xác cũng không phát hiện được lỗi trong nhánh chưa từng chạy.

Trong phạm vi `VALIDATION_TESTING_TEST_DESIGN`, thiết kế test cần bảo đảm cả đường thực thi có ý nghĩa lẫn oracle đủ mạnh để phân biệt hành vi đúng và sai. Mục tiêu không phải tối đa hóa một tỷ lệ coverage riêng lẻ, mà là tạo bằng chứng rằng các quy tắc, nhánh và kết quả quan trọng đã được kiểm tra bằng dữ liệu phù hợp, assertion có căn cứ và khả năng truy vết rõ ràng.

Bài học này giải thích các loại coverage, lý do coverage không chứng minh chất lượng test, cách đánh giá sức mạnh assertion, cách dùng mutation testing để tìm assertion yếu, cách chọn dữ liệu làm lộ sai lệch và cách báo cáo độ đầy đủ của bộ test mà không gây hiểu nhầm.

## 1. Coverage và assertion trả lời hai câu hỏi khác nhau

Coverage trả lời: “Trong lần chạy này, những phần nào của hệ thống hoặc yêu cầu đã được chạm tới?” Assertion trả lời: “Test đã kiểm tra điều gì về kết quả và có thể thất bại khi hành vi sai hay không?”

Ví dụ, một test gọi hàm tính phí giao hàng và dòng lệnh tính tổng tiền được thực thi. Nếu test chỉ kiểm tra hàm không ném exception, line coverage có thể tăng nhưng test chưa xác minh phí có đúng hay không. Nếu phí bị tính gấp đôi, test vẫn pass.

Ngược lại, test có thể kiểm tra chính xác phí là 25.000 đồng cho một đầu vào, nhưng không đi qua nhánh miễn phí giao hàng. Assertion tốt ở một đường đi không tạo ra bằng chứng cho đường đi chưa được thực thi.

| Khía cạnh | Coverage | Assertion / oracle |
|---|---|---|
| Câu hỏi | Phần nào đã được thực thi hoặc đại diện? | Kết quả có đúng theo yêu cầu không? |
| Đơn vị thường đo | Dòng, nhánh, điều kiện, hàm, trạng thái, transition, requirement | Giá trị, trạng thái, quan hệ, side effect, bất biến, phản hồi |
| Bằng chứng | Báo cáo instrument hoặc ma trận truy vết | Kết quả so sánh và điều kiện pass/fail |
| Điểm mù | Có thể chạy code mà không phát hiện lỗi | Không kiểm tra được hành vi ở nơi test chưa đi tới |
| Cách cải thiện | Bổ sung đường đi, dữ liệu và tiêu chí bao phủ | Viết oracle độc lập, assertion cụ thể và dữ liệu có khả năng phân biệt |

Một bộ test đáng tin cậy cần cả hai: đi tới phần hành vi quan trọng và xác minh kết quả tại đó.

## 2. Các loại coverage cần phân biệt

Từ “coverage” có thể chỉ nhiều thước đo khác nhau. Trước khi đọc một con số, cần biết mẫu số và đối tượng mà nó đo.

### 2.1. Line coverage

Line coverage đo tỷ lệ dòng mã thực thi được chạy ít nhất một lần.

\[
Line\ Coverage = \frac{\text{Số dòng có thực thi}}{\text{Tổng số dòng được tính}} \times 100\%
\]

Line coverage giúp tìm đoạn code chưa được chạy. Tuy nhiên, một dòng có thể được chạy với một giá trị duy nhất trong khi các giá trị khác làm thay đổi kết quả. Một dòng có thể chứa nhiều biểu thức hoặc điều kiện, nên chạy qua dòng không có nghĩa mọi kết quả logic của nó đã được kiểm tra.

### 2.2. Statement coverage

Statement coverage đo tỷ lệ câu lệnh thực thi được thực hiện ít nhất một lần. Tùy ngôn ngữ và công cụ, statement coverage và line coverage có thể gần nhau nhưng không hoàn toàn giống nhau. Ví dụ, nhiều câu lệnh có thể nằm trên một dòng hoặc một câu lệnh có thể trải qua nhiều dòng.

Khi báo cáo, dùng tên thước đo chính xác theo công cụ và cấu hình. Không đổi tên statement coverage thành line coverage nếu công cụ đo khác.

### 2.3. Branch coverage

Branch coverage đo tỷ lệ nhánh quyết định được đi theo. Với một điều kiện `if`, thường cần kiểm tra cả kết quả true và false.

Ví dụ:

```text
if account.is_active:
    allow_login()
else:
    reject_login()
```

Chạy một test với tài khoản active chỉ bao phủ nhánh true. Cần một test khác cho nhánh false để bao phủ cả hai kết quả.

Branch coverage hữu ích hơn line coverage trong việc tìm nhánh chưa chạy, nhưng vẫn không chứng minh các giá trị đầu vào trong mỗi nhánh đã đủ đa dạng. Nếu nhánh true xử lý hạn mức, ngày hết hạn và quyền, một test đơn lẻ có thể không kiểm tra hết các điều kiện con.

### 2.4. Condition coverage

Condition coverage xem xét từng điều kiện con trong một biểu thức logic đã nhận cả true và false hay chưa.

Ví dụ:

```text
if is_owner and account_is_active:
    allow_change()
```

Có hai điều kiện: `is_owner` và `account_is_active`. Test cần làm mỗi điều kiện nhận cả true và false trong các lần chạy. Một báo cáo condition coverage cao vẫn có thể bỏ sót tương tác giữa các điều kiện hoặc không chứng minh toàn bộ quyết định được kiểm tra đúng.

### 2.5. Decision coverage và MC/DC

Decision coverage xem xét kết quả cuối của một quyết định logic, thường là true và false. Modified Condition/Decision Coverage (MC/DC) yêu cầu chứng minh từng điều kiện con có thể độc lập làm thay đổi kết quả quyết định, trong khi các điều kiện khác được giữ phù hợp.

MC/DC được dùng trong một số lĩnh vực có yêu cầu assurance cao. Đây là tiêu chí mạnh hơn branch coverage thông thường cho biểu thức nhiều điều kiện, nhưng vẫn không thay thế oracle nghiệp vụ, kiểm tra dữ liệu và kiểm thử tích hợp.

### 2.6. Function coverage

Function coverage đo tỷ lệ hàm hoặc phương thức được gọi. Một hàm được gọi không có nghĩa mọi nhánh bên trong đã chạy hoặc kết quả của hàm đã được xác minh.

### 2.7. Requirement và model coverage

Requirement coverage đo yêu cầu hoặc tiêu chí chấp nhận đã được liên kết với test. Model coverage có thể đo trạng thái, transition, guard hoặc đường đi đã được thực thi.

Những thước đo này bổ sung góc nhìn nghiệp vụ và hành vi. Tuy nhiên, việc có test liên kết với một requirement không có nghĩa assertion trong test đủ mạnh. Tương tự, đi qua một transition trong state machine không chứng minh side effect của transition đúng.

### 2.8. Không gộp các loại coverage thành một tỷ lệ chung

Không nên cộng line coverage, requirement coverage và transition coverage thành một tỷ lệ tổng hợp tùy ý. Chúng có mẫu số và ý nghĩa khác nhau. Báo cáo từng thước đo cùng phạm vi, công cụ, loại trừ và phiên bản nguồn.

## 3. Vì sao coverage cao vẫn có thể bỏ lọt lỗi?

Coverage ghi nhận việc thực thi, không ghi nhận đầy đủ sức phân biệt của assertion. Có nhiều cách một test suite đạt coverage cao nhưng không phát hiện được lỗi.

### 3.1. Code chạy nhưng không có assertion có ý nghĩa

Test có thể gọi hàm, chạy qua nhánh và kết thúc bình thường nhưng không kiểm tra giá trị trả về, trạng thái hoặc side effect. Một test chỉ xác minh “không có exception” không đủ nếu yêu cầu còn quy định kết quả cụ thể.

### 3.2. Assertion quá rộng

Các assertion như `result is not null`, `status is not empty` hoặc HTTP status bằng 200 có thể chấp nhận nhiều kết quả sai.

Ví dụ, API trả về HTTP 200 nhưng body ghi đơn hàng bị từ chối, tổng tiền sai hoặc trạng thái không đúng. Nếu yêu cầu là xác nhận đơn và tính đúng tổng tiền, kiểm tra status code đơn lẻ chưa đủ.

### 3.3. Dữ liệu không làm lộ sai lệch

Giả sử hàm cộng phí giao hàng bị lỗi chỉ khi có giảm giá. Nếu test dùng đơn không giảm giá, nhánh được chạy vẫn có thể không phân biệt được kết quả đúng và sai. Dữ liệu cần được chọn để kích hoạt các điều kiện có ảnh hưởng đến hành vi.

### 3.4. Chỉ kiểm tra trạng thái cuối

Một chuỗi có thể đi qua nhiều trạng thái sai rồi vô tình kết thúc ở trạng thái đúng. Nếu yêu cầu quy định từng bước hoặc side effect trung gian, chỉ assertion trạng thái cuối có thể che lỗi.

### 3.5. Expected result dùng lại logic của SUT

Nếu test gọi cùng hàm tính phí để tạo expected value, lỗi trong hàm có thể xuất hiện ở cả actual và expected. Hai giá trị bằng nhau nhưng đều sai.

Expected result nên đến từ bảng quy tắc, ví dụ tính độc lập đã được xác minh, fixture chuẩn hoặc oracle có thẩm quyền.

### 3.6. Assertion kiểm tra chi tiết không thuộc yêu cầu

Một test có thể có nhiều assertion nhưng chỉ kiểm tra định dạng log hoặc chi tiết nội bộ không đại diện cho hành vi người dùng. Số lượng assertion lớn không đồng nghĩa sức phát hiện lỗi cao.

### 3.7. Test không kiểm tra điều không được phép xảy ra

Với một yêu cầu bị từ chối, test chỉ xác minh phản hồi lỗi mà không kiểm tra trạng thái có thay đổi, giao dịch có được tạo hoặc thông báo có bị gửi không. Hệ thống có thể trả lỗi đúng nhưng vẫn thực hiện side effect sai.

## 4. Sức mạnh của assertion và chất lượng oracle

Assertion là điều kiện cụ thể mà test dùng để quyết định pass/fail. Oracle là nguồn hoặc cơ chế xác định kết quả đúng. Assertion mạnh cần kiểm tra thuộc tính quan trọng bằng một oracle có căn cứ.

### 4.1. Assertion phải gắn với yêu cầu hoặc rủi ro

Trước khi viết assertion, xác định:

- Quy tắc hoặc hành vi nào đang được kiểm tra?
- Dữ liệu nào làm quy tắc đó có hiệu lực?
- Kết quả quan sát nào chứng minh quy tắc được thực hiện?
- Điều gì phải giữ nguyên hoặc không được xảy ra?
- Expected result lấy từ nguồn nào?

Không thêm assertion chỉ để tăng số lượng. Mỗi assertion cần đóng góp bằng chứng cho mục tiêu test.

### 4.2. Kiểm tra giá trị chính xác khi hợp đồng yêu cầu

Nếu yêu cầu quy định tổng tiền phải là 135.000 đồng, assertion nên kiểm tra đúng giá trị theo đơn vị và quy tắc làm tròn đã xác định. Kiểm tra `total > 0` chỉ chứng minh có một giá trị dương.

Với dữ liệu số thực, chọn phép so sánh theo hợp đồng. Tiền tệ thường cần decimal hoặc đơn vị nhỏ nhất nguyên; không dùng tolerance tùy tiện để che sai lệch một đơn vị tiền.

### 4.3. Kiểm tra kiểu, cấu trúc và quan hệ

Kết quả có thể có giá trị nhìn đúng nhưng sai kiểu hoặc cấu trúc. Ví dụ, mã định danh `00123` phải là chuỗi; nếu được trả thành số `123`, dữ liệu đã mất thông tin.

Với object hoặc response, kiểm tra:

- Kiểu trường quan trọng.
- Trường bắt buộc và trường tùy chọn.
- Giá trị cụ thể.
- Quan hệ giữa các trường.
- Số lượng và thứ tự phần tử nếu có ý nghĩa.
- Trường không được xuất hiện hoặc không được tiết lộ.

### 4.4. Kiểm tra trạng thái và side effect

Khi test thay đổi một đối tượng nghiệp vụ, xác minh trạng thái trước/sau, lịch sử, sự kiện, giao dịch và dữ liệu liên quan. Với thao tác bị từ chối, kiểm tra dữ liệu phải giữ nguyên và side effect không được tạo.

### 4.5. Kiểm tra bất biến

Bất biến là thuộc tính phải đúng trong mọi trạng thái hoặc sau một nhóm hành động. Ví dụ:

- Số lượng đã giữ không vượt số lượng khả dụng.
- Một mã giao dịch không tạo hai lần ghi nhận thanh toán.
- Đơn đã hủy không tiếp tục quy trình giao hàng thông thường.
- Người dùng không đọc được dữ liệu ngoài phạm vi quyền.
- Tổng tiền bằng tổng các thành phần theo công thức đã phê duyệt.

Bất biến có thể được kiểm tra sau từng bước trong một sequence, giúp phát hiện thời điểm dữ liệu bắt đầu sai.

### 4.6. Kiểm tra phản hồi và tác động âm

Với nhánh từ chối, assertion cần kiểm tra cả phản hồi được phép và những tác động không được phép. Ví dụ, khi người dùng không có quyền hủy đơn:

- Yêu cầu bị từ chối theo hợp đồng.
- Trạng thái đơn giữ nguyên.
- Không tạo yêu cầu hoàn tiền.
- Không phát sự kiện hủy.
- Không gửi thông báo hủy.
- Không tiết lộ dữ liệu không thuộc quyền.

Chỉ chọn những tác động có liên quan đến quy tắc đang kiểm tra; tránh biến một test thành danh sách assertion không có mục tiêu.

## 5. Ví dụ: cùng coverage nhưng sức phát hiện khác nhau

Giả sử hàm tính tổng tiền đơn hàng áp dụng giảm giá và phí giao hàng:

```text
subtotal = 100000
discount = 10000
shipping = 25000
expected total = subtotal - discount + shipping = 115000
```

Đoạn xử lý minh họa:

```text
function calculateTotal(subtotal, discount, shipping) {
    if (discount > 0) {
        subtotal = subtotal - discount
    }
    return subtotal + shipping
}
```

Hai test dưới đây có thể cùng chạy qua nhánh `discount > 0`, vì vậy đóng góp branch coverage giống nhau.

**Test A — Assertion yếu**

```text
actual = calculateTotal(100000, 10000, 25000)
assert actual > 0
```

Test A pass với `115000`, nhưng cũng pass nếu lỗi khiến hàm trả `125000`, `135000` hoặc một giá trị dương khác.

**Test B — Assertion có khả năng phát hiện sai lệch**

```text
actual = calculateTotal(100000, 10000, 25000)
assert actual == 115000
```

Test B phát hiện lỗi làm thay đổi tổng tiền với dữ liệu này. Expected value được tính độc lập từ quy tắc, không gọi lại hàm `calculateTotal`.

Ví dụ này cho thấy cùng một nhánh được thực thi nhưng sức phát hiện lỗi khác nhau. Test B vẫn chưa bao phủ nhánh không giảm giá, giá trị biên hoặc các quy tắc khác; assertion mạnh không thay thế việc thiết kế thêm đường đi.

## 6. Chọn dữ liệu để assertion có thể phân biệt hành vi

Assertion chính xác vẫn có thể không phát hiện lỗi nếu dữ liệu được chọn không làm lộ sai lệch. Dữ liệu nên được chọn theo lớp tương đương, giá trị biên, bảng quyết định và rủi ro.

### 6.1. Tránh dữ liệu khiến nhiều công thức cho cùng kết quả

Nếu kiểm tra phép tính `subtotal - discount + shipping`, chọn dữ liệu sao cho các lỗi phổ biến tạo kết quả khác nhau. Ví dụ, nếu `discount = 0`, lỗi bỏ qua giảm giá có thể không lộ ra. Nếu `shipping = 0`, lỗi cộng phí giao hàng có thể không lộ.

Với một test mục tiêu kiểm tra áp dụng giảm giá, dùng discount dương và shipping dương. Tạo test riêng cho trường hợp không giảm giá.

### 6.2. Chọn dữ liệu đại diện cho các lớp

Ví dụ với phí giao hàng:

| Lớp | Dữ liệu | Kỳ vọng |
|---|---|---|
| Đơn dưới ngưỡng miễn phí | Subtotal 199.000 | Tính phí chuẩn |
| Đơn đúng ngưỡng | Subtotal 200.000 | Áp dụng quy tắc tại ngưỡng |
| Đơn trên ngưỡng | Subtotal 200.001 | Áp dụng miễn phí nếu quy tắc là từ ngưỡng trở lên |
| Khu vực có phụ phí | Subtotal hợp lệ, vùng xa | Cộng phụ phí theo bảng vùng |
| Mã giảm giá không hợp lệ | Mã hết hạn | Không giảm tiền; phản hồi theo hợp đồng |

Các con số là ví dụ. Thay bằng ngưỡng và công thức đã được phê duyệt.

### 6.3. Dùng giá trị biên

Với ngưỡng miễn phí giao hàng là 200.000 đồng, chọn các giá trị sát ngưỡng:

- 199.999 đồng: dưới ngưỡng.
- 200.000 đồng: đúng ngưỡng.
- 200.001 đồng: trên ngưỡng.

Ba giá trị giúp phát hiện lỗi dùng `>` thay cho `>=`, sai kiểu làm tròn hoặc so sánh trên trường chưa được chuẩn hóa.

### 6.4. Dùng bảng quyết định cho tương tác

Nếu miễn phí giao hàng phụ thuộc cả giá trị đơn, loại thành viên và khu vực, kiểm tra từng điều kiện riêng lẻ chưa đủ. Dùng bảng quyết định để xác định các tổ hợp làm thay đổi kết quả. Mỗi rule quan trọng cần test có assertion về phí và trạng thái ưu đãi.

### 6.5. Kiểm tra giá trị đối kháng và mutation-oriented data

Hãy tự hỏi nếu một lỗi phổ biến xuất hiện, dữ liệu hiện tại có khiến assertion thất bại không? Ví dụ:

- Nếu toán tử `>=` bị đổi thành `>`, test nào thất bại?
- Nếu discount bị cộng thay vì trừ, test nào thất bại?
- Nếu phí vùng xa bị bỏ qua, test nào thất bại?
- Nếu mã định danh bị parse thành số, test nào phát hiện mất số 0 đầu?
- Nếu quyền sở hữu bị bỏ qua, test nào phát hiện dữ liệu bị lộ?

Nếu không có test nào thất bại cho một sai lệch quan trọng, cần bổ sung dữ liệu hoặc assertion.

## 7. Assertion yếu thường gặp và cách cải thiện

| Assertion yếu | Vì sao chưa đủ | Assertion mạnh hơn |
|---|---|---|
| `result != null` | Chấp nhận mọi giá trị khác null | Kiểm tra kiểu, giá trị và thuộc tính theo hợp đồng |
| `status == 200` | HTTP thành công không chứng minh nghiệp vụ thành công | Kiểm tra mã kết quả, body, trạng thái và tác động nghiệp vụ |
| `count > 0` | Không xác minh số lượng chính xác | Kiểm tra count mong đợi và quan hệ dữ liệu |
| `message contains "success"` | Có thể thành công giả hoặc thông báo sai ngữ cảnh | Kiểm tra kết quả nghiệp vụ, mã và nội dung cần thiết |
| `no exception` | Không chứng minh kết quả đúng | Kiểm tra output, trạng thái và bất biến |
| `list is not empty` | Có thể chứa phần tử sai hoặc trùng | Kiểm tra số lượng, định danh, nội dung và thứ tự nếu cần |
| `object.status == CANCELLED` | Không kiểm tra hoàn tiền hoặc side effect | Kiểm tra trạng thái, yêu cầu hoàn tiền và sự kiện theo quy tắc |
| So sánh actual với hàm expected dùng chung implementation | Lỗi có thể lặp ở cả hai phía | Dùng oracle độc lập hoặc fixture chuẩn |
| Snapshot toàn bộ object không phân loại trường | Dễ bỏ sót trường quan trọng hoặc vỡ vì metadata không ổn định | Assert rõ thuộc tính nghiệp vụ; snapshot dùng có kiểm soát |
| Kiểm tra log có một dòng | Không chứng minh nội dung hoặc tác động đúng | Kiểm tra event ID, loại, payload và số lần phát nếu hợp đồng yêu cầu |

Assertion mạnh không nhất thiết dài. Một phép so sánh chính xác có oracle tốt có thể giá trị hơn nhiều assertion chung chung.

## 8. Mutation testing: kiểm tra test có phát hiện được lỗi giả lập không

Mutation testing đánh giá sức phát hiện của test bằng cách tạo những thay đổi nhỏ có chủ đích trong mã nguồn, gọi là mutant, rồi chạy lại test suite. Nếu test thất bại vì thay đổi đó, mutant được xem là bị kill. Nếu test vẫn pass, mutant sống sót (survived) và có thể chỉ ra khoảng trống trong dữ liệu hoặc assertion.

Mutation testing không chứng minh test suite hoàn hảo. Nó là kỹ thuật đánh giá bổ sung, cần diễn giải theo loại mutant và phạm vi áp dụng.

### 8.1. Các mutation operator phổ biến

- Thay `>` bằng `>=` hoặc ngược lại.
- Thay `==` bằng `!=`.
- Đảo điều kiện boolean.
- Bỏ một điều kiện trong biểu thức `AND`/`OR`.
- Thay `+` bằng `-`, `*` hoặc `/`.
- Thay giá trị hằng hoặc ngưỡng.
- Bỏ lời gọi hàm hoặc side effect.
- Thay giá trị trả về.
- Bỏ kiểm tra quyền hoặc trạng thái.

Các thay đổi này đại diện cho những lỗi lập trình thường gặp. Công cụ mutation có thể sinh tự động một phần, nhưng nhóm vẫn cần chọn operator phù hợp với ngôn ngữ và miền nghiệp vụ.

### 8.2. Ví dụ mutation cho phí giao hàng

Code đúng:

```text
if subtotal >= 200000:
    shipping = 0
else:
    shipping = 25000
```

Mutant M1 đổi `>=` thành `>`.

- Test với subtotal 250.000 không phát hiện M1 vì cả code đúng và mutant đều miễn phí.
- Test với subtotal 199.999 cũng không phát hiện M1 vì cả hai đều tính phí.
- Test với subtotal đúng 200.000 sẽ phát hiện M1 vì code đúng miễn phí còn mutant tính phí.

Do đó, một suite có branch coverage 100% nhưng không có dữ liệu đúng tại ngưỡng vẫn có thể để mutant sống sót.

### 8.3. Mutation score

Một cách báo cáo phổ biến:

\[
Mutation\ Score = \frac{\text{Mutant bị kill}}{\text{Mutant có thể đánh giá}} \times 100\%
\]

Mẫu số cần được định nghĩa rõ. Mutant không biên dịch, không thể chạy hoặc tương đương về hành vi có thể phải loại khỏi mẫu số theo chính sách công cụ. Báo cáo nên ghi số mutant được tạo, bị kill, sống sót, lỗi môi trường và mutant bị loại.

Không so sánh mutation score giữa hai dự án nếu tập operator, phạm vi code, quy tắc loại mutant và cấu hình công cụ khác nhau.

### 8.4. Mutant tương đương

Một mutant tương đương (equivalent mutant) tạo ra hành vi không thể phân biệt với chương trình gốc trong miền đầu vào hợp lệ. Test không kill được mutant đó không nhất thiết là thiếu sót.

Việc xác định tương đương có thể khó. Ghi lý do loại trừ và giữ thông tin để người rà soát hiểu mẫu số. Không tự động coi mọi mutant sống sót là tương đương.

### 8.5. Cách xử lý mutant sống sót

Khi mutant sống sót:

1. Xác định thay đổi mà mutant thực hiện.
2. Xác định miền đầu vào hoặc nhánh có thể làm thay đổi kết quả.
3. Kiểm tra test hiện tại có đi tới đoạn code đó không.
4. Kiểm tra assertion có phân biệt kết quả gốc và mutant không.
5. Bổ sung test nếu thay đổi đại diện cho lỗi có thể xảy ra và thuộc phạm vi yêu cầu.
6. Nếu mutant tương đương hoặc ngoài phạm vi, ghi rõ lý do và không ép thêm test vô ích.

Mutation testing giúp trả lời câu hỏi “test có phát hiện một số lỗi cụ thể không?”, trong khi code coverage trả lời “đoạn code có được chạy không?”. Hai kết quả nên được xem cùng nhau.

## 9. Thiết kế test có khả năng phát hiện lỗi theo từng mục tiêu

### 9.1. Tính toán nghiệp vụ

Với phép tính, expected value cần được xác định độc lập từ công thức đã phê duyệt. Dùng dữ liệu làm các thành phần khác 0 khi cần phân biệt phép cộng, trừ, nhân, chia hoặc thứ tự áp dụng.

Ví dụ, với tổng tiền `subtotal - discount + shipping`, test nên có ít nhất:

- Giảm giá bằng 0.
- Giảm giá dương.
- Phí giao hàng bằng 0.
- Phí giao hàng dương.
- Giá trị sát ngưỡng giảm giá hoặc miễn phí.
- Trường hợp làm tròn theo quy tắc.

Không cần gộp mọi trường hợp vào một test. Mỗi test nên có mục tiêu rõ và dữ liệu giúp phân biệt lỗi liên quan.

### 9.2. Phân quyền

Coverage nhánh cho điều kiện quyền cần đi cùng assertion về dữ liệu và side effect. Test chủ sở hữu được phép sửa và người không phải chủ sở hữu bị từ chối. Với trường hợp bị từ chối, xác minh dữ liệu không thay đổi và không có sự kiện cập nhật.

### 9.3. Chuyển trạng thái

Một test đi qua tất cả trạng thái có thể đạt state coverage nhưng vẫn bỏ sót transition sai thứ tự hoặc action không đúng. Kiểm tra trạng thái sau từng event, side effect và các transition không hợp lệ quan trọng.

### 9.4. API và tích hợp

HTTP status code chỉ là một phần oracle. Kiểm tra schema, mã nghiệp vụ, giá trị, quyền, tính nhất quán dữ liệu và tác động ở dependency. Với timeout, xác minh cả tình huống dependency chưa thực hiện và đã thực hiện nhưng phản hồi bị mất nếu hệ thống hỗ trợ.

### 9.5. Parser và chuyển đổi dữ liệu

Line coverage trong parser không chứng minh dữ liệu giữ nguyên ý nghĩa. Assertion nên kiểm tra kiểu, số bản ghi, quan hệ, Unicode, số 0 đầu, decimal và thời điểm sau chuyển đổi. Dùng semantic equivalence hoặc round-trip relation khi phù hợp.

## 10. Quy trình đánh giá coverage và sức mạnh assertion

Một quy trình thực tế có thể áp dụng cho một tính năng hoặc test suite hiện có.

### Bước 1: Xác định phạm vi đo

Ghi rõ module, file, package hoặc use case được tính. Nêu công cụ, phiên bản, cấu hình loại trừ và loại coverage. Không so sánh các báo cáo có phạm vi khác nhau mà không chuẩn hóa.

### Bước 2: Xem phần chưa được thực thi

Dùng báo cáo để xác định dòng, nhánh, điều kiện, hàm, transition hoặc requirement chưa được bao phủ. Phân loại phần bỏ trống theo rủi ro và lý do, không bổ sung test chỉ để tô xanh báo cáo.

### Bước 3: Xem assertion tại từng điểm quan trọng

Với các test chạm vào logic quan trọng, kiểm tra chúng có xác minh:

- Kết quả chính xác.
- Trạng thái và dữ liệu liên quan.
- Side effect phải xảy ra.
- Side effect không được xảy ra.
- Quy tắc biên và tương tác điều kiện.
- Bằng chứng đủ để chẩn đoán.

### Bước 4: Đánh giá tính độc lập của oracle

Xác định expected result lấy từ đâu. Nếu expected được tính bằng cùng hàm hoặc cùng logic với SUT, tìm nguồn độc lập như công thức, bảng quy tắc, fixture đã xác minh hoặc kết quả chuẩn.

### Bước 5: Chọn sai lệch giả định để thử sức test

Đưa ra các lỗi đại diện: đổi toán tử, bỏ điều kiện, thay ngưỡng, bỏ side effect hoặc trả sai trạng thái. Hỏi test nào sẽ thất bại. Có thể dùng mutation testing để tự động hóa một phần bước này.

### Bước 6: Bổ sung test có mục tiêu

Nếu thiếu đường thực thi, bổ sung test để đi tới nhánh đó. Nếu code đã chạy nhưng assertion yếu, cải thiện oracle hoặc dữ liệu. Nếu cả hai đều thiếu, thiết kế test mới có đầy đủ tiền điều kiện, dữ liệu, hành động và expected result.

### Bước 7: Đánh giá lại và báo cáo

Chạy lại suite, kiểm tra coverage và mutation result nếu có. Báo rõ thước đo, mẫu số, test pass/fail, mutant sống sót, giới hạn và rủi ro còn lại.

## 11. Ví dụ đánh giá một test suite

Giả sử một tính năng áp dụng ưu đãi có quy tắc:

1. Đơn từ 200.000 đồng trở lên được miễn phí giao hàng.
2. Mã giảm giá hợp lệ giảm 10% giá trị hàng.
3. Phí giao hàng được tính sau khi kiểm tra điều kiện miễn phí.
4. Nếu mã không hợp lệ, không áp dụng giảm giá và trả lý do phù hợp.

Các quy tắc là ví dụ; hệ thống thực tế cần dùng hợp đồng được phê duyệt.

### 11.1. Bộ test ban đầu

| Test | Dữ liệu | Assertion | Nhận xét |
|---|---|---|---|
| T1 | Subtotal 250.000; mã hợp lệ; shipping 25.000 | `total > 0` | Assertion yếu; không kiểm tra tổng tiền |
| T2 | Subtotal 150.000; mã không hợp lệ | HTTP 200 | Không chứng minh mã bị từ chối đúng hoặc tiền không đổi |
| T3 | Subtotal 250.000; mã không hợp lệ | `discount == 0` | Kiểm tra được một thuộc tính nhưng chưa xác minh phí và tổng tiền |

Giả sử báo cáo cho thấy cả nhánh có mã hợp lệ và không hợp lệ đã chạy. Branch coverage của phần quyết định mã có thể đạt 100%. Tuy nhiên, T1 không xác minh công thức, T2 chỉ kiểm tra status code và không có test tại ngưỡng 200.000 đồng.

### 11.2. Lỗi có thể sống sót

- Mutant A: đổi điều kiện miễn phí từ `subtotal >= 200000` thành `subtotal > 200000`.
- Mutant B: cộng discount vào subtotal thay vì trừ.
- Mutant C: bỏ qua phí giao hàng.
- Mutant D: khi mã không hợp lệ vẫn trả lý do “đã áp dụng”.

Với dữ liệu hiện tại, mutant A có thể sống sót vì không có test đúng ngưỡng. Mutant B hoặc C có thể sống sót vì T1 chỉ kiểm tra `total > 0`. Mutant D có thể sống sót vì T2 chỉ kiểm tra HTTP 200.

### 11.3. Bộ test được cải thiện

| Test | Dữ liệu | Assertion trọng tâm |
|---|---|---|
| T1 | Subtotal 250.000; mã hợp lệ; shipping 25.000 | Discount 25.000; shipping 0; total 225.000 theo quy tắc minh họa |
| T2 | Subtotal 150.000; mã không hợp lệ; shipping 25.000 | Discount 0; shipping 25.000; total 175.000; mã bị từ chối với lý do đúng |
| T3 | Subtotal 199.999; mã hợp lệ | Phí giao hàng được tính; tổng tiền đúng |
| T4 | Subtotal 200.000; mã hợp lệ | Miễn phí giao hàng đúng tại ngưỡng; tổng tiền đúng |
| T5 | Subtotal 200.001; mã hợp lệ | Miễn phí giao hàng trên ngưỡng; tổng tiền đúng |

Sau khi cải thiện, cần chạy lại coverage và mutation testing. Tỷ lệ coverage có thể không thay đổi nếu các nhánh đã được chạy, nhưng sức phát hiện lỗi tăng lên vì dữ liệu và assertion phân biệt được các sai lệch.

## 12. Báo cáo coverage có trách nhiệm

Một báo cáo tốt không chỉ ghi phần trăm. Nó giúp người đọc hiểu phần nào đã được kiểm tra, bằng chứng có chất lượng ra sao và rủi ro nào còn lại.

### 12.1. Những thông tin nên có

- Loại coverage: line, statement, branch, condition, function, requirement hoặc model.
- Phạm vi và phiên bản code/model/requirement.
- Công cụ, cấu hình và quy tắc loại trừ.
- Tử số, mẫu số và tỷ lệ.
- Các nhánh hoặc yêu cầu quan trọng chưa được bao phủ.
- Chất lượng assertion ở các đường đi rủi ro cao.
- Mutation score và cách xử lý mutant tương đương nếu có.
- Test đã thiết kế, đã thực thi, pass, fail hoặc blocked.
- Rủi ro còn lại và quyết định chấp nhận.

### 12.2. Ví dụ bảng báo cáo

| Chỉ số | Kết quả minh họa | Diễn giải |
|---|---:|---|
| Line coverage | 94% | Còn một số dòng chưa chạy; cần xem mức rủi ro |
| Branch coverage | 88% | Một số nhánh chưa được thực thi |
| Requirement coverage | 100% liên kết | Mọi requirement có test liên kết, nhưng cần đánh giá assertion và kết quả chạy |
| Critical rule assertion review | 7/9 đạt | Hai rule cần cải thiện oracle |
| Mutation score | 76% | Có mutant sống sót cần phân tích |

Các số trên chỉ minh họa cách trình bày. Không dùng chúng như ngưỡng chất lượng chung cho mọi dự án. Một tỷ lệ cao không tự động có nghĩa release an toàn; mức chấp nhận cần theo rủi ro và tiêu chuẩn của sản phẩm.

### 12.3. Phân biệt test được thiết kế và test có bằng chứng

Một requirement có test case được viết nhưng test chưa chạy không nên được báo là đã xác minh. Nên phân biệt:

- **Designed:** test đã được thiết kế và review.
- **Executed:** test đã chạy trong môi trường xác định.
- **Passed:** assertion đã pass trong lần chạy đó.
- **Failed:** có ít nhất một assertion thất bại.
- **Blocked:** không thể chạy hoặc kết luận do dependency, môi trường hoặc dữ liệu.
- **Waived / excluded:** được loại trừ theo quyết định có ghi nhận.

Coverage của lần chạy cần gắn với commit, build hoặc phiên bản cụ thể. Test pass ở một phiên bản không chứng minh code đã thay đổi vẫn giữ hành vi.

## 13. Những giới hạn cần hiểu

### 13.1. 100% code coverage không chứng minh không còn lỗi

Ngay cả khi mọi dòng và nhánh được thực thi, có thể vẫn thiếu dữ liệu biên, tổ hợp nhiều điều kiện, concurrency, lỗi dependency, assertion về side effect hoặc yêu cầu chưa được mô hình hóa.

### 13.2. Mutation score cao cũng không chứng minh đầy đủ

Mutation testing chỉ đánh giá những thay đổi mà operator tạo ra trong phạm vi được chọn. Nó có thể không mô phỏng mọi lỗi kiến trúc, lỗi yêu cầu, lỗi tích hợp hoặc vấn đề môi trường. Một score cao cần được xem cùng review test, risk coverage và bằng chứng nghiệp vụ.

### 13.3. Assertion nhiều không đồng nghĩa assertion mạnh

Nhiều assertion có thể lặp lại cùng một thuộc tính hoặc kiểm tra chi tiết không quan trọng. Ưu tiên assertion gắn với quy tắc, kết quả, bất biến và tác động cần bảo vệ.

### 13.4. Snapshot có thể che thay đổi sai

Snapshot testing hữu ích với cấu trúc lớn, nhưng nếu snapshot được cập nhật tự động khi test fail mà không review, thay đổi sai có thể được chấp nhận. Xác định phần nào trong snapshot là hợp đồng và review diff có ý nghĩa.

### 13.5. Coverage phụ thuộc công cụ và cấu hình

Các công cụ có thể tính coverage khác nhau đối với code sinh tự động, macro, async, template hoặc nhánh không thể chạy. Cần hiểu cách instrument và loại trừ trước khi diễn giải số liệu.

## 14. Lỗi thường gặp khi đánh giá chất lượng test

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Coi coverage cao là test tốt | Bỏ qua oracle và dữ liệu | Review assertion cùng coverage |
| Chỉ nhìn line coverage | Bỏ sót nhánh và điều kiện | Xem branch/condition coverage theo rủi ro |
| Chỉ kiểm tra status code | Bỏ sót sai lệch nghiệp vụ trong body hoặc dữ liệu | Kiểm tra mã nghiệp vụ, giá trị và side effect |
| Dùng assertion `not null` cho kết quả quan trọng | Chấp nhận nhiều giá trị sai | Kiểm tra kiểu, giá trị và quan hệ cụ thể |
| Expected dùng cùng implementation | Lỗi lặp ở actual và expected | Tạo oracle độc lập |
| Dùng dữ liệu không phân biệt mutant | Sai lệch vẫn pass | Chọn dữ liệu biên và giá trị làm thay đổi quyết định |
| Chỉ kiểm tra trạng thái cuối | Bỏ sót sai lệch trung gian | Assertion sau các bước quan trọng |
| Không kiểm tra side effect âm | Tác động sai vẫn xảy ra khi phản hồi bị từ chối | Xác minh dữ liệu giữ nguyên và event không được phát |
| Tăng assertion không có mục tiêu | Test khó bảo trì và nhiều nhiễu | Gắn mỗi assertion với rule hoặc rủi ro |
| Coi mutant sống sót nào cũng là lỗi test | Tạo test vô ích cho mutant tương đương | Phân tích và ghi lý do loại trừ |
| Báo tỷ lệ mà không nêu mẫu số | Người đọc hiểu sai mức bao phủ | Ghi loại coverage, phạm vi và mẫu số |

## 15. Checklist đánh giá coverage và assertion

- [ ] Loại coverage và phạm vi đo được ghi rõ.
- [ ] Line/statement, branch, condition, function, requirement và model coverage không bị đánh đồng.
- [ ] Các nhánh và quy tắc rủi ro cao có test được thực thi.
- [ ] Mỗi test có mục tiêu và nguồn yêu cầu hoặc rủi ro.
- [ ] Expected result đến từ oracle độc lập và có thẩm quyền.
- [ ] Assertion kiểm tra giá trị, kiểu, cấu trúc hoặc trạng thái cụ thể khi hợp đồng yêu cầu.
- [ ] Dữ liệu được chọn có thể phân biệt hành vi đúng và các sai lệch quan trọng.
- [ ] Giá trị biên và tổ hợp điều kiện được xem xét.
- [ ] Side effect phải xảy ra và không được xảy ra được xác minh.
- [ ] Trạng thái trung gian được kiểm tra khi có ý nghĩa.
- [ ] Bất biến được kiểm tra sau các bước quan trọng.
- [ ] Mutation testing được dùng khi phù hợp và mutant sống sót được phân tích.
- [ ] Mutant tương đương hoặc ngoài phạm vi được ghi nhận có căn cứ.
- [ ] Test được phân biệt giữa designed, executed, passed, failed và blocked.
- [ ] Báo cáo nêu rõ giới hạn, phần chưa bao phủ và rủi ro còn lại.

Coverage cho biết test đã đi đến đâu; assertion và oracle quyết định test có thể nhận ra sai lệch nào. Muốn đánh giá chất lượng thiết kế test, cần xem cả hai cùng dữ liệu, yêu cầu và rủi ro. Một bộ test tốt không chỉ làm cho nhiều dòng hoặc nhánh được chạy, mà còn phải thất bại khi một quy tắc quan trọng bị vi phạm và cung cấp bằng chứng đủ rõ để xác định điều gì đã sai.
