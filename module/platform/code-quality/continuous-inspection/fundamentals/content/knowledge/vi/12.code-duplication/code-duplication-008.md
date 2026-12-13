# Xác nhận hành vi không đổi sau khi giảm mã trùng

Giảm mã trùng lặp thường bắt đầu bằng một mục tiêu dễ thấy: đưa logic giống nhau về một hàm dùng chung, một module hoặc một abstraction. Tuy nhiên, hai đoạn mã trông giống nhau chưa chắc có cùng ý nghĩa nghiệp vụ. Một đoạn có thể xử lý múi giờ khác, một đoạn có thể ghi log trước khi cập nhật dữ liệu, hoặc một đoạn có thể cố ý giữ hành vi tương thích cũ. Nếu gộp chúng quá sớm, nhóm có thể làm thay đổi kết quả, thứ tự side effect hoặc cách xử lý lỗi mà không nhận ra.

Vì vậy, giảm duplication là một hoạt động refactor cần có bằng chứng rằng hành vi quan sát được vẫn được giữ nguyên trong phạm vi đã xác định. Bài học này thuộc phạm vi **CODE_QUALITY_CONTINUOUS_INSPECTION_FUNDAMENTALS**, hướng dẫn cách xác định hành vi hiện tại, xây dựng test trước khi thay đổi, refactor từng bước và so sánh kết quả sau refactor để bảo vệ tính đúng đắn trong commit, pull request (PR) và CI.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích vì sao giảm duplication có thể làm thay đổi hành vi dù mục tiêu chỉ là refactor.
- Xác định hành vi quan sát được cần giữ nguyên trước khi gộp logic.
- Dùng characterization test và regression test để ghi nhận hành vi hiện tại.
- Refactor từng bước và kiểm tra sau mỗi thay đổi nhỏ.
- Dùng differential testing hoặc so sánh kết quả trước-sau khi phù hợp.
- Kiểm tra side effect, exception, thứ tự xử lý, transaction và contract.
- Đọc kết quả test, coverage và duplication report mà không xem một metric là bằng chứng duy nhất.
- Ghi nhận ngoại lệ khi các đoạn mã giống cú pháp nhưng khác ý nghĩa nghiệp vụ.

## 2. Vì sao giảm duplication có thể làm thay đổi hành vi?

Duplication có thể tồn tại ở nhiều dạng:

- **Copy-paste code:** cùng một đoạn lệnh được sao chép ở nhiều vị trí.
- **Structural duplication:** cấu trúc xử lý giống nhau nhưng tên biến, kiểu dữ liệu hoặc điều kiện khác nhau.
- **Behavioral duplication:** các đoạn mã cùng thực hiện một quy tắc nghiệp vụ dù cách viết khác nhau.
- **Near duplication:** phần lớn logic giống nhau nhưng có một vài khác biệt nhỏ.

Các dạng này không có cùng mức độ an toàn khi refactor. Hai đoạn mã giống hệt nhau có thể nhận đầu vào từ các nguồn khác nhau và chịu các ràng buộc khác nhau. Hai đoạn gần giống có thể có một khác biệt nhỏ nhưng rất quan trọng, ví dụ một nhánh làm tròn lên và nhánh kia làm tròn xuống.

Một số nguyên nhân khiến refactor thay đổi hành vi:

- **Điều kiện bị hợp nhất sai:** một điều kiện đặc thù bị mất khi chuyển sang hàm dùng chung.
- **Thứ tự thực thi thay đổi:** validate, ghi log, cập nhật dữ liệu hoặc phát event bị đảo thứ tự.
- **Giá trị mặc định khác nhau:** null, chuỗi rỗng, timezone, locale hoặc precision được xử lý khác.
- **Exception bị đổi:** loại exception, thời điểm ném hoặc cách xử lý lỗi thay đổi.
- **Side effect bị nhân đôi hoặc mất:** gửi event, ghi audit, tăng metric hoặc cập nhật cache không còn giống trước.
- **Ranh giới transaction thay đổi:** nhiều thao tác trước đây thuộc một transaction nay tách ra hoặc ngược lại.
- **Khác biệt về môi trường:** cấu hình, quyền truy cập, clock, random source hoặc dependency làm kết quả khác.
- **Concurrency thay đổi:** thứ tự xử lý hoặc phạm vi khóa thay đổi khi logic được đưa sang module khác.

