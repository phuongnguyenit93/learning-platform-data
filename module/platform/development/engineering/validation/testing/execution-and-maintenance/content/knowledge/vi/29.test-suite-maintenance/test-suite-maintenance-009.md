# Xác minh bộ test còn phát hiện được lỗi có ý nghĩa sau bảo trì

Trong module **VALIDATION_TESTING_EXECUTION_AND_MAINTENANCE**, bảo trì test suite không chỉ là sửa test để pipeline chạy xanh sau khi sản phẩm thay đổi. Việc cập nhật assertion, fixture, mock, dữ liệu, dependency hoặc cách chạy có thể vô tình làm test yếu đi. Một test vẫn pass không có nghĩa nó còn phát hiện được lỗi mà trước đây nó được tạo ra để ngăn chặn.

Sau mỗi thay đổi có ảnh hưởng đến test, nhóm cần xác minh **năng lực phát hiện lỗi** của bộ kiểm thử. Câu hỏi trọng tâm là: nếu một lỗi có ý nghĩa xuất hiện trong hành vi sản phẩm, liệu test hiện tại có thất bại đủ rõ để cảnh báo không? Có thể trả lời bằng cách phát lại defect đã biết, tạo biến thể lỗi có kiểm soát (mutation testing), tiêm lỗi ở ranh giới hệ thống, kiểm tra chất lượng assertion và so sánh kết quả trước/sau bảo trì.

## 1. Phân biệt test chạy được với test phát hiện được lỗi

Một test có thể chạy thành công nhưng vẫn không kiểm tra đúng hành vi cần bảo vệ. Ví dụ, test gọi API tạo đơn hàng rồi chỉ xác nhận response không rỗng. Nếu logic tính tổng tiền bị bỏ qua, test vẫn pass dù kết quả nghiệp vụ sai.

Nên phân biệt ba câu hỏi:

- **Khả năng thực thi:** test có được phát hiện, khởi chạy và hoàn tất trong môi trường dự kiến không?
- **Khả năng xác minh:** test có quan sát và so sánh kết quả với điều kiện đúng/sai rõ ràng không?
- **Khả năng phát hiện lỗi:** khi hành vi được kiểm tra bị thay đổi theo cách vi phạm yêu cầu, test có thất bại vì đúng lý do không?

Bảo trì có thể cải thiện câu hỏi thứ nhất nhưng làm suy yếu hai câu hỏi còn lại. Chẳng hạn, nhóm thay assertion cụ thể bằng `expect(response).toBeDefined()` để xử lý thay đổi API; test chạy ổn định hơn nhưng không còn kiểm tra nội dung response.

| Trạng thái | Điều đã được chứng minh | Điều chưa được chứng minh |
|---|---|---|
| Test được phát hiện và chạy | Runner tìm thấy test và thực thi được | Assertion có phát hiện lỗi nghiệp vụ không |
| Test pass trên bản hiện tại | Hành vi quan sát phù hợp với oracle ở lần chạy đó | Test có nhạy với lỗi quan trọng không |
| Coverage tăng | Test thực thi thêm dòng/nhánh hoặc thành phần | Test có kiểm tra kết quả có ý nghĩa không |
| Mutation bị phát hiện | Test thất bại trước một biến thể lỗi được tạo ra | Mọi lỗi thực tế đều sẽ được phát hiện |
| Defect lịch sử được tái hiện | Test phát hiện lại một lỗi đã biết trong điều kiện tương ứng | Test bao phủ mọi biến thể hoặc lỗi mới |

Không có một chỉ số đơn lẻ chứng minh test suite đầy đủ. Cần kết hợp các nguồn bằng chứng để đánh giá phạm vi và giới hạn của khả năng phát hiện.

## 2. Những thay đổi bảo trì có thể làm test yếu đi

Khi sản phẩm hoặc test framework thay đổi, nhóm thường phải cập nhật test. Một số thay đổi có thể vô tình xóa mất điều kiện phát hiện lỗi:

- **Nới lỏng assertion:** thay so sánh giá trị chính xác bằng kiểm tra response tồn tại hoặc status chung chung.
- **Bỏ kiểm tra side effect:** chỉ xác nhận HTTP response mà không kiểm tra bản ghi, event hoặc giao dịch thực sự được tạo.
- **Mock quá rộng:** mock chính dependency đang cần được xác minh, khiến test không còn kiểm tra tích hợp hoặc contract thật.
- **Fixture không còn đại diện:** dữ liệu mẫu tránh mất trường hợp biên hoặc không còn phản ánh trạng thái thực tế.
- **Xóa test trùng nhưng xóa nhầm kiểm tra độc lập:** hai test có tên giống nhau nhưng bảo vệ hai rủi ro khác nhau.
- **Thay expected value để khớp implementation:** cập nhật kết quả mong đợi mà không đối chiếu requirement.
- **Tăng timeout hoặc retry để che lỗi:** test pass cuối cùng dù lần đầu vẫn có lỗi hiệu năng hoặc race condition.
- **Thay đổi thứ tự/setup:** test không còn chạy qua trạng thái hoặc nhánh từng phát hiện defect.
- **Tắt test hoặc quarantine không thời hạn:** một lớp bảo vệ biến mất mà không có kiểm tra thay thế.
- **Chuyển tầng test thiếu bằng chứng:** bỏ integration test sau khi thêm unit test nhưng unit test không xác minh contract thật.

Review bảo trì cần hỏi không chỉ “test có pass không?” mà còn “test còn thất bại nếu lỗi được đưa trở lại không?”.

## 3. Xác định hành vi và lỗi có ý nghĩa cần phát hiện

Trước khi chọn kỹ thuật xác minh, xác định test được kỳ vọng bảo vệ điều gì. Mô tả bằng hành vi quan sát được và rủi ro, tránh mô tả theo chi tiết triển khai dễ thay đổi.

Ví dụ:

- Chưa đủ rõ: “Test hàm tính thuế”.
- Rõ hơn: “Với đơn hàng thuộc diện chịu thuế, tổng tiền phải bao gồm số thuế được làm tròn theo quy tắc tiền tệ; đơn được miễn thuế không được cộng khoản này”.
- Chưa đủ rõ: “Test retry webhook”.
- Rõ hơn: “Khi cùng một webhook được gửi nhiều lần, hệ thống chỉ ghi nhận một giao dịch và phản hồi idempotent theo contract”.
- Chưa đủ rõ: “Test quyền admin”.
- Rõ hơn: “Người dùng không có quyền quản trị không thể đọc hoặc thay đổi tài nguyên quản trị, kể cả khi gọi API trực tiếp”.

Với mỗi hành vi, xác định:

1. Đầu vào và trạng thái ban đầu.
2. Hành động hoặc sự kiện được kích hoạt.
3. Kết quả mong đợi có thể quan sát.
4. Side effect cần kiểm tra: dữ liệu, event, audit, quyền hoặc trạng thái.
5. Các biến thể sai có ý nghĩa đối với rủi ro.
6. Test nào đang chịu trách nhiệm phát hiện từng biến thể.

Đây là cơ sở để đánh giá mutation, fault injection và regression replay. Nếu không có oracle rõ, nhóm khó phân biệt một mutation thực sự sai với một thay đổi hợp lệ.

## 4. Coverage không đồng nghĩa với hiệu quả phát hiện lỗi

Code coverage cho biết test đã thực thi những phần nào của chương trình. Nó hữu ích để tìm code chưa được chạy, nhưng không cho biết assertion có đủ mạnh hay không.

Ví dụ, test gọi `calculateDiscount()` và đi qua toàn bộ các dòng code nhưng chỉ kiểm tra kết quả là một số. Nếu hàm luôn trả về `0`, coverage vẫn có thể đạt 100% trong khi lỗi nghiệp vụ không bị phát hiện.

Nên kết hợp các góc nhìn:

| Phương pháp | Cho biết | Giới hạn |
|---|---|---|
| Line/branch coverage | Code và nhánh nào đã được thực thi | Không đo trực tiếp chất lượng oracle |
| Historical defect replay | Test có phát hiện lại defect từng xảy ra không | Phụ thuộc chất lượng tập defect lịch sử |
| Mutation testing | Test có phát hiện các thay đổi sai có kiểm soát không | Mutation có thể không đại diện hết lỗi thực tế; có mutant tương đương |
| Fault injection | Hệ thống/test phản ứng thế nào trước lỗi dependency hoặc vận hành | Cần môi trường và kịch bản tiêm lỗi an toàn |
| Contract/property testing | Test có kiểm tra invariant và giao diện theo nhiều đầu vào không | Cần mô tả contract/property đúng và đủ |
| Production/incident feedback | Lỗi thực tế nào lọt qua suite | Có độ trễ và thiên lệch theo lỗi đã xảy ra |

Coverage thấp có thể chỉ ra khoảng trống thực thi. Coverage cao nhưng mutation score thấp có thể chỉ ra assertion yếu hoặc test thiếu độ phân biệt. Cả hai cần được phân tích cùng yêu cầu và rủi ro.

