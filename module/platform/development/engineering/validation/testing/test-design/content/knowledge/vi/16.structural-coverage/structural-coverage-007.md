# Kết hợp thông tin coverage với kỹ thuật hộp đen

Kiểm thử hộp đen bắt đầu từ yêu cầu, dữ liệu đầu vào và hành vi quan sát được. Kiểm thử cấu trúc (white-box) xem xét cách mã nguồn thực thi, chẳng hạn câu lệnh, nhánh điều kiện hoặc điều kiện con đã được chạy hay chưa. Hai góc nhìn này bổ trợ cho nhau: kỹ thuật hộp đen giúp xác định điều gì cần đúng với người dùng và nghiệp vụ; thông tin coverage cho biết những phần nào của triển khai chưa được thực thi bởi bộ test hiện tại.

Nếu chỉ dùng kỹ thuật hộp đen, một số nhánh xử lý ít gặp hoặc điều kiện ẩn trong mã có thể chưa được kích hoạt. Nếu chỉ chạy theo báo cáo coverage, nhóm có thể tạo dữ liệu để đi qua mã mà không xác minh được hành vi có ý nghĩa. Cách kết hợp hiệu quả là dùng coverage như tín hiệu chẩn đoán để đặt câu hỏi về khoảng trống, sau đó quay lại yêu cầu và kỹ thuật hộp đen để thiết kế test có đầu vào, expected result và khả năng truy vết rõ ràng.

Trong **VALIDATION_TESTING_TEST_DESIGN**, mục tiêu là biến yêu cầu và quy tắc nghiệp vụ thành test case có ý nghĩa. Bài viết này trình bày các loại coverage cấu trúc thường gặp, cách đọc báo cáo, cách liên kết chúng với phân lớp tương đương, giá trị biên, bảng quyết định và chuyển trạng thái, cùng một quy trình tạo test bổ sung mà không biến phần trăm coverage thành mục tiêu duy nhất.

## 1. Hai góc nhìn kiểm thử bổ trợ nhau

| Góc nhìn | Điểm xuất phát | Câu hỏi chính | Ví dụ |
|---|---|---|---|
| Hộp đen (black-box) | Yêu cầu, quy tắc nghiệp vụ, hợp đồng API, hành vi người dùng | Với đầu vào và điều kiện này, hệ thống phải làm gì? | Đơn từ 500.000đ được giảm phí giao hàng theo chính sách |
| Hộp trắng/cấu trúc (white-box) | Mã nguồn, luồng điều khiển và cấu trúc triển khai | Những câu lệnh, nhánh hoặc điều kiện nào đã được thực thi? | Nhánh áp dụng giảm phí và nhánh từ chối ưu đãi đã chạy chưa? |
| Kết hợp | Yêu cầu cùng bằng chứng thực thi | Có test nghiệp vụ nào kiểm tra được hành vi và kích hoạt phần triển khai liên quan không? | Dùng test ở hai phía ngưỡng để xác minh kết quả và xem nhánh tương ứng đã được chạy |

Test hộp đen không cần biết mã nguồn để xác định expected result. Thông tin cấu trúc được dùng sau hoặc song song để đánh giá độ đầy đủ của tập test đối với phần triển khai hiện có. Khi coverage chỉ ra một nhánh chưa chạy, nhóm cần tìm điều kiện đầu vào hoặc trạng thái nghiệp vụ dẫn tới nhánh đó, rồi kiểm tra xem nhánh có đại diện cho một yêu cầu hay một trường hợp lỗi cần xác minh không.

## 2. Các loại coverage cấu trúc thường gặp

Coverage là một họ phép đo. Mỗi loại đo một khía cạnh khác nhau của việc thực thi mã và không thể thay thế cho nhau.

| Loại coverage | Điều kiện được tính là đã bao phủ | Câu hỏi hữu ích |
|---|---|---|
| Statement coverage | Câu lệnh có thể thực thi đã được chạy ít nhất một lần | Có đoạn xử lý nào chưa từng được thực thi không? |
| Line coverage | Dòng mã được công cụ ánh xạ đã được thực thi | Những dòng nào chưa được chạm tới? |
| Branch coverage | Mỗi nhánh của điểm quyết định đã được đi qua | Điều kiện có cả kết quả true và false chưa? |
| Condition coverage | Mỗi điều kiện con đã nhận cả true và false | Các điều kiện thành phần có được kiểm tra ở hai giá trị không? |
| MC/DC | Mỗi điều kiện con chứng minh được ảnh hưởng độc lập tới kết quả quyết định theo định nghĩa MC/DC | Mỗi điều kiện có thể tự làm thay đổi quyết định khi các điều kiện khác được giữ phù hợp không? |
| Function/method coverage | Hàm hoặc phương thức được gọi | Có hàm nào chưa được gọi trong bộ test không? |
| Path coverage | Các đường đi qua luồng điều khiển được thực thi | Những chuỗi nhánh nào đã được kiểm tra? |