Giảm số dòng hoặc giảm tỷ lệ duplication không chứng minh refactor an toàn. Nhóm cần định nghĩa hành vi nào phải giữ và kiểm tra những hành vi đó bằng test phù hợp.

## 3. Xác định hành vi cần được giữ nguyên

Trước khi thay đổi, hãy xác định những gì bên ngoài có thể quan sát. Hành vi không chỉ là giá trị trả về của một hàm.

| Khía cạnh | Điều cần ghi nhận | Ví dụ |
|---|---|---|
| **Input/output** | Đầu vào, kết quả trả về và định dạng. | Tổng phí, mã trạng thái, nội dung response. |
| **Validation** | Điều kiện chấp nhận/từ chối và thứ tự kiểm tra. | Thiếu customer ID phải bị từ chối trước khi truy vấn. |
| **Exception/error** | Loại lỗi, mã lỗi, thông điệp nếu là contract và thời điểm lỗi xảy ra. | Timeout được chuyển thành lỗi dịch vụ có mã ổn định. |
| **Side effects** | Ghi database, publish event, gửi request, ghi file, cache và log/audit quan trọng. | Một đơn hàng chỉ phát đúng một event sau khi commit. |
| **Ordering** | Thứ tự thao tác có ý nghĩa với caller hoặc hệ thống khác. | Kiểm tra quyền trước khi đọc dữ liệu nhạy cảm. |
| **State** | Trạng thái trước-sau và các invariant. | Số dư không âm; trạng thái đơn hàng chuyển theo quy trình hợp lệ. |
| **Timing/resource** | Timeout, retry, giới hạn tài nguyên hoặc đặc tính hiệu năng quan trọng. | Không tạo thêm truy vấn database theo số phần tử đầu vào. |
| **Compatibility** | API, schema, event và định dạng mà consumer đang sử dụng. | JSON response giữ nguyên tên field và ý nghĩa nullability. |

Không phải mọi chi tiết nội bộ đều cần giữ nguyên. Refactor có thể thay đổi cấu trúc class, tên hàm hoặc cách lưu trữ nếu các contract cần bảo vệ vẫn đúng. Cần phân biệt **hành vi công khai cần ổn định** với **chi tiết triển khai được phép thay đổi**.

### Xác định phạm vi tương đương

Trước khi viết test, ghi rõ:

1. Những caller hoặc consumer nào sử dụng logic này?
2. Đầu vào hợp lệ, không hợp lệ và trường hợp biên là gì?
3. Kết quả, exception và side effect nào được xem là contract?
4. Những khác biệt nào giữa các đoạn mã là có chủ đích?
5. Những môi trường hoặc cấu hình nào cần được kiểm tra?
6. Có giới hạn hiệu năng hoặc transaction nào không được thay đổi?

Nếu chưa trả lời được các câu hỏi này, nên tìm hiểu nghiệp vụ và lịch sử thay đổi trước khi gộp logic.

## 4. Kiểm tra sự giống nhau trước khi refactor

Duplication report là điểm bắt đầu để điều tra, không phải quyết định tự động rằng hai đoạn mã phải hợp nhất.

### So sánh theo ý nghĩa

Với mỗi nhóm code clone, hãy xem:

- Các đoạn mã thực hiện cùng một quy tắc hay chỉ có cú pháp tương tự?
- Chúng thay đổi cùng nhau khi nghiệp vụ đổi không?
- Chúng có cùng quy tắc validation, rounding, timezone và xử lý lỗi không?
- Các phụ thuộc và side effect có giống nhau không?
- Một thay đổi ở đoạn này có thể gây tác động không mong muốn đến caller khác không?
- Có lý do kiến trúc để giữ chúng tách biệt không?

Ví dụ, hai đoạn tính thuế có thể cùng nhân số tiền với một tỷ lệ. Tuy nhiên, một đoạn áp dụng quy tắc làm tròn theo từng dòng hàng, đoạn kia làm tròn sau khi cộng toàn hóa đơn. Gộp chúng thành một hàm chung mà không giữ khác biệt này có thể làm thay đổi tổng tiền.

### Chọn abstraction theo trách nhiệm