## 5. Phát lại defect lịch sử sau khi bảo trì

Defect đã từng xảy ra là nguồn kiểm chứng thực tế có giá trị. Với mỗi defect đã sửa, giữ lại test hồi quy và điều kiện tái hiện. Khi bảo trì suite, chạy lại tập defect đại diện để xác nhận test vẫn phát hiện được lỗi cũ.

Quy trình gợi ý:

1. Chọn defect có tác động cao hoặc có khả năng tái xuất hiện.
2. Lấy mô tả lỗi, commit gây lỗi, commit sửa và điều kiện ban đầu.
3. Xác nhận test hồi quy thất bại trên phiên bản có defect nếu có thể dựng lại an toàn.
4. Xác nhận cùng test đạt trên phiên bản đã sửa.
5. Sau khi thay đổi test, lặp lại phép kiểm tra để đảm bảo test vẫn phân biệt được hai hành vi.
6. Lưu report, commit, dữ liệu, seed và kết quả trước/sau.

Nếu không thể chạy toàn bộ sản phẩm cũ, có thể giữ một fixture hoặc test harness tái hiện defect. Ghi rõ harness chỉ kiểm tra phần nào của hành vi. Không sửa fixture để test pass trên bản lỗi; test phải tiếp tục thất bại khi điều kiện defect được tái tạo.

Một tập defect lịch sử nên được chọn theo rủi ro, không chỉ theo số lượng. Ưu tiên lỗi bảo mật, dữ liệu, giao dịch, quyền, contract, concurrency và các lỗi từng tái diễn. Khi sản phẩm thay đổi, xem lại tính còn phù hợp của defect replay nhưng giữ liên kết lịch sử.

## 6. Mutation testing là gì?

Mutation testing đánh giá khả năng phát hiện lỗi bằng cách tạo các biến thể nhỏ có chủ đích trong mã nguồn hoặc cấu hình. Mỗi biến thể gọi là **mutant**. Test suite được chạy trên mutant để xem có test nào phát hiện hành vi sai.

Ví dụ, implementation hiện tại:

```ts
function canRefund(order: Order): boolean {
  return order.status === "PAID" && order.refundedAmount < order.total;
}
```

Một mutant có thể thay điều kiện `<` thành `<=`:

```ts
function canRefund(order: Order): boolean {
  return order.status === "PAID" && order.refundedAmount <= order.total;
}
```

Nếu test suite vẫn pass với mutant, có thể chưa có test cho trường hợp `refundedAmount === total`, hoặc oracle không kiểm tra chính xác việc hoàn tiền toàn phần. Mutant này gợi ý một khoảng trống cụ thể để bổ sung test.

Mutation testing không phải là sửa mã sản phẩm. Các biến thể chỉ được tạo trong workspace hoặc pipeline kiểm thử riêng, không được đưa vào artifact phát hành.

## 7. Các loại mutation thường gặp

Mutation operator thay đổi một cấu trúc theo quy tắc xác định. Một số nhóm phổ biến:

| Nhóm | Biến thể minh họa | Lỗi có thể được phát hiện |
|---|---|---|
| Toán tử số học | `+` thành `-`, `*` thành `/` | Tính toán sai |
| So sánh | `<` thành `<=`, `===` thành `!==` | Sai biên hoặc điều kiện |
| Logic | `&&` thành `||`, phủ định điều kiện | Nhánh được phép/chặn sai |
| Giá trị trả về | `true` thành `false`, trả `null` | Kết quả nghiệp vụ sai |
| Hằng số | `limit` đổi từ 10 thành 9 | Ngưỡng, quota hoặc giới hạn sai |
| Điều khiển luồng | Bỏ lời gọi, bỏ nhánh hoặc thay đổi điều kiện return | Thiếu side effect hoặc xử lý nhánh |
| Collection | Bỏ phần tử đầu/cuối, đổi sort order | Thiếu dữ liệu hoặc thứ tự sai |
| Exception/error | Nuốt exception hoặc đổi mã lỗi | Lỗi không được truyền hoặc xử lý sai |
| Async/concurrency | Bỏ await hoặc thay đổi thứ tự cập nhật | Race condition hoặc trạng thái chưa hoàn tất |

Không phải mọi mutation đều hợp lý với mọi ngôn ngữ hoặc module. Chọn operator theo loại rủi ro và cách triển khai. Mutation tạo thay đổi vô nghĩa hoặc không thể xảy ra trong hệ thống cần được xem xét riêng.