Statement hoặc line coverage thường dễ đạt hơn branch coverage. Branch coverage có thể đạt 100% trong khi một điều kiện con trong biểu thức phức hợp chưa từng độc lập làm thay đổi kết quả. MC/DC thường được dùng trong những miền có yêu cầu bảo đảm cao; mức áp dụng và cách tính phải theo tiêu chuẩn hoặc chính sách dự án. Path coverage đầy đủ thường không khả thi với vòng lặp, đệ quy hoặc số đường đi tăng rất lớn.

### 2.1. Ví dụ về các mức coverage

Xét đoạn mã giả:

```text
if (isMember AND orderTotal >= 500000) {
    applyDiscount()
} else {
    chargeRegularPrice()
}
```

Một test `isMember = true`, `orderTotal = 700000` chạy nhánh true. Một test `isMember = false`, `orderTotal = 300000` chạy nhánh false. Hai test này đạt branch coverage và cũng làm mỗi điều kiện con nhận cả true lẫn false, nên đạt condition coverage cho biểu thức đơn giản này. Tuy nhiên, chúng chưa chứng minh ảnh hưởng độc lập của từng điều kiện lên kết quả quyết định, là mục tiêu của MC/DC.

Để chứng minh ảnh hưởng độc lập của điều kiện, có thể chọn bộ dữ liệu sao cho thay đổi một điều kiện làm thay đổi kết quả quyết định trong khi điều kiện còn lại được giữ ở giá trị thích hợp:

| Test | isMember | orderTotal >= 500000 | Kết quả quyết định |
|---|---|---|---|
| COV-01 | true | true | true |
| COV-02 | false | true | false |
| COV-03 | true | false | false |

Ba test trên minh họa MC/DC cho biểu thức AND đơn giản: COV-01 so với COV-02 cho thấy `isMember` có thể độc lập làm đổi kết quả; COV-01 so với COV-03 cho thấy điều kiện ngưỡng có thể độc lập làm đổi kết quả. Expected result nghiệp vụ vẫn phải xác định từ chính sách giảm giá, không suy ra chỉ từ việc nhánh đã chạy.

## 3. Coverage không chứng minh tính đúng đắn

Coverage cho biết mã đã được thực thi ở mức nào, nhưng không chứng minh test có expected result đúng hoặc kiểm tra được mọi yêu cầu. Một test có thể chạy qua nhánh giảm giá nhưng không kiểm tra số tiền giảm; khi đó coverage tăng nhưng lỗi tính toán vẫn có thể tồn tại.

Một số giới hạn cần nhớ:

- **Coverage cao không bảo đảm yêu cầu đầy đủ:** một quy tắc chưa được mô hình hóa hoặc chưa có trong mã sẽ không xuất hiện trong báo cáo coverage.
- **Coverage cao không bảo đảm assertion tốt:** test có thể thực thi mã nhưng không xác minh kết quả.
- **Branch coverage không bảo đảm mọi tổ hợp điều kiện:** một quyết định có nhiều điều kiện có thể cần condition coverage hoặc MC/DC.
- **Coverage không đánh giá chất lượng dữ liệu:** dữ liệu đầu vào có thể không đại diện cho lớp tương đương hoặc biên quan trọng.
- **Coverage không chứng minh hành vi tích hợp:** mã phía ứng dụng chạy nhưng hệ thống ngoài có thể không được xác minh đúng.
- **Coverage không chứng minh mọi đường đi:** vòng lặp và tổ hợp trạng thái có thể tạo số đường đi rất lớn hoặc vô hạn.

Vì vậy, không nên viết test chỉ để làm phần trăm tăng. Mỗi test bổ sung cần trả lời được nó xác minh yêu cầu nào, kích hoạt điều kiện nào và có kết quả kỳ vọng gì.

## 4. Quy trình kết hợp coverage với kỹ thuật hộp đen

Một quy trình có thể thực hiện theo các bước:

1. **Xác định baseline yêu cầu:** liệt kê quy tắc, tiêu chí chấp nhận, lớp dữ liệu, biên và trạng thái cần kiểm tra.
2. **Thiết kế bộ test hộp đen ban đầu:** dùng phân lớp tương đương, giá trị biên, bảng quyết định, chuyển trạng thái hoặc kiểm thử theo rủi ro.
3. **Chạy test và thu thập coverage:** dùng cùng build, cấu hình và phạm vi mã để báo cáo có thể so sánh.
4. **Đọc phần chưa bao phủ:** xác định câu lệnh, nhánh hoặc điều kiện chưa được chạy và lần theo tới chức năng, quy tắc hoặc thành phần liên quan.
5. **Tìm điều kiện đầu vào kích hoạt:** xem dữ liệu, actor, quyền, trạng thái và lịch sử nào dẫn tới phần chưa chạy.
6. **Đối chiếu với yêu cầu:** xác định nhánh đó đại diện cho quy tắc chưa có test, nhánh lỗi, xử lý phòng vệ, mã chết hay trường hợp không thể đạt.
7. **Thiết kế test bổ sung:** dùng kỹ thuật hộp đen phù hợp và ghi expected result độc lập với cách triển khai.
8. **Chạy lại và đánh giá:** xác minh test mới, coverage thay đổi và các kiểm tra hồi quy liên quan.
9. **Ghi nhận phần còn thiếu:** giải thích nhánh chưa đạt, lý do và quyết định xử lý; không che giấu bằng cách loại mã khỏi phạm vi tùy tiện.

Coverage là vòng phản hồi sau thiết kế test. Nó giúp phát hiện vùng chưa được kích hoạt và đặt câu hỏi mới cho phân tích yêu cầu; nó không thay thế bước xác định hành vi mong đợi.

## 5. Kết hợp với phân lớp tương đương và giá trị biên

Phân lớp tương đương chia miền đầu vào thành các nhóm có hành vi kỳ vọng tương tự. Giá trị biên tập trung vào điểm chuyển giữa các nhóm. Coverage có thể cho biết lớp hoặc phía biên nào chưa kích hoạt nhánh xử lý tương ứng.

Ví dụ, hệ thống áp dụng miễn phí giao hàng cho thành viên khi đơn hàng đạt ít nhất 500.000đ. Các lớp hộp đen có thể là:

| Tham số | Lớp / giá trị đại diện | Kết quả kỳ vọng |
|---|---|---|
| Loại khách | Thành viên | Có thể đủ điều kiện xét ưu đãi |
| Loại khách | Khách vãng lai | Không được hưởng ưu đãi thành viên |
| Tổng tiền | Dưới ngưỡng, ví dụ 499.999đ | Không đạt điều kiện số tiền |
| Tổng tiền | Đúng ngưỡng, 500.000đ | Đạt điều kiện số tiền nếu biên bao gồm |
| Tổng tiền | Trên ngưỡng, 500.001đ | Đạt điều kiện số tiền |

Nếu báo cáo cho thấy nhánh áp dụng ưu đãi chưa được chạy, hãy kiểm tra xem bộ test có kết hợp thành viên với tổng tiền đạt ngưỡng chưa. Nếu nhánh từ chối chưa chạy, kiểm tra các lớp khách vãng lai hoặc giá trị dưới ngưỡng. Không cần tạo mọi tổ hợp nếu rủi ro và quy tắc không đòi hỏi; chọn các tổ hợp chứng minh được từng điều kiện và tương tác quan trọng.

Khi biên chưa được kiểm tra, hãy dùng giá trị sát dưới, đúng tại và sát trên theo đơn vị nghiệp vụ. Với tiền có hai chữ số thập phân, bước liền kề có thể là 0,01; với số nguyên, thường là một đơn vị. Expected result phải phản ánh rõ toán tử `>=` hay `>` trong yêu cầu.

## 6. Kết hợp với bảng quyết định

Bảng quyết định liệt kê tổ hợp điều kiện và hành động tương ứng. Coverage nhánh có thể chỉ ra một nhánh trong mã chưa được kích hoạt; bảng quyết định giúp tìm tổ hợp điều kiện nghiệp vụ cần dùng để kích hoạt nhánh đó.

Ví dụ, quy tắc miễn phí giao hàng:

| Điều kiện / quy tắc | R1 | R2 | R3 | R4 |
|---|---|---|---|---|
| Là thành viên? | Có | Có | Không | Không |
| Đơn đạt ngưỡng? | Có | Không | Có | Không |
| Miễn phí giao hàng? | Có | Không | Không | Không |