Một abstraction dùng chung phù hợp khi logic có cùng ý nghĩa, cùng quy tắc thay đổi và có contract rõ. Nếu chỉ giống vài dòng nhưng đại diện cho hai khái niệm nghiệp vụ khác nhau, gộp lại có thể tạo ra hàm với nhiều tham số cờ, nhiều nhánh đặc thù hoặc tên gọi quá chung.

Hãy cân nhắc:

- Extract method khi các đoạn lặp có cùng trách nhiệm và cùng ngữ cảnh.
- Tạo component/module dùng chung khi nhiều caller cần cùng một capability ổn định.
- Dùng parameterization khi khác biệt thực sự là dữ liệu hoặc chính sách được công bố rõ.
- Giữ riêng khi khác biệt thể hiện quy tắc nghiệp vụ hoặc vòng đời thay đổi khác nhau.

Không nên tạo abstraction chỉ để làm duplication percentage giảm. Chất lượng thiết kế phụ thuộc vào mức rõ ràng của trách nhiệm và chi phí thay đổi trong tương lai.

## 5. Characterization test: ghi nhận hành vi hiện tại

Characterization test là test được viết để mô tả hành vi hiện tại của hệ thống trước khi refactor. Nó đặc biệt hữu ích khi code cũ thiếu tài liệu hoặc có nhiều chi tiết hành vi chưa được xác định đầy đủ.

Mục tiêu ban đầu không phải chứng minh hành vi hiện tại là lý tưởng. Mục tiêu là ghi lại điều hệ thống đang làm, sau đó dùng test để phát hiện thay đổi ngoài dự kiến trong quá trình refactor.

### Các bước xây dựng

1. Chọn một đoạn logic có duplication và xác định các caller.
2. Thu thập input đại diện từ yêu cầu nghiệp vụ, dữ liệu thực tế đã được làm sạch hoặc test hiện có.
3. Ghi lại output, exception và side effect có ý nghĩa.
4. Bổ sung trường hợp biên, dữ liệu không hợp lệ và các nhánh lỗi.
5. Chạy test trên implementation hiện tại và xác nhận kết quả ổn định.
6. Đặt tên test theo hành vi quan sát được thay vì tên class hoặc cách triển khai nội bộ.

### Ví dụ: hai hàm tính phí giao hàng

Hai module có logic gần giống nhau:

```java
int shippingFeeForRetail(boolean member, int subtotal) {
    if (member && subtotal >= 5000) return 0;
    return 300;
}

int shippingFeeForWholesale(boolean partner, int subtotal) {
    if (partner && subtotal >= 10000) return 0;
    return 500;
}
```

Hai hàm có cùng cấu trúc nhưng ngưỡng và phí mặc định khác nhau. Trước khi refactor, test nên ghi nhận ít nhất các trường hợp:

| Trường hợp | Retail | Wholesale |
|---|---:|---:|
| Đủ điều kiện và đúng ngưỡng | Miễn phí | Miễn phí |
| Đủ điều kiện nhưng dưới ngưỡng | 300 | 500 |
| Không đủ điều kiện dù subtotal cao | 300 | 500 |
| Subtotal bằng 0 | 300 | 500 |

Sau đó nhóm có thể xem xét một hàm chung nhận ngưỡng và mức phí, nhưng test phải xác nhận cả hai chính sách vẫn giữ nguyên. Nếu có khác biệt về tiền tệ, rounding hoặc điều kiện partner, chúng cần được thể hiện trong contract thay vì bị ẩn trong abstraction.

### Lưu ý khi dùng characterization test

Test ghi lại hành vi hiện tại có thể vô tình đóng băng cả bug cũ. Nếu phát hiện hành vi không mong muốn, cần quyết định riêng:

- Nếu mục tiêu PR chỉ là refactor an toàn, trước tiên giữ nguyên hành vi và tạo test cho hành vi hiện tại.
- Nếu cần sửa bug cùng lúc, tách thay đổi hoặc ghi rõ test nào thay đổi theo yêu cầu nghiệp vụ đã được xác nhận.
- Không biến một hành vi lỗi thành contract dài hạn chỉ vì characterization test đang xác nhận nó.

## 6. Regression test và test theo contract