## 8. Phân loại kết quả mutation

Sau khi chạy test trên một mutant, cần phân loại kết quả rõ ràng:

- **Killed:** ít nhất một test thất bại theo cách liên quan đến hành vi mutant, cho thấy suite đã phát hiện thay đổi sai.
- **Survived:** các test liên quan vẫn pass dù mutant được áp dụng; đây là ứng viên khoảng trống kiểm thử.
- **No coverage:** test không thực thi vùng bị mutation; về năng lực phát hiện, đây là một mutant chưa bị phát hiện và cần được hiển thị riêng.
- **Compile/build error:** mutant làm mã không biên dịch hoặc không khởi tạo được. Phải phân biệt mutation operator tạo biến thể không hợp lệ với test thực sự phát hiện defect.
- **Timeout/inconclusive:** không thể kết luận vì job hoặc môi trường bị gián đoạn. Không tự động tính là killed.
- **Equivalent mutant:** thay đổi cú pháp nhưng không làm thay đổi hành vi quan sát được trong phạm vi hệ thống. Chỉ loại khỏi mẫu số khi đã được review và có căn cứ.

Một mutant bị killed chỉ vì pipeline không thể build do lỗi cấu hình không chứng minh test phát hiện lỗi nghiệp vụ. Ngược lại, nếu mutant làm ứng dụng treo và test có timeout assertion rõ ràng, timeout có thể là bằng chứng phát hiện; cần phân loại theo nguyên nhân và log.

### 8.1. Tính mutation score

Một công thức thường dùng:

\[
\text{Mutation score} = \frac{K}{M - I - E - U} \times 100\%
\]

Trong đó:

- `K`: số mutant hợp lệ bị test phát hiện (killed).
- `M`: tổng số mutant được tạo.
- `I`: số mutant không hợp lệ do lỗi tạo mutation hoặc biến thể tạo ra chương trình sai cú pháp/không hợp lệ về ngữ nghĩa nên không thể chạy đánh giá.
- `E`: số mutant tương đương đã được xác nhận và loại khỏi phép tính.
- `U`: số mutant có kết quả chưa thể kết luận do lỗi hạ tầng, timeout không liên quan đến hành vi mutant hoặc lần chạy bị gián đoạn.

Mutant no coverage nên được báo riêng và, theo cách tính thận trọng, vẫn nằm trong số mutant chưa bị phát hiện. Mutant inconclusive được tách khỏi mẫu số cho đến khi có lần chạy phân loại hợp lệ; không được tùy tiện đưa chúng vào nhóm killed để làm tăng điểm. Nếu timeout là kết quả hành vi được test kiểm tra rõ ràng (ví dụ mutant gây treo và timeout assertion dự kiến thất bại), có thể tính killed khi có bằng chứng; timeout do runner hoặc dịch vụ kiểm thử gián đoạn phải xếp `U`. Nếu công cụ hoặc tổ chức dùng công thức khác, phải nêu rõ cách phân loại và mẫu số.

Ví dụ: tạo 120 mutant, trong đó 10 invalid, 5 equivalent đã được review, không có lần chạy inconclusive, 80 killed và 25 survived/no coverage. Mẫu số hợp lệ là `120 - 10 - 5 - 0 = 105`; mutation score là `80 / 105 ≈ 76,2%`. Cần báo thêm 25 mutant chưa bị phát hiện và số lượng no coverage, không chỉ công bố điểm 76,2%.

Mutation score không phải xác suất phát hiện mọi lỗi thực tế. Điểm số chỉ phản ánh tập operator, vị trí mutation, cấu hình và test đã được dùng trong lần đo đó.

## 9. Điều tra mutant sống sót

Mutant survived là đầu mối để xem test đang thiếu gì. Không nên tự động thêm assertion chỉ để giết mutant; trước hết xác minh mutant có đại diện cho một lỗi có ý nghĩa hay không.

Với mỗi mutant sống sót:

1. Xác định vị trí và thay đổi cụ thể của mutant.
2. Xác định requirement hoặc invariant mà thay đổi đó vi phạm.
3. Kiểm tra test nào đáng lẽ đi qua đường code này.
4. Kiểm tra test có thực thi code nhưng thiếu assertion, hay hoàn toàn không có coverage.
5. Tạo đầu vào hoặc trạng thái biên làm khác biệt giữa bản gốc và mutant trở nên quan sát được.
6. Bổ sung test ở tầng phù hợp, tránh kiểm tra chi tiết implementation không cần thiết.
7. Chạy test mới trên bản gốc và mutant để xác nhận bản gốc pass, mutant bị phát hiện.