Nếu branch coverage cho thấy nhánh miễn phí chưa chạy, R1 là tổ hợp cần kiểm tra. Nếu nhánh từ chối đã chạy nhưng điều kiện thành viên hoặc ngưỡng chưa được kiểm tra độc lập, cần bổ sung các cột hoặc test chứng minh từng điều kiện. Nếu bảng quyết định có nhiều điều kiện hơn mã hiện tại, đó có thể là dấu hiệu thiếu triển khai hoặc mô hình hóa yêu cầu chưa đầy đủ; không tự bỏ quy tắc để khớp với code.

Khi có nhiều tổ hợp, có thể dùng pairwise hoặc t-way để giảm số test cho tương tác tham số, nhưng các quy tắc có hậu quả cao vẫn nên có test trực tiếp cho từng cột quyết định quan trọng.

## 7. Kết hợp với kiểm thử chuyển trạng thái

Coverage cấu trúc có thể cho thấy một nhánh xử lý sự kiện hoặc một transition chưa được chạy. Mô hình trạng thái giúp xác định chuỗi sự kiện và tiền điều kiện cần thiết để kích hoạt nó.

Ví dụ vòng đời thanh toán:

```mermaid
stateDiagram-v2
    [*] --> Pending
    Pending --> Paid: PaymentSucceeded
    Pending --> Failed: PaymentFailed
    Failed --> Pending: Retry [allowed]
    Failed --> Failed: Retry [limit reached] / reject
```

Nếu nhánh `Retry [limit reached]` chưa được bao phủ, không thể chỉ gọi sự kiện Retry với dữ liệu bất kỳ. Test phải chuẩn bị lịch sử có số lần thử đã đạt giới hạn, đưa đơn vào trạng thái `Failed`, rồi phát sự kiện. Expected result là từ chối thử lại, giữ trạng thái và không tạo yêu cầu thanh toán mới.

Khi coverage chỉ ra một nhánh chưa chạy, hãy kiểm tra:

- Trạng thái nguồn có thể đạt được qua luồng hợp lệ không?
- Sự kiện nào kích hoạt nhánh?
- Guard phụ thuộc dữ liệu hoặc lịch sử nào?
- Có actor hoặc quyền cụ thể không?
- Có điều kiện thời gian hoặc tích hợp cần chuẩn bị không?

Nếu không thể đạt nhánh qua luồng hợp lệ, cần xác định đó là nhánh phòng vệ cho dữ liệu lỗi, trạng thái bất khả thi, mã chết hay một lỗ hổng trong test setup. Không nên tùy tiện sửa cơ sở dữ liệu để đạt coverage nếu điều đó phá vỡ bất biến của mô hình.

## 8. Kết hợp với kiểm thử theo rủi ro

Không phải mọi nhánh chưa bao phủ đều có mức ưu tiên như nhau. Một nhánh xử lý lỗi thanh toán, phân quyền hoặc cập nhật tồn kho có thể quan trọng hơn nhánh định dạng thông báo ít ảnh hưởng.

Khi quyết định bổ sung test, cân nhắc:

- **Tác động:** lỗi ở nhánh đó có thể gây mất tiền, sai dữ liệu, từ chối người dùng hợp lệ hoặc lộ thông tin không?
- **Khả năng xảy ra:** điều kiện có phổ biến trong vận hành không?
- **Độ phức tạp:** nhánh phụ thuộc nhiều điều kiện, trạng thái hoặc dịch vụ ngoài không?
- **Khả năng phát hiện:** test hiện tại có assertion đủ mạnh để nhận ra lỗi không?
- **Chi phí tái lập:** có thể tạo dữ liệu và môi trường ổn định để chạy test không?
- **Lịch sử lỗi:** khu vực đó có từng phát sinh lỗi hoặc thay đổi thường xuyên không?

Coverage thấp ở khu vực rủi ro cao là tín hiệu cần ưu tiên. Coverage thấp ở mã phòng vệ không thể tiếp cận có thể cần phân tích và tài liệu hóa thay vì cố tạo test giả. Một vùng có coverage cao nhưng assertion yếu cũng cần được xem xét.

## 9. Ví dụ xuyên suốt: kết hợp báo cáo coverage và test hộp đen

Giả sử chức năng tính ưu đãi có logic giả định:

```text
if (accountActive) {
    if (isMember AND orderTotal >= 500000) {
        discount = 10%
    } else {
        discount = 0%
    }
} else {
    rejectOrder()
}
```

Yêu cầu nghiệp vụ quy định tài khoản phải hoạt động; thành viên có đơn từ 500.000đ được giảm 10%; các trường hợp còn lại không được giảm. Bộ test hộp đen ban đầu chỉ có một test thành viên hoạt động với đơn 700.000đ.

Sau khi chạy, báo cáo cho thấy nhánh từ chối tài khoản chưa hoạt động và nhánh không đủ điều kiện chưa được thực thi. Nhóm không nên tạo dữ liệu ngẫu nhiên để chạy qua các dòng đó. Hãy quay lại quy tắc và chọn test đại diện:

| Test ID | accountActive | isMember | orderTotal | Expected result | Mục tiêu coverage |
|---|---|---|---:|---|---|
| BB-01 | true | true | 700.000 | Chấp nhận, giảm 10% | Nhánh tài khoản hoạt động và ưu đãi |
| BB-02 | false | true | 700.000 | Từ chối đơn theo quy tắc tài khoản | Nhánh tài khoản không hoạt động |
| BB-03 | true | false | 700.000 | Chấp nhận, không giảm | Nhánh không đủ điều kiện do loại khách |
| BB-04 | true | true | 499.999 | Chấp nhận, không giảm | Nhánh không đủ điều kiện do số tiền |
| BB-05 | true | true | 500.000 | Chấp nhận, giảm 10% | Biên bao gồm đúng ngưỡng |

Sau khi bổ sung, kiểm tra lại cả kết quả nghiệp vụ lẫn coverage. Nếu nhánh đã chạy nhưng số tiền giảm sai, lỗi nằm ở tính toán hoặc assertion; coverage không thể thay thế kiểm tra giá trị. Nếu một nhánh vẫn không thể chạy dù có test theo yêu cầu, cần điều tra dữ liệu setup, guard trong mô hình, cấu hình build hoặc mã không thể đạt.

## 10. Phân tích nhánh chưa bao phủ

Khi xem báo cáo coverage, phân loại phần chưa bao phủ trước khi quyết định tạo test:

| Loại khoảng trống | Dấu hiệu | Hướng xử lý |
|---|---|---|
| Thiếu lớp đầu vào | Một miền hoặc giá trị đại diện chưa có test | Bổ sung phân lớp tương đương hoặc giá trị biên |
| Thiếu tổ hợp điều kiện | Từng điều kiện đã có test nhưng tương tác chưa được kiểm tra | Dùng bảng quyết định, pairwise/t-way hoặc test quy tắc trực tiếp |
| Thiếu trạng thái/chuỗi sự kiện | Nhánh chỉ đạt sau một trạng thái hoặc lịch sử cụ thể | Dùng state transition và sequence testing |
| Thiếu nhánh lỗi | Không có test cho timeout, từ chối hoặc dữ liệu bất thường | Tạo negative/fault test theo hợp đồng |
| Nhánh không thể đạt | Điều kiện mâu thuẫn, code chết hoặc trạng thái không thể xuất hiện | Xác minh mô hình, thiết kế và tính cần thiết của mã; sửa hoặc tài liệu hóa theo quy trình |
| Mã không nằm trong phạm vi | Generated code, thư viện hoặc mã không được đo | Kiểm tra cấu hình công cụ và phạm vi coverage; báo cáo rõ phần loại trừ |
| Thiếu assertion | Mã đã chạy nhưng không kiểm tra kết quả | Bổ sung expected result và assertion có ý nghĩa nghiệp vụ |

Không nên kết luận nhánh không thể đạt chỉ vì chưa tìm được test. Cần kiểm tra điều kiện, trạng thái, cấu hình và đường nhập. Ngược lại, không nên cố đạt nhánh bằng cách phá dữ liệu hoặc bỏ qua điều kiện nghiệp vụ mà hệ thống phải bảo vệ.

## 11. Tổ chức báo cáo kết hợp

Một báo cáo hữu ích nên đặt thông tin coverage cạnh thông tin yêu cầu và test hộp đen:

| Requirement / rule | Kỹ thuật hộp đen | Test ID | Phần tử cấu trúc | Coverage trước/sau | Ghi chú |
|---|---|---|---|---|---|
| Tài khoản phải hoạt động | Phân lớp tương đương | BB-01, BB-02 | Nhánh `accountActive` | Chưa bao phủ → bao phủ hai nhánh | Kiểm tra cả chấp nhận và từ chối |
| Thành viên đạt ngưỡng được giảm | Giá trị biên | BB-04, BB-05 | Điều kiện `isMember`, `orderTotal >= threshold` | Một số điều kiện được kích hoạt | Xác minh đúng ngưỡng và expected discount |
| Khách không đủ điều kiện không được giảm | Bảng quyết định | BB-03 | Nhánh `else` của quyết định ưu đãi | Chưa bao phủ → bao phủ | Kiểm tra giá trị discount bằng 0 |

Các tỷ lệ cần ghi rõ loại coverage, phạm vi mã, build, công cụ và cấu hình. Nếu dùng nhiều môi trường hoặc nhiều phiên bản, không gộp kết quả mà không giải thích khác biệt. Với test sinh tự động, liên kết thêm model element và manifest để có thể tái lập test đã tạo.

## 12. Sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Chỉ theo đuổi 100% line coverage | Có thể bỏ sót nhánh và điều kiện quan trọng | Chọn coverage phù hợp rủi ro và cấu trúc quyết định |
| Viết test chỉ để chạy qua dòng chưa bao phủ | Test không có expected result có ý nghĩa | Bắt đầu từ yêu cầu và quy tắc nghiệp vụ |
| Xem branch coverage là đã kiểm tra mọi điều kiện | Bỏ sót ảnh hưởng độc lập của điều kiện con | Dùng condition coverage hoặc MC/DC khi cần |
| Tin rằng coverage cao chứng minh chất lượng | Test có thể thiếu assertion hoặc thiếu yêu cầu | Đánh giá song song requirement coverage và chất lượng expected result |
| Bỏ qua nhánh chưa bao phủ vì khó tái lập | Có thể che giấu rủi ro ở nhánh quan trọng | Phân tích nguyên nhân và ghi nhận quyết định có căn cứ |
| Sửa mã hoặc loại khỏi phạm vi chỉ để tăng số liệu | Báo cáo không phản ánh rủi ro thực tế | Chỉ thay đổi phạm vi theo chính sách và có lý do được review |
| So sánh phần trăm giữa các build khác phạm vi | Kết luận sai về tiến triển | Giữ cùng phạm vi, cấu hình hoặc nêu rõ khác biệt |
| Không chạy lại test sau khi bổ sung | Không biết test mới có thực sự kích hoạt nhánh và pass không | Thu thập lại coverage trên cùng baseline và xác minh assertion |

## 13. Checklist thiết kế và rà soát

Trước khi hoàn tất một vòng kết hợp coverage với kỹ thuật hộp đen, hãy kiểm tra:

- Bộ test ban đầu có xuất phát từ yêu cầu và quy tắc nghiệp vụ không?
- Các lớp tương đương, giá trị biên, quyết định và trạng thái quan trọng đã có đại diện chưa?
- Báo cáo coverage có cùng build, phạm vi và cấu hình với lần chạy test không?
- Nhánh chưa bao phủ đã được ánh xạ tới điều kiện và dữ liệu có thể kích hoạt chưa?
- Mỗi test bổ sung có expected result độc lập với cách triển khai không?
- Assertion có kiểm tra dữ liệu, trạng thái và side effect cần thiết không?
- Có phân biệt statement, branch, condition, MC/DC và path coverage không?
- Nhánh không thể đạt hoặc mã ngoài phạm vi có được giải thích không?
- Coverage được xem cùng rủi ro và requirement coverage không?
- Test mới đã được chạy lại và truy vết tới yêu cầu chưa?

## 14. Kết luận

Kỹ thuật hộp đen xác định hành vi cần kiểm tra; coverage cấu trúc cung cấp bằng chứng về phần triển khai đã được thực thi. Kết hợp hai góc nhìn giúp phát hiện các lớp dữ liệu, tổ hợp điều kiện, trạng thái hoặc nhánh lỗi chưa có test. Khi báo cáo chỉ ra khoảng trống, hãy lần ngược tới yêu cầu, xác định điều kiện kích hoạt và thiết kế test bằng kỹ thuật hộp đen phù hợp.

Coverage nên được dùng để đặt câu hỏi và cải thiện bộ test, không phải thay thế yêu cầu hoặc expected result. Một bộ test có giá trị cần vừa kiểm tra hành vi đúng theo nghiệp vụ, vừa cung cấp bằng chứng đủ rõ về phần cấu trúc đã được thực thi và những giới hạn còn lại.