Regression test xác nhận các hành vi đã từng có nguy cơ bị lỗi vẫn hoạt động sau thay đổi. Khi giảm duplication, regression test nên bao phủ các caller và các tình huống mà logic chung sẽ phục vụ.

Contract test hữu ích khi logic được chia sẻ qua API, module hoặc service. Nó xác nhận producer và consumer vẫn thống nhất về input, output, schema, exception hoặc event.

Ví dụ, nếu hai module cùng dùng một thư viện tính phí:

- Unit test kiểm tra quy tắc tính phí trong thư viện.
- Contract test xác nhận module gọi truyền đúng tham số và hiểu đúng kết quả.
- Integration test kiểm tra kết nối với database hoặc dịch vụ thanh toán nếu refactor ảnh hưởng tới phần tích hợp.
- Regression test xác nhận các trường hợp nghiệp vụ đã được sửa trong quá khứ vẫn được bảo vệ.

Không nên chỉ test hàm dùng chung. Cần kiểm tra các điểm tích hợp của caller vì lỗi có thể xuất hiện khi chuyển dữ liệu vào abstraction mới.

## 7. Refactor từng bước và giữ vòng phản hồi ngắn

Một thay đổi nhỏ dễ xem xét và dễ khoanh vùng lỗi hơn một lần tái cấu trúc nhiều module cùng lúc.

Quy trình đề xuất:

1. **Chốt hành vi hiện tại:** xác định contract và viết characterization/regression test.
2. **Chọn một nhóm duplication nhỏ:** ưu tiên logic có cùng ý nghĩa và ít phụ thuộc.
3. **Tạo abstraction tối thiểu:** giữ nguyên tham số, thứ tự xử lý và cách xử lý lỗi nếu đó là hành vi cần bảo vệ.
4. **Chuyển một caller:** thay một đoạn lặp bằng abstraction mới.
5. **Chạy test ngay:** chạy unit test liên quan và test của caller.
6. **So sánh kết quả:** xác minh output, exception và side effect.
7. **Chuyển caller tiếp theo:** chỉ tiếp tục khi bước trước đạt.
8. **Xóa code cũ sau cùng:** bảo đảm không còn caller hoặc nhánh nào phụ thuộc implementation cũ.
9. **Chạy bộ kiểm tra rộng hơn:** integration, contract, architecture test và CI theo phạm vi thay đổi.

```mermaid
flowchart TD
    A[Chọn nhóm code trùng] --> B[So sánh ý nghĩa và contract]
    B --> C[Viết characterization tests]
    C --> D[Chạy test trên code hiện tại]
    D --> E[Extract abstraction nhỏ]
    E --> F[Chuyển một caller]
    F --> G[Chạy regression và contract tests]
    G --> H{Hành vi được giữ?}
    H -- Không --> I[Điều tra và sửa refactor]
    I --> G
    H -- Có --> J[Chuyển caller tiếp theo]
    J --> K{Còn caller?}
    K -- Có --> F
    K -- Không --> L[Xóa code cũ và chạy CI đầy đủ]
```

Nếu test thất bại, hãy xác định đó là thay đổi hành vi ngoài ý muốn, test phụ thuộc implementation, hay bug cũ được phát hiện. Không nên sửa test chỉ để pipeline xanh nếu chưa hiểu nguyên nhân.

## 8. So sánh kết quả trước và sau refactor

Khi có thể chạy hai implementation trên cùng một tập input, differential testing giúp phát hiện khác biệt. Cách làm là đưa cùng dữ liệu vào implementation cũ và mới, sau đó so sánh kết quả theo contract đã xác định.

### Ví dụ kiểm tra hàm thuần

```java
for (Order order : representativeOrders) {
    int oldResult = legacyCalculator.calculate(order);
    int newResult = sharedCalculator.calculate(order);

    assertEquals(oldResult, newResult,
        "Behavior changed for order " + order.id());
}
```

Đoạn mã chỉ minh họa cách so sánh kết quả của một hàm thuần. Trong test thật, tập input cần bao gồm trường hợp biên và dữ liệu đại diện; không nên đưa dữ liệu production nhạy cảm vào test log.

### So sánh sâu hơn output

Với các kết quả phức tạp, so sánh cần xác định rõ:

- Field nào là contract và phải giống hệt?
- Field nào được phép khác như timestamp, generated ID hoặc thứ tự không có ý nghĩa?
- Số thập phân được so sánh chính xác hay theo tolerance đã thống nhất?
- Collection có yêu cầu thứ tự không?
- Null, empty và missing field có ý nghĩa khác nhau không?
- Exception cần cùng loại, cùng mã lỗi hay chỉ cùng phân loại?

Không nên bỏ qua khác biệt bằng cách chuẩn hóa quá rộng. Nếu test xóa hết timestamp, field trạng thái hoặc thứ tự event trước khi so sánh, nó có thể che mất một thay đổi thực sự quan trọng.

### Khi không thể chạy song song

Với code có side effect như ghi database, gửi thanh toán hoặc publish event, không nên gọi cả implementation cũ và mới trên cùng môi trường thật chỉ để so sánh. Cách đó có thể tạo giao dịch hoặc side effect hai lần. Hãy dùng test double, sandbox, transaction rollback, fixture cô lập hoặc snapshot dữ liệu để so sánh an toàn.

## 9. Xác minh side effect và thứ tự thực thi

Kết quả trả về giống nhau chưa đủ nếu refactor thay đổi tác động phụ.

Hãy kiểm tra:

- **Database:** số lần ghi, thứ tự cập nhật, transaction boundary, rollback và tính nhất quán.
- **Event/message:** loại event, payload, số lần phát, thứ tự và thời điểm phát so với commit.
- **HTTP/API call:** endpoint, method, header, payload, timeout và retry.
- **Cache:** key, thời hạn, invalidation và hành vi khi cache miss.
- **Log/audit:** sự kiện quan trọng, correlation ID và dữ liệu nhạy cảm được ghi.
- **Resource:** mở/đóng file, connection, lock và stream.
- **Concurrency:** khóa, thứ tự xử lý, race condition và idempotency.

Ví dụ, implementation cũ cập nhật database rồi mới phát event sau khi transaction commit. Abstraction mới phát event trước khi transaction hoàn tất. Unit test kiểm tra kết quả trả về vẫn pass, nhưng consumer có thể nhận event cho một giao dịch sau đó rollback. Đây là thay đổi hành vi cần phát hiện bằng integration test hoặc test kiểm soát transaction/event.

## 10. Kiểm tra ngoại lệ và các trường hợp biên

Refactor thường làm lộ ra các khác biệt nhỏ giữa các caller. Trước khi kết luận hành vi được giữ nguyên, hãy xem các trường hợp:

- Null, empty, missing field và giá trị mặc định.
- Giá trị nhỏ nhất/lớn nhất, overflow và rounding.
- Unicode, locale, timezone và định dạng ngày giờ.
- Đầu vào sai định dạng hoặc vượt giới hạn.
- Timeout, retry, dependency không sẵn sàng và exception.
- Người dùng thiếu quyền hoặc trạng thái không hợp lệ.
- Dữ liệu trùng, xử lý lặp và request không idempotent.
- Thứ tự phần tử, thứ tự event và tính nhất quán giữa các module.

Nếu hai đoạn code có hành vi khác nhau ở một số trường hợp, hãy quyết định xem đó là khác biệt nghiệp vụ cần giữ hay là bug cần sửa. Không nên giấu khác biệt bằng một tham số boolean khó hiểu như `useLegacyMode`; hãy đặt tên theo chính sách hoặc contract thực sự.

## 11. Kết hợp test với coverage và duplication metric

Sau refactor, nhóm có thể quan sát các chỉ số:

| Bằng chứng | Điều nó cho biết | Điều nó không chứng minh |
|---|---|---|
| **Line coverage** | Dòng mã có thể thực thi nào đã chạy. | Mọi nhánh hoặc hành vi đều đã được xác minh. |
| **Branch coverage** | Các kết quả rẽ nhánh nào đã chạy. | Mọi tổ hợp điều kiện hoặc mọi đường đi đều đúng. |
| **Instruction coverage** | Các lệnh ở mức công cụ đo đã chạy. | Hành vi nghiệp vụ và side effect được giữ nguyên. |
| **Duplication metric** | Mức mã trùng lặp theo thuật toán của analyzer. | Abstraction mới có đúng ý nghĩa hoặc dễ bảo trì hơn. |
| **Regression test** | Những hành vi được test vẫn đạt sau thay đổi. | Không có lỗi nào ngoài tập trường hợp đã thiết kế. |
| **Differential test** | Kết quả cũ và mới có giống nhau trên tập input so sánh. | Tập input đại diện cho mọi tình huống thực tế. |
| **Integration/contract test** | Tương tác và contract trong phạm vi test vẫn đúng. | Toàn bộ hệ thống production không thể gặp lỗi. |