Nếu mutant tương đương hoặc không thể xảy ra theo contract, ghi lý do và xin review trước khi loại khỏi score. Không đánh dấu equivalent chỉ vì khó viết test.

## 10. Ví dụ: test phát hiện lỗi biên trong phép hoàn tiền

Giả sử yêu cầu là chỉ cho phép hoàn tiền khi số tiền đã hoàn nhỏ hơn tổng tiền đơn hàng. Test nên kiểm tra ít nhất ba trạng thái:

```ts
describe("canRefund", () => {
  it("allows a partial refund", () => {
    expect(canRefund({ status: "PAID", total: 100, refundedAmount: 40 })).toBe(true);
  });

  it("rejects a fully refunded order", () => {
    expect(canRefund({ status: "PAID", total: 100, refundedAmount: 100 })).toBe(false);
  });

  it("rejects an unpaid order", () => {
    expect(canRefund({ status: "PENDING", total: 100, refundedAmount: 0 })).toBe(false);
  });
});
```

Nếu mutation đổi `<` thành `<=`, test “fully refunded” phải fail. Nếu test chỉ kiểm tra một trường hợp partial refund, mutant có thể sống sót. Nếu test chỉ kiểm tra hàm trả về boolean mà không so sánh giá trị đúng, mutant cũng có thể không bị phát hiện.

Đối với service hoàn tiền thật, unit test vẫn chưa đủ. Cần integration test xác minh không tạo thêm giao dịch, không phát event sai và không làm số dư thay đổi vượt quá tổng tiền.

## 11. Fault injection để kiểm tra khả năng xử lý lỗi vận hành

Mutation testing thường thay đổi logic trong mã nguồn. **Fault injection** chủ động đưa lỗi vào môi trường hoặc dependency để xác minh hệ thống và test xử lý đúng tình huống bất thường.

Ví dụ:

- Làm dependency trả HTTP 503 hoặc timeout.
- Tăng độ trễ mạng hoặc làm mất kết nối trong một khoảng ngắn.
- Gửi webhook trùng hoặc sai thứ tự.
- Dừng một container phụ trợ trong môi trường thử nghiệm.
- Làm queue đầy hoặc trì hoãn consumer.
- Tạo lỗi ghi file, hết dung lượng tạm hoặc từ chối quyền truy cập.
- Làm database từ chối connection hoặc rollback transaction.

Fault injection phù hợp với resilience, retry, timeout, circuit breaker, cleanup và observability. Chỉ thực hiện trong môi trường kiểm thử được kiểm soát; không tiêm lỗi vào production nếu không có chương trình thử nghiệm riêng, phê duyệt và biện pháp bảo vệ phù hợp.

Test phải xác minh hành vi mong đợi khi fault xảy ra: thông báo lỗi, không ghi dữ liệu một phần, retry có giới hạn, idempotency, phục hồi trạng thái và log đủ để điều tra. Chỉ thấy hệ thống có lỗi không chứng minh test đã kiểm tra đúng khả năng phục hồi.

## 12. Kiểm tra assertion và test oracle sau bảo trì

Test oracle là cơ chế xác định kết quả nào được xem là đúng. Sau khi cập nhật test, review oracle cẩn thận:

- Assertion có kiểm tra giá trị nghiệp vụ cụ thể không?
- Có xác minh cả kết quả trả về và side effect quan trọng không?
- Có kiểm tra trạng thái sai hoặc quyền bị từ chối không?
- Có xác minh không xảy ra hành vi ngoài ý muốn, ví dụ không tạo bản ghi trùng?
- Expected value có xuất phát từ requirement hoặc contract không?
- Mock có làm mất tương tác thật cần kiểm tra không?
- Test có thể pass nếu bỏ hẳn lời gọi hoặc logic cần xác minh không?
- Thông báo khi fail có đủ ngữ cảnh để điều tra không?

Một test tốt không cần assert mọi chi tiết nội bộ. Nó cần kiểm tra những kết quả quan sát được có ý nghĩa với người dùng hoặc contract của thành phần. Assertion quá chặt vào implementation có thể làm test giòn; assertion quá lỏng làm test không phát hiện lỗi. Cần chọn đúng mức trừu tượng.

## 13. Property-based và metamorphic testing

Với logic có nhiều tổ hợp đầu vào, property-based testing tạo nhiều dữ liệu theo quy tắc và kiểm tra invariant. Ví dụ, tổng tiền không âm, số tiền hoàn không vượt số tiền đã thanh toán, hoặc serialize rồi deserialize phải giữ nguyên giá trị hợp lệ.

Metamorphic testing kiểm tra quan hệ giữa nhiều lần chạy khi không dễ biết expected output cho từng đầu vào. Ví dụ, sắp xếp danh sách hai lần phải cho cùng kết quả như sắp xếp một lần; thêm một mặt hàng có giá bằng 0 không làm thay đổi tổng tiền; gửi lại cùng một event idempotent không tạo thêm side effect.

Các kỹ thuật này giúp mở rộng khả năng phát hiện lỗi ngoài các ví dụ cố định. Cần ghi seed khi lỗi xuất hiện, giới hạn kích thước dữ liệu và thu nhỏ (shrink) đầu vào để tạo regression test dễ đọc. Không để test ngẫu nhiên không ghi seed làm pipeline khó tái lập.

## 14. Chọn phạm vi xác minh theo rủi ro

Mutation testing toàn bộ repository có thể tốn thời gian và tài nguyên. Sau một thay đổi bảo trì, có thể bắt đầu ở vùng code/test bị tác động rồi mở rộng theo rủi ro.

| Mức rủi ro | Phạm vi xác minh gợi ý |
|---|---|
| Cao: thanh toán, dữ liệu, quyền, bảo mật, trạng thái giao dịch | Historical defect replay, mutation ở logic trọng yếu, contract/integration và full regression liên quan |
| Trung bình: module nghiệp vụ phổ biến, nhiều caller | Mutation có chọn lọc, test lân cận, contract và regression module |
| Thấp: helper nội bộ, thay đổi không ảnh hưởng contract | Unit/component, một số mutation đại diện và test caller trực tiếp |
| Hạ tầng/dependency | Fault injection trong môi trường thử nghiệm, health/recovery test và kiểm tra CI runner |

Ưu tiên mutation ở các dòng thay đổi, điều kiện biên, nhánh lỗi, kiểm tra quyền và phần từng có defect. Không chỉ chọn các dòng dễ mutation; mục tiêu là đánh giá rủi ro có ý nghĩa.

## 15. Quy trình xác minh sau bảo trì

Một quy trình có thể tích hợp vào review thay đổi test suite:

1. **Ghi baseline:** lưu kết quả, coverage, mutation summary, retry rate và thời lượng trước bảo trì nếu có.
2. **Xác định mục đích:** liệt kê hành vi và rủi ro mà test được bảo trì đang bảo vệ.
3. **Kiểm tra thay đổi:** xem assertion, fixture, mock, test data, trigger và cấu hình có bị nới lỏng hoặc loại bỏ không.
4. **Chạy test gốc:** xác nhận suite pass trên implementation hiện tại và môi trường mục tiêu.
5. **Phát lại defect:** chạy các regression test đại diện trên trạng thái có lỗi và trạng thái đã sửa nếu có thể.
6. **Chạy mutation/fault injection:** chọn biến thể phù hợp để kiểm tra khả năng phát hiện.
7. **Phân tích mutant sống sót:** phân loại equivalent, invalid, no coverage, timeout và khoảng trống thực sự.
8. **Bổ sung test:** tạo assertion hoặc test ở tầng phù hợp; xác minh bản gốc pass và mutant/defect bị phát hiện.
9. **Chạy kiểm tra lân cận và regression:** đảm bảo test mới không làm hỏng các khu vực liên quan.
10. **So sánh và lưu bằng chứng:** ghi thay đổi về coverage, mutation score, defect replay, thời gian và độ ổn định.

```mermaid
flowchart TD
    A[Bảo trì test hoặc test framework] --> B[Ghi baseline và hành vi cần bảo vệ]
    B --> C[Review assertion, fixture, mock và dữ liệu]
    C --> D[Chạy suite trên mã hiện tại]
    D --> E[Phát lại defect đã biết]
    E --> F[Mutation testing hoặc fault injection]
    F --> G{Lỗi có bị test phát hiện?}
    G -->|Không| H[Phân tích mutant sống sót hoặc oracle yếu]
    H --> I[Bổ sung test và assertion]
    I --> F
    G -->|Có| J[Chạy test lân cận và regression]
    J --> K[So sánh baseline, lưu report và review]
```