Coverage có thể tăng hoặc giảm sau refactor do số dòng và cấu trúc nhánh thay đổi. Duplication giảm cũng có thể chỉ phản ánh công cụ nhận diện code clone khác đi. Hãy đọc các metric cùng report test và diff, không đặt mục tiêu giảm duplication bằng mọi giá.

## 12. Đưa xác minh refactor vào PR và CI

PR giảm duplication nên giải thích rõ hành vi được bảo vệ và bằng chứng đã chạy. Một pipeline có thể gồm:

1. Build và chạy unit test.
2. Chạy characterization/regression tests của các caller liên quan.
3. Chạy contract hoặc integration tests nếu refactor ảnh hưởng đến API, database, event hoặc transaction.
4. Chạy architecture tests nếu thay đổi ranh giới module hoặc hướng phụ thuộc.
5. Thu thập line/branch coverage và duplication report.
6. So sánh các metric trên phạm vi phù hợp, đặc biệt là mã mới.
7. Chạy quality gate và lưu report gắn với commit.

Trong PR description, người viết nên nêu:

- Những đoạn logic nào được hợp nhất và lý do chúng có cùng ý nghĩa.
- Hành vi/contract nào phải giữ nguyên.
- Test mới hoặc test hiện có nào bảo vệ các trường hợp quan trọng.
- Side effect, exception và thứ tự xử lý đã được kiểm tra ra sao.
- Kết quả trước-sau của duplication, coverage hoặc complexity nếu có ý nghĩa.
- Những khác biệt được chủ động giữ lại hoặc thay đổi theo yêu cầu nghiệp vụ.

Không nên dùng một câu “refactor only, no behavior change” thay cho bằng chứng. Hãy liên kết test và báo cáo để reviewer có thể kiểm tra.

## 13. Ví dụ thực tế: hợp nhất logic chuẩn hóa địa chỉ

Một hệ thống có hai module cùng chuẩn hóa địa chỉ giao hàng. Báo cáo duplication cho thấy cả hai cùng trim chuỗi, chuyển khoảng trắng liên tiếp thành một dấu cách và chuẩn hóa mã bưu chính. Tuy nhiên, module nội địa giữ nguyên dấu tiếng Việt và áp dụng quy tắc mã bưu chính trong nước; module quốc tế xử lý country code và một số định dạng khác.

Nhóm thực hiện:

1. So sánh logic và xác nhận ba thao tác trim, whitespace normalization và một số bước định dạng thực sự dùng chung.
2. Viết characterization tests cho địa chỉ nội địa, quốc tế, chuỗi Unicode, null, empty và mã bưu chính không hợp lệ.
3. Tạo một helper dùng chung cho các bước chuẩn hóa không phụ thuộc quốc gia.
4. Giữ phần validation và format theo quốc gia trong từng module.
5. Chuyển một caller trước, chạy test và so sánh output cũ/mới trên fixture đã chọn.
6. Chuyển caller còn lại sau khi test đầu tiên đạt.
7. Chạy integration test để xác nhận API response và dữ liệu lưu trong database không thay đổi ngoài ý muốn.
8. Chạy full CI và xem duplication report để xác nhận phần lặp có ý nghĩa đã giảm.

Kết quả là nhóm giảm được phần lặp thực sự dùng chung, trong khi các quy tắc theo quốc gia vẫn tách biệt. Đây là cách giảm duplication mà không ép các khái niệm nghiệp vụ khác nhau vào một abstraction.

## 14. Khi test thất bại sau refactor

Một test thất bại không tự cho biết refactor sai hay test cũ không ổn định. Hãy điều tra theo trình tự:

1. Tái chạy test thất bại trong môi trường có thể tái lập.
2. Xác định assertion, input và trạng thái hệ thống tại thời điểm lỗi.
3. So sánh implementation cũ và mới trên cùng fixture nếu có thể.
4. Kiểm tra thay đổi về điều kiện, thứ tự, exception và side effect.
5. Xác định test có phụ thuộc vào chi tiết triển khai đã thay đổi hay không.
6. Nếu hành vi mới là bug, sửa refactor và giữ test làm regression test.
7. Nếu test phản ánh yêu cầu cũ đã được thay đổi có chủ đích, xác nhận yêu cầu mới và cập nhật test cùng tài liệu.
8. Chạy lại các test liên quan và toàn bộ CI cần thiết.

Không nên xóa test hoặc nới assertion chỉ để làm pipeline pass. Mọi thay đổi kỳ vọng cần được giải thích bằng yêu cầu nghiệp vụ hoặc quyết định có thẩm quyền.

## 15. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Gộp hai đoạn chỉ vì cú pháp giống nhau. | Khác biệt nghiệp vụ bị mất. | So sánh ý nghĩa, contract và quy tắc thay đổi. |
| Refactor trước khi ghi nhận hành vi cũ. | Khó biết kết quả nào là thay đổi ngoài ý muốn. | Viết characterization/regression tests trước. |
| Chỉ kiểm tra giá trị trả về. | Side effect, transaction hoặc event có thể thay đổi. | Kiểm tra state, exception, ordering và integration contract. |
| Chuyển tất cả caller trong một thay đổi lớn. | Khó khoanh vùng nguyên nhân khi test fail. | Chuyển từng caller và chạy test sau mỗi bước. |
| Dùng mock cho mọi dependency. | Test có thể không phát hiện thay đổi trong tích hợp thật. | Bổ sung integration/contract tests ở ranh giới quan trọng. |
| So sánh output sau khi loại bỏ quá nhiều field. | Khác biệt quan trọng bị che. | Định nghĩa rõ field nào là contract và được phép khác. |
| Chạy old và new implementation cùng side effect trên môi trường thật. | Giao dịch, event hoặc request có thể bị thực hiện hai lần. | Dùng fixture cô lập, sandbox, rollback hoặc test double. |
| Xem duplication giảm là thành công duy nhất. | Abstraction có thể khó hiểu và hành vi bị đổi. | Đánh giá cả contract, test, khả năng bảo trì và metric. |

## 16. Checklist xác nhận hành vi sau khi giảm duplication

### Trước refactor

- [ ] Đã xác định các caller và nhóm code trùng.
- [ ] Đã xác nhận logic có cùng ý nghĩa nghiệp vụ.
- [ ] Đã ghi rõ input/output, exception, side effect và invariant.
- [ ] Đã nhận diện các khác biệt có chủ đích.
- [ ] Đã có characterization/regression tests cho trường hợp bình thường và biên.
- [ ] Test đã pass trên implementation hiện tại.

### Trong refactor

- [ ] Abstraction có tên và trách nhiệm rõ.
- [ ] Thay đổi được chia nhỏ theo caller hoặc module.
- [ ] Test được chạy sau mỗi bước chuyển đổi.
- [ ] Thứ tự xử lý, transaction, event và exception được giữ theo contract.
- [ ] Không thêm cờ hoặc tham số chung chung để che các quy tắc khác nhau.

### Sau refactor

- [ ] Regression, unit, contract và integration tests phù hợp đều pass.
- [ ] Kết quả trước-sau được so sánh trên cùng input khi có thể.
- [ ] Side effect, state và ordering đã được xác minh.
- [ ] Coverage report thuộc đúng commit và được đọc theo đúng loại metric.
- [ ] Duplication giảm ở phần logic thực sự dùng chung.
- [ ] Các khác biệt nghiệp vụ có chủ đích vẫn được giữ.
- [ ] PR mô tả bằng chứng và các rủi ro còn lại.

Giảm duplication an toàn là quá trình làm rõ phần logic thực sự dùng chung, ghi nhận hành vi hiện tại và thay đổi cấu trúc từng bước. Khi test bảo vệ contract, so sánh trước-sau được thực hiện trên dữ liệu phù hợp và side effect được kiểm tra, nhóm có cơ sở tốt hơn để xác nhận refactor không làm thay đổi hành vi ngoài dự kiến.