Không nhất thiết mọi thay đổi test nhỏ đều cần chạy mutation toàn bộ. Chọn mức xác minh dựa trên rủi ro và mức độ thay đổi; nhưng khi assertion, fixture hoặc test bị xóa/nới lỏng, cần có bằng chứng cho thấy năng lực phát hiện không giảm ngoài chủ đích.

## 16. Đánh giá kết quả trước và sau bảo trì

So sánh nhiều chỉ số cùng lúc:

| Chỉ số | Trước bảo trì | Sau bảo trì | Cách diễn giải |
|---|---|---|---|
| Test pass trên bản hiện tại | Baseline | Kết quả mới | Cần đạt, nhưng chưa đủ |
| Historical defects detected | Số defect replay bị phát hiện | Số defect replay bị phát hiện | Không nên giảm ở defect vẫn còn liên quan |
| Mutation score | Baseline trên cùng tập operator | Điểm mới | Chỉ so sánh khi mẫu số và phạm vi tương đương |
| Survived/no coverage mutants | Danh sách baseline | Danh sách mới | Xem mutant nào mới sống sót hoặc được xử lý |
| Assertion/branch coverage | Baseline | Kết quả mới | Giúp tìm vùng chưa thực thi/kiểm tra |
| First-pass/flaky rate | Baseline | Kết quả mới | Test ổn định hơn nhưng không được che lỗi |
| Duration/resource cost | Baseline | Kết quả mới | Đánh giá chi phí của mức bảo vệ mới |

Nếu mutation score tăng nhưng defect replay giảm, cần xem lại tập mutant và defect có tương đương hay không. Nếu coverage tăng nhưng mutant sống sót nhiều hơn, có thể test đang thực thi code mà không kiểm tra kết quả. Nếu thời gian giảm mạnh sau khi bỏ test, phải xác định rủi ro nào không còn được bảo vệ.

Không so sánh mutation score giữa hai phiên bản công cụ, hai tập operator hoặc hai phạm vi module mà không chuẩn hóa. Thay đổi phiên bản mutation engine có thể làm số mutant và độ khó khác đi.

## 17. Đưa mutation testing vào CI/CD

Mutation testing có thể chạy theo nhiều mức:

- **Pull request:** mutation chọn lọc trên vùng thay đổi hoặc module trọng yếu; giữ thời gian phản hồi hợp lý.
- **Nightly:** chạy tập operator rộng hơn, lưu report chi tiết và theo dõi xu hướng.
- **Trước release:** chạy mutation trên các thành phần rủi ro cao hoặc các test vừa được thay đổi đáng kể.
- **Theo yêu cầu:** điều tra test suite nghi ngờ yếu, assertion bị nới lỏng hoặc defect nghiêm trọng vừa lọt qua.

Quality gate có thể đặt ngưỡng theo module hoặc nhóm rủi ro, nhưng cần thiết lập baseline trước. Không áp một ngưỡng chung cho toàn repository nếu các thành phần có đặc điểm khác nhau. Ngưỡng chỉ là cảnh báo hoặc gate sau khi đã loại trừ mutant invalid/equivalent theo quy trình review.

Một pipeline mẫu:

```yaml
stages:
  - test
  - defect_replay
  - targeted_mutation
  - regression
  - report

test:
  script:
    - run-unit-and-component-tests

defect_replay:
  script:
    - run-critical-historical-regressions

targeted_mutation:
  script:
    - run-mutation-on-changed-critical-modules
  artifacts:
    when: always
    paths:
      - reports/mutation/

regression:
  script:
    - run-neighboring-and-required-regression

report:
  script:
    - publish-test-effectiveness-summary
```

Tên lệnh ở trên là placeholder minh họa. Pipeline thực tế cần dùng công cụ, tham số và định dạng report của dự án. Nếu mutation job bị timeout do thiếu runner, trạng thái phải là inconclusive/infra error thay vì tự tính như mutant bị killed.

## 18. Quản lý chi phí mutation testing

Mutation testing có thể tốn kém vì phải build và chạy test nhiều lần. Kiểm soát chi phí bằng cách:

- Chỉ mutation các module hoặc dòng code có rủi ro cao trước.
- Chạy test liên quan theo dependency map để phát hiện mutant sớm.
- Ưu tiên mutant gần thay đổi hoặc các operator có ý nghĩa với ngôn ngữ.
- Dừng sớm một mutant khi test đã killed, nếu công cụ hỗ trợ an toàn.
- Cache build artifacts hợp lệ và pin môi trường để tránh chi phí chuẩn bị lặp.
- Chạy toàn bộ mutation suite theo lịch hoặc trước release khi phù hợp.
- Theo dõi wall-clock, runner minutes, số mutant, số test execution và timeout.

Không tối ưu bằng cách loại bỏ mutant khó hoặc test chậm mà không ghi nhận. Nếu giới hạn phạm vi, báo rõ phần code và operator chưa được đánh giá.

## 19. Những sai lầm khi dùng mutation score

- Coi điểm mutation cao là bằng chứng suite không còn defect.
- Tăng điểm bằng cách loại mutant sống sót khỏi mẫu số mà không review.
- Đánh dấu mutant equivalent chỉ vì chưa tìm được test phân biệt.
- Tính build error hoặc lỗi hạ tầng là mutant bị killed.
- Chỉ chạy mutation trên code dễ thay đổi, bỏ qua logic rủi ro cao.
- Thêm assertion phụ thuộc implementation để giết mutant nhưng không bảo vệ requirement.
- Bỏ qua defect replay vì mutation score đã cao.
- So sánh điểm giữa hai lần chạy có phạm vi/operator khác nhau.
- Không giữ danh sách mutant sống sót và quyết định xử lý.
- Đưa mã mutation vào artifact phát hành hoặc môi trường thật.

Mutation score nên là công cụ chẩn đoán và cải tiến, không phải mục tiêu tối ưu độc lập. Một mutant sống sót có thể là khoảng trống đáng sửa, nhưng cũng có thể là thay đổi tương đương; cần phân tích từng trường hợp.

## 20. Quản lý bằng chứng và báo cáo hiệu quả test

Mỗi lần đánh giá nên lưu:

- Commit, branch, test suite version và mutation tool/version.
- Phạm vi module, file, dòng và operator đã áp dụng.
- Danh sách mutant với trạng thái killed/survived/no coverage/invalid/equivalent/inconclusive.
- Test nào phát hiện mutant và loại assertion gây fail.
- Defect lịch sử được phát lại, điều kiện và kết quả.
- Fault injection scenario, môi trường và biện pháp bảo vệ.
- Coverage, mutation score, số lượng tuyệt đối và mẫu số.
- Thời gian chạy, runner/resource usage và timeout.
- Các khoảng trống đã chấp nhận, owner và kế hoạch xử lý.

Báo cáo nên có phần tổng quan và drill-down. Không chỉ công bố một điểm số. Người review cần xem được mutant nào sống sót, vì sao bị loại khỏi phép tính và test nào chịu trách nhiệm phát hiện lỗi.

## 21. Checklist xác minh test suite sau bảo trì

- [ ] Mục đích và rủi ro mà test bảo vệ đã được mô tả rõ.
- [ ] Assertion không bị nới lỏng ngoài chủ đích và expected value có căn cứ.
- [ ] Fixture, mock và dữ liệu vẫn tạo ra tình huống có ý nghĩa.
- [ ] Side effect, contract, quyền và trạng thái quan trọng được kiểm tra.
- [ ] Test vẫn pass trên implementation đúng và môi trường bắt buộc.
- [ ] Defect lịch sử quan trọng được phát lại nếu có thể.
- [ ] Mutation được chọn phù hợp với logic và rủi ro cần bảo vệ.
- [ ] Mutant invalid, equivalent, no coverage và inconclusive được phân loại riêng.
- [ ] Mutant sống sót có quyết định: bổ sung test, chấp nhận có lý do hoặc loại sau review.
- [ ] Fault injection được chạy trong môi trường an toàn khi cần xác minh khả năng phục hồi.
- [ ] Property/metamorphic test có seed và có thể tái lập khi lỗi xuất hiện.
- [ ] Test lân cận và regression bắt buộc được chạy sau khi bổ sung hoặc sửa test.
- [ ] Mutation score được báo cùng số lượng mutant và phạm vi operator.
- [ ] Chi phí thực thi, retry và độ ổn định được so sánh với baseline.
- [ ] Report, log, commit và các quyết định review được lưu để truy vết.

Xác minh bộ test sau bảo trì là kiểm tra xem test còn phân biệt được hành vi đúng và các lỗi có ý nghĩa hay không. Phát lại defect lịch sử kiểm tra khả năng bảo vệ trước lỗi đã biết; mutation testing kiểm tra độ nhạy với biến thể sai có kiểm soát; fault injection kiểm tra phản ứng trước sự cố vận hành; review oracle bảo đảm assertion còn gắn với yêu cầu. Kết hợp các cách này giúp test suite tiếp tục tạo tín hiệu đáng tin cậy khi sản phẩm và môi trường thay đổi.
