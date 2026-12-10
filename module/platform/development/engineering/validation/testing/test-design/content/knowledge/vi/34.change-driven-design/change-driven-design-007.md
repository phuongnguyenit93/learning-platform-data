# TDD và vai trò của việc thiết kế hành vi trước khi triển khai

TDD (Test-Driven Development) là cách phát triển trong đó nhóm viết một test mô tả hành vi mong muốn trước khi viết phần triển khai tương ứng. Test đầu tiên thường thất bại vì hành vi chưa tồn tại; sau đó lập trình viên viết lượng code tối thiểu để test chuyển sang pass, rồi refactor để cải thiện cấu trúc mà vẫn giữ hành vi đã xác nhận.

Giá trị quan trọng của TDD nằm ở việc buộc nhóm làm rõ **hệ thống phải làm gì trước khi quyết định sẽ xây dựng nó như thế nào**. Khi thiết kế hành vi trước, yêu cầu, đầu vào, kết quả, quy tắc biên và lỗi có thể được thảo luận bằng ví dụ cụ thể. Test trở thành một đặc tả có thể thực thi, hỗ trợ thiết kế API, phân tách trách nhiệm và phát hiện sớm giả định sai.

Trong phạm vi **VALIDATION_TESTING_TEST_DESIGN**, TDD liên hệ trực tiếp với việc chuyển yêu cầu và quy tắc nghiệp vụ thành test case có đầu vào, expected result và khả năng truy vết. Bài học này trình bày chu trình Red–Green–Refactor, cách chọn hành vi để viết test trước, cách thiết kế test ở các cấp độ, ví dụ phát triển một luồng chuyển tiền, cách xử lý test double, refactor, TDD với hệ thống legacy và các sai lầm thường gặp. TDD là một kỹ thuật phát triển và thiết kế; chất lượng của nó vẫn phụ thuộc vào chất lượng yêu cầu, test oracle và cách nhóm đánh giá rủi ro.

## 1. TDD là gì?

TDD là một vòng lặp ngắn:
1. Viết một test thể hiện hành vi tiếp theo cần có.
2. Chạy test và xác nhận nó thất bại vì hành vi chưa được triển khai.
3. Viết lượng code tối thiểu để test pass.
4. Chạy lại toàn bộ test liên quan.
5. Refactor code và test để cải thiện cấu trúc mà không đổi hành vi.
6. Lặp lại với ví dụ tiếp theo.

Chu trình thường được gọi là **Red–Green–Refactor**:
- **Red:** test mới thất bại.
- **Green:** phần triển khai đáp ứng test.
- **Refactor:** cải thiện cấu trúc, giữ test pass.

~~~mermaid
flowchart LR
    A["RED<br/>Viết test và xác nhận thất bại"] --> B["GREEN<br/>Triển khai tối thiểu để pass"]
    B --> C["REFACTOR<br/>Cải thiện cấu trúc, giữ hành vi"]
    C --> A
~~~

TDD không chỉ là viết test trước cho đủ coverage. Test cần diễn đạt hành vi có ý nghĩa với người sử dụng hoặc hợp đồng của thành phần. Một test kiểm tra private method hoặc tên biến nội bộ có thể thất bại khi refactor dù hành vi bên ngoài không đổi.

### 1.1. TDD khác với kiểm thử sau khi triển khai

Trong cách làm test-after, lập trình viên thường:
- Đọc yêu cầu.
- Viết code.
- Sau đó nghĩ cách kiểm tra code đã viết.

Trong TDD:
- Chuyển yêu cầu thành ví dụ hành vi trước.
- Xem test như một client của thiết kế dự kiến.
- Quan sát test khó viết ở đâu để phát hiện API hoặc trách nhiệm chưa hợp lý.
- Chỉ thêm triển khai khi đã có một ví dụ cụ thể cần được đáp ứng.

Test-after vẫn có giá trị và cần thiết trong nhiều tình huống. Khác biệt là TDD dùng test trước như công cụ khám phá và định hình thiết kế trong lúc phát triển.

### 1.2. TDD không đồng nghĩa với test-first ở mọi cấp

Test-first là nguyên tắc rộng hơn: tạo kiểm tra trước khi triển khai. TDD thường nhấn mạnh vòng lặp nhỏ, test tự động và refactor liên tục ở cấp đơn vị hoặc thành phần. Acceptance test có thể được viết trước một feature hoặc một lát chức năng, nhưng không nhất thiết chạy trong chu kỳ vài phút như unit-level TDD.

## 2. Vai trò của thiết kế hành vi trước khi triển khai

Thiết kế hành vi trước giúp nhóm trả lời các câu hỏi quan trọng khi chi phí thay đổi còn thấp:
- Ai gọi chức năng và trong ngữ cảnh nào?
- Đầu vào hợp lệ là gì?
- Hệ thống phải trả kết quả nào?
- Trạng thái nào được phép thay đổi?
- Side effect nào phải xảy ra hoặc không được xảy ra?
- Điều kiện biên và trường hợp lỗi là gì?
- Hành vi nào thuộc trách nhiệm của thành phần đang thiết kế?

### 2.1. Biến yêu cầu thành ví dụ cụ thể

Yêu cầu “chuyển tiền an toàn” quá rộng để làm test trực tiếp. Có thể phân rã thành các quy tắc cần được chủ sở hữu nghiệp vụ xác nhận:

- Số tiền chuyển phải lớn hơn 0.
- Tài khoản nguồn và đích phải khác nhau.
- Cả hai tài khoản phải đang hoạt động.
- Tài khoản nguồn phải có đủ số dư khả dụng.
- Khi chuyển thành công, số dư nguồn giảm và số dư đích tăng cùng một số tiền.
- Nếu giao dịch thất bại trước commit, không tài khoản nào bị thay đổi.
- Một yêu cầu được retry với cùng operation identity không được tạo giao dịch trùng.

Mỗi quy tắc có thể trở thành một hoặc nhiều test case. Việc viết ví dụ giúp phát hiện các điểm chưa rõ như phí, hạn mức, tiền tệ, làm tròn và thời điểm khóa số dư.

### 2.2. Thiết kế hành vi trước giúp phát hiện yêu cầu mơ hồ

Nếu nhóm không thống nhất:
- Số dư khả dụng hay số dư sổ cái được dùng để kiểm tra?
- Chuyển toàn bộ số dư có được phép không?
- Tài khoản bị khóa giữa lúc kiểm tra và commit thì sao?
- Cùng một operation ID nhưng payload khác được xử lý thế nào?

thì chưa thể viết expected result đáng tin cậy. Hãy ghi open question và xác nhận quy tắc trước khi biến nó thành assertion. Test không nên biến một giả định chưa được phê duyệt thành contract.

### 2.3. Test là một góc nhìn về thiết kế

Khi test một chức năng qua API công khai, nhóm đang xem thiết kế như một consumer. Nếu cần khởi tạo quá nhiều trạng thái nội bộ hoặc gọi nhiều private method để viết test, có thể:
- Thành phần có quá nhiều trách nhiệm.
- API chưa biểu đạt rõ hành vi.
- Dependency chưa được tách tại ranh giới hợp lý.
- State transition chưa được mô hình hóa.
- Test đang phụ thuộc implementation detail.

Khó khăn khi viết test là tín hiệu để xem xét thiết kế, không phải bằng chứng tự động rằng code sai.

## 3. Chu trình Red–Green–Refactor

### 3.1. Red: viết test nhỏ và thấy nó thất bại

Test mới cần thất bại vì đúng lý do đang nhắm tới:
- Hành vi chưa được triển khai.
- Expected result chưa được đáp ứng.
- Quy tắc cụ thể còn thiếu.

Nếu test fail do môi trường không khởi động, fixture lỗi hoặc syntax sai, đó chưa phải tín hiệu Red hữu ích. Hãy sửa điều kiện chạy để test có thể chứng minh thiếu hành vi.

Một test Red tốt:
- Có tên mô tả hành vi.
- Có đầu vào rõ.
- Có expected cụ thể.
- Thất bại ở assertion liên quan.
- Chạy nhanh và có thể tái lập.

### 3.2. Green: triển khai tối thiểu

Mục tiêu là làm test pass với lượng code nhỏ nhất đủ đáp ứng ví dụ hiện tại. Không cần thiết kế trước mọi khả năng hoặc xây dựng framework tổng quát khi chưa có nhu cầu.

Tuy nhiên, “tối thiểu” không có nghĩa viết giải pháp gian lận để pass một fixture duy nhất. Code phải đáp ứng quy tắc đã được xác định và giữ các invariant cơ bản. Sau mỗi bước, chạy cả test mới và test liên quan trước đó.

### 3.3. Refactor: cải thiện cấu trúc mà không đổi hành vi

Khi test pass, có thể:
- Đổi tên để diễn đạt ý nghĩa.
- Tách trách nhiệm.
- Loại bỏ lặp.
- Đưa logic vào domain object hoặc service phù hợp.
- Làm rõ dependency.
- Cải thiện error handling.
- Đơn giản hóa test setup.

Sau refactor, chạy lại test để xác nhận hành vi không đổi. Không thêm một thay đổi nghiệp vụ mới vào bước refactor vì khi đó không còn rõ test đang bảo vệ điều gì.

### 3.4. Vòng lặp ngắn

Giữ vòng lặp nhỏ giúp nguyên nhân fail dễ xác định. Nếu viết nhiều test cùng lúc rồi triển khai một khối code lớn, nhóm khó biết thay đổi nào tạo ra lỗi. Một test mới hoặc một nhóm ví dụ rất gần nhau thường đủ để định hướng bước tiếp theo.

## 4. Chọn hành vi đầu tiên để viết test

Không nên bắt đầu bằng một test ngẫu nhiên. Chọn hành vi có giá trị cao, đơn giản để quan sát và tạo nền cho các bước tiếp theo.

Có thể ưu tiên:
- Quy tắc cốt lõi của nghiệp vụ.
- Hành vi happy path nhỏ nhất.
- Một invariant quan trọng.
- Điều kiện biên dễ gây lỗi.
- Một lỗi có hậu quả cao.
- Một contract mà nhiều thành phần phụ thuộc.

### 4.1. Bắt đầu từ một ví dụ đơn giản

Với chức năng chuyển tiền, có thể bắt đầu bằng ví dụ:
- Tài khoản nguồn có 1.000.000 đồng.
- Tài khoản đích có 200.000 đồng.
- Chuyển 100.000 đồng.
- Kết quả thành công.
- Số dư nguồn còn 900.000 đồng.
- Số dư đích còn 300.000 đồng.

Sau khi ví dụ này pass, thêm ví dụ số tiền không hợp lệ, số dư không đủ, tài khoản bị khóa và xử lý lỗi. Thứ tự có thể thay đổi theo risk; không có quy tắc rằng happy path luôn phải là test đầu tiên.

### 4.2. Chọn test theo risk

Nếu chức năng có rủi ro lớn về quyền truy cập, có thể bắt đầu bằng một test deny. Nếu lỗi chính trong quá khứ là giao dịch trùng, có thể bắt đầu bằng idempotency. TDD là chu trình phát triển, không phải yêu cầu phải đi từ tình huống dễ nhất.

### 4.3. Không bắt đầu bằng test quá lớn

Một test end-to-end có thể hữu ích để mô tả luồng tổng thể, nhưng thường không phải vòng Red–Green đầu tiên nếu nó đòi hỏi nhiều service và fixture. Bắt đầu ở ranh giới nhỏ có thể quan sát được, rồi bổ sung acceptance/integration test cho luồng tích hợp.

## 5. Từ requirement đến test đầu tiên

Trước khi viết code test, lập một bản mô tả ngắn:

| Thành phần | Ví dụ chuyển tiền |
|---|---|
| Requirement | Chuyển tiền giữa hai tài khoản đang hoạt động |
| Actor | Chủ tài khoản đã xác thực |
| Input | Source, destination, amount, operation ID |
| Preconditions | Hai tài khoản tồn tại và đang hoạt động |
| Expected response | Kết quả giao dịch theo contract |
| Expected state | Số dư nguồn giảm, đích tăng |
| Invariant | Tổng tiền được bảo toàn nếu không có phí |
| Forbidden effect | Không ghi debit nếu credit không thể hoàn tất |
| Risk | Giao dịch một nửa, chuyển trùng, vượt số dư |
| Test condition | Chuyển hợp lệ, số dư không đủ, retry cùng key |

Bản mô tả này là cầu nối giữa yêu cầu và test. Nó giúp reviewer kiểm tra expected trước khi code implementation tạo ra một cách hiểu mặc định.

### 5.1. Đặt tên test theo hành vi

Tên tốt thường có cấu trúc:
- Hành động + điều kiện + kết quả.
- Given/When/Then.
- transfer_whenSourceHasEnoughBalance_debitsAndCreditsBothAccounts.

Tên nên mô tả điều quan sát được, không mô tả chi tiết implementation như callsRepositoryMethodThreeTimes.

### 5.2. Tách Arrange, Act, Assert

- **Arrange:** tạo trạng thái ban đầu.
- **Act:** gọi hành vi đang kiểm tra.
- **Assert:** xác minh kết quả và side effect.

Giữ ranh giới này rõ để người đọc hiểu test đang chứng minh điều gì.

## 6. Ví dụ TDD: xây dựng hành vi chuyển tiền

Ví dụ dưới đây giả định quy tắc đã được nghiệp vụ phê duyệt:
- Amount phải dương.
- Source và destination phải khác nhau.
- Hai tài khoản phải hoạt động.
- Source có đủ số dư khả dụng.
- Chuyển thành công phải debit và credit cùng một transaction.
- Nếu validation hoặc business rule fail, không thay đổi số dư.
- Operation ID được dùng để nhận diện yêu cầu retry.

Ví dụ không mô tả đầy đủ một hệ thống ngân hàng. Nó minh họa cách phát triển theo từng hành vi và cần bổ sung kiểm soát giao dịch, concurrency, audit và bảo mật theo contract thực tế.

### 6.1. Test đầu tiên: chuyển thành công

Viết test trước khi triển khai:

~~~java
@Test
void transfer_whenSourceHasEnoughBalance_updatesBothBalances() {
    Account source = account("A-01", 1_000_000);
    Account target = account("B-01", 200_000);

    TransferResult result =
        transferService.transfer(source.id(), target.id(), 100_000, "OP-01");

    assertEquals(TransferStatus.COMPLETED, result.status());
    assertEquals(900_000, accountRepository.balanceOf(source.id()));
    assertEquals(300_000, accountRepository.balanceOf(target.id()));
}
~~~

Test này định nghĩa:
- Input.
- Trạng thái ban đầu.
- Kết quả nghiệp vụ.
- Thay đổi của cả hai tài khoản.

Nếu chưa có service, test có thể chưa compile. Sau khi tạo skeleton cần chạy test để xác nhận nó fail do hành vi chưa được triển khai, không phải do môi trường.

### 6.2. Green: triển khai hành vi nhỏ nhất

Có thể bắt đầu với service sử dụng repository và transaction boundary phù hợp:

~~~java
TransferResult transfer(
    AccountId sourceId,
    AccountId targetId,
    Money amount,
    OperationId operationId
) {
    validatePositive(amount);
    validateDifferentAccounts(sourceId, targetId);

    return transaction.execute(() -> {
        Account source = accounts.lockForUpdate(sourceId);
        Account target = accounts.lockForUpdate(targetId);

        requireActive(source);
        requireActive(target);
        requireSufficientFunds(source, amount);

        source.debit(amount);
        target.credit(amount);
        transfers.record(sourceId, targetId, amount, operationId);

        return TransferResult.completed(operationId);
    });
}
~~~

Đây là pseudocode mô tả cấu trúc, không phải triển khai production hoàn chỉnh. Cơ chế lock, isolation, idempotency và transaction phải theo database và kiến trúc thực tế.

### 6.3. Test tiếp theo: số tiền bằng 0

Thêm test cho boundary:

~~~java
@Test
void transfer_whenAmountIsZero_rejectsWithoutChangingBalances() {
    Account source = account("A-01", 1_000_000);
    Account target = account("B-01", 200_000);

    TransferResult result =
        transferService.transfer(source.id(), target.id(), 0, "OP-02");

    assertEquals(TransferStatus.REJECTED, result.status());
    assertEquals(1_000_000, accountRepository.balanceOf(source.id()));
    assertEquals(200_000, accountRepository.balanceOf(target.id()));
}
~~~

Nếu contract quy định request invalid trả validation error thay vì TransferResult.REJECTED, expected phải dùng response/error model tương ứng. Điều quan trọng là test xác minh không có thay đổi số dư.

Sau đó thêm amount âm và amount nhỏ nhất được phép nếu miền tiền tệ có precision cụ thể. Không giả định mọi currency đều có hai chữ số thập phân.

### 6.4. Test số dư không đủ

~~~java
@Test
void transfer_whenBalanceIsInsufficient_rejectsWithoutDebitOrCredit() {
    Account source = account("A-01", 50_000);
    Account target = account("B-01", 200_000);

    TransferResult result =
        transferService.transfer(source.id(), target.id(), 80_000, "OP-03");

    assertEquals(TransferStatus.INSUFFICIENT_FUNDS, result.status());
    assertEquals(50_000, accountRepository.balanceOf(source.id()));
    assertEquals(200_000, accountRepository.balanceOf(target.id()));
}
~~~

Test này chứng minh cả kết quả từ chối và invariant không thay đổi dữ liệu. Chỉ assert status là chưa đủ vì implementation có thể debit trước rồi trả lỗi.

### 6.5. Test tài khoản không hoạt động

Tạo fixture source hoặc target bị khóa, rồi xác minh:
- Giao dịch bị từ chối theo contract.
- Không debit hoặc credit.
- Không tạo transfer record thành công.
- Audit hoặc event từ chối được ghi nếu policy yêu cầu.

Tách source inactive và target inactive nếu chúng có error code hoặc quy tắc xử lý khác nhau.

### 6.6. Refactor sau khi có nhiều ví dụ

Khi test đã bao phủ success, invalid amount, insufficient funds và inactive account, có thể refactor:
- Tách validation khỏi orchestration nếu trách nhiệm rõ hơn.
- Dùng Money thay cho primitive number.
- Tách Account domain behavior.
- Đưa operation identity vào kiểu riêng.
- Đặt transaction boundary tại application service.
- Chuẩn hóa kết quả từ chối.

Sau mỗi refactor, chạy toàn bộ test liên quan. Nếu test phải sửa chỉ vì tên private method đổi, cần xem test có đang bám implementation detail hay không.

## 7. Thiết kế test cho quy tắc và giá trị biên

TDD có thể dùng các kỹ thuật test design quen thuộc để chọn ví dụ tiếp theo.

### 7.1. Equivalence partitioning

Chia miền đầu vào thành các lớp có hành vi dự kiến giống nhau. Với amount:
- Lớp hợp lệ: lớn hơn 0 và trong giới hạn.
- Lớp zero.
- Lớp âm.
- Lớp vượt hạn mức.
- Lớp sai precision/format nếu API nhận chuỗi.

Viết một đại diện cho mỗi lớp trước, sau đó bổ sung khi risk hoặc logic yêu cầu.

### 7.2. Boundary value analysis

Với minimum amount là 1 đơn vị nhỏ nhất:
- 0.
- 1.
- 2.

Với daily limit L:
- L−1.
- L.
- L+1.

Expected phải theo quy tắc đã xác nhận về việc biên có bao gồm hay không. TDD khiến câu hỏi này xuất hiện trước khi code được viết.

### 7.3. Decision table

Nếu transfer phụ thuộc nhiều điều kiện:

| Source active | Target active | Funds sufficient | Amount valid | Expected |
|---|---|---|---|---|
| Yes | Yes | Yes | Yes | Allow |
| No | Yes | Yes | Yes | Deny |
| Yes | No | Yes | Yes | Deny |
| Yes | Yes | No | Yes | Deny |
| Yes | Yes | Yes | No | Deny |

Không nhất thiết tạo mọi tổ hợp nếu một số tổ hợp không thể xảy ra hoặc đã được bao phủ bởi cùng rule. Ghi rõ cách chọn case theo risk.

### 7.4. State transition

Với transfer:
- CREATED → VALIDATED.
- VALIDATED → PROCESSING.
- PROCESSING → COMPLETED.
- PROCESSING → FAILED.
- PROCESSING → UNKNOWN/RECONCILIATION_REQUIRED nếu kết quả dependency chưa rõ.

Test-first có thể xác định state và transition hợp lệ trước khi thiết kế persistence hoặc orchestration.

## 8. Thiết kế hành vi lỗi và side effect

Test trước giúp làm rõ điều hệ thống không được làm khi một bước thất bại.

Ví dụ:
- Không đủ số dư: không debit, không credit.
- Source bị khóa: không tạo transfer.
- Lỗi ghi ledger trong transaction: rollback các thay đổi cùng transaction.
- Timeout sau khi provider đã xử lý: không tạo giao dịch trùng.
- Retry cùng operation ID: trả kết quả đã biết hoặc tiếp tục an toàn.
- Event publish lỗi: trạng thái outbox phải cho phép phục hồi.

### 8.1. Assert cả kết quả và invariant

Với giao dịch thành công:
- Số dư nguồn giảm đúng amount.
- Số dư đích tăng đúng amount.
- Có một transfer record.
- Ledger entries cân bằng theo quy tắc.
- Event thành công chỉ được phát khi điều kiện hoàn tất.
- Operation ID được liên kết.

Với giao dịch thất bại:
- Không có debit/credit một nửa.
- Không có ledger entry thành công.
- Không có event thành công.
- State chuyển theo failure contract.
- Retry không tạo side effect trùng.

### 8.2. Không viết test giả định transaction implementation

Test behavior nên xác minh tính nguyên tử và trạng thái quan sát được. Không nhất thiết assert chính xác số câu SQL hoặc tên transaction manager. Những chi tiết đó chỉ nên được kiểm tra ở test chuyên biệt nếu có yêu cầu kỹ thuật.

## 9. TDD và thiết kế API

Một test được viết trước buộc nhóm dùng API như một consumer. Điều này có thể phát hiện:
- Tên operation khó hiểu.
- Tham số không cần thiết.
- Kết quả không đủ thông tin.
- Error model không nhất quán.
- Side effect khó quan sát.
- Dependency bị lộ ra caller.
- Không có cách nhận diện retry.

### 9.1. API theo ý định

Test nên gọi hành vi ở mức ý định:
~~~java
transferService.transfer(sourceId, targetId, amount, operationId);
~~~

Thay vì điều khiển một chuỗi setter nội bộ:
~~~java
transfer.setSource(source);
transfer.setTarget(target);
transfer.setAmount(amount);
transfer.setStatus("READY");
transferRepository.save(transfer);
~~~

Cách thứ hai có thể là API nội bộ hợp lệ ở một số mô hình, nhưng nếu caller phải tự quản lý invariant của transfer thì trách nhiệm có thể đang đặt sai chỗ.

### 9.2. Kết quả đủ rõ để kiểm tra

Một operation có thể trả:
- Transfer ID.
- Status.
- Error code có cấu trúc.
- Operation ID.
- Thông tin tiếp tục/tra cứu nếu xử lý bất đồng bộ.

Không trả dữ liệu nhạy cảm hoặc thông tin nội bộ không cần thiết chỉ để test dễ hơn.

### 9.3. Testability là thuộc tính thiết kế

Một thành phần dễ kiểm thử thường có:
- Input và output rõ.
- Dependency ở ranh giới có thể thay thế.
- Side effect được gom tại nơi xác định.
- Clock và random có thể kiểm soát khi cần.
- State transition có quy tắc.
- Error được biểu đạt có cấu trúc.

Không nên thêm hook hoặc public method chỉ để test nếu nó làm API production khó hiểu. Ưu tiên dependency injection, interface tại boundary hoặc test fixture phù hợp.

## 10. TDD ở các cấp độ kiểm thử

TDD có thể diễn ra ở nhiều cấp, nhưng vòng lặp và mục tiêu khác nhau.

| Cấp độ | Test-first thường kiểm tra | Feedback |
|---|---|---|
| Unit | Rule, calculation, invariant | Rất nhanh |
| Component | Service với dependency giả hoặc local | Nhanh |
| Integration | Database, broker, external contract | Chậm hơn |
| Acceptance/API | Hành vi người dùng và contract | Theo feature |
| End-to-end | Journey quan trọng qua nhiều thành phần | Chậm, ít hơn |

### 10.1. Unit-level TDD

Phù hợp với:
- Domain rule.
- Calculation.
- Validation.
- State transition thuần.
- Policy decision.

Test nên kiểm tra kết quả công khai của object hoặc function. Tránh tạo một test cho mọi dòng code nếu chúng không tương ứng với hành vi độc lập.

### 10.2. Component-level TDD

Kiểm tra một thành phần với dependency được kiểm soát. Ví dụ transfer service có thể dùng fake repository hoặc in-memory adapter để xác minh orchestration, nhưng fake phải phản ánh contract cần thiết.

### 10.3. Integration test

Dùng khi cần chứng minh:
- Transaction thực sự rollback/commit.
- Unique constraint hoạt động.
- Query scope đúng.
- Outbox và broker được tích hợp.
- Serialization hoặc database behavior đúng.

Không thể kết luận database transaction đúng chỉ từ unit test dùng mock.

### 10.4. Acceptance test

Acceptance test mô tả behavior theo ngôn ngữ nghiệp vụ. Nó có thể được viết cùng business analyst, product owner và tester trước khi triển khai. Acceptance test giúp thống nhất outcome, trong khi unit TDD giúp phát triển logic nhỏ bên trong.

## 11. Outside-in và inside-out TDD

Hai cách tiếp cận thường gặp:

### 11.1. Outside-in

Bắt đầu từ hành vi ở ranh giới ngoài:
1. Viết acceptance/API test cho use case.
2. Test fail vì workflow chưa có.
3. Thiết kế application service và dependency boundary.
4. Viết test nhỏ cho domain rule hoặc adapter.
5. Triển khai từng phần đến khi scenario ngoài cùng pass.

Phù hợp khi nhóm muốn để hành vi người dùng định hướng kiến trúc và chia trách nhiệm.

### 11.2. Inside-out

Bắt đầu từ domain object hoặc logic lõi:
1. Viết test cho rule nhỏ.
2. Triển khai domain behavior.
3. Kết hợp các object vào service.
4. Thêm integration/acceptance test để xác minh wiring.

Phù hợp khi logic lõi rõ và có thể phát triển độc lập với hạ tầng.

### 11.3. Chọn cách tiếp cận theo rủi ro

Outside-in giúp tránh xây dựng component không phục vụ use case. Inside-out giúp phát triển logic domain rõ ràng. Có thể kết hợp; không có một cách bắt buộc cho mọi feature.

## 12. Test double trong TDD

Test double là đối tượng thay thế dependency thật trong test. Các loại thường gặp:

| Loại | Vai trò |
|---|---|
| Dummy | Được truyền vào nhưng không dùng |
| Stub | Trả response đã định trước |
| Fake | Triển khai đơn giản có hành vi thực |
| Spy | Ghi nhận tương tác |
| Mock | Kiểm tra tương tác được kỳ vọng |

### 12.1. Dùng double ở ranh giới phù hợp

Có thể thay thế:
- Payment provider.
- Email gateway.
- Message broker.
- Clock.
- Random generator.
- External API.

Không nên mock mọi object nội bộ. Nếu test cần mock quá sâu, có thể đang kiểm tra collaboration detail thay vì behavior.

### 12.2. Tránh over-mocking

Một test như:
~~~java
verify(repository).findById(id);
verify(mapper).toDto(entity);
verify(logger).info(anyString());
~~~

có thể pass dù hành vi người dùng không đúng. Ưu tiên assert kết quả và side effect có ý nghĩa. Chỉ assert tương tác khi lời gọi đó là một phần contract quan trọng, chẳng hạn không được gửi payment request khi validation fail.

### 12.3. Fake phải giữ đúng contract

Fake repository cần mô phỏng các semantics quan trọng như uniqueness, transaction hoặc ordering nếu test dựa vào chúng. Nếu fake bỏ qua constraint, test có thể pass nhưng integration thật fail. Dùng contract test để so sánh fake với adapter thật ở các hành vi cần đồng nhất.

## 13. Refactor trong TDD

Refactor là bước chủ động, không phải việc làm tùy chọn sau khi code đã chạy.

### 13.1. Khi nào refactor?

- Logic trùng lặp xuất hiện.
- Tên không diễn đạt domain.
- Một method có quá nhiều trách nhiệm.
- Dependency khó thay thế.
- Test setup lặp hoặc quá phức tạp.
- Error handling không nhất quán.
- Domain invariant bị phân tán.

### 13.2. Refactor code và test

Có thể refactor:
- Production code.
- Test helper.
- Fixture builder.
- Assertion helper.
- Test naming.
- Module boundary.

Không làm thay đổi expected behavior trong bước này. Nếu muốn thay đổi nghiệp vụ, viết test mới hoặc cập nhật test theo requirement đã xác nhận trước.

### 13.3. Giữ test độc lập với implementation

Test nên kiểm tra:
- Giá trị trả về.
- Trạng thái công khai.
- Event hoặc side effect theo contract.
- Invariant.
- Error behavior.

Tránh kiểm tra:
- Private method.
- Số lần gọi helper nội bộ không có ý nghĩa nghiệp vụ.
- Tên biến hoặc cấu trúc class.
- Thứ tự gọi method nội bộ nếu contract không yêu cầu.

### 13.4. Không refactor khi đang Red

Khi test đang fail, thay đổi cấu trúc lớn có thể làm mờ nguyên nhân. Trước tiên hãy làm rõ test fail do thiếu behavior hay do lỗi test. Refactor sau khi suite liên quan đã Green giúp giảm rủi ro.

## 14. TDD với test data và fixture

Fixture cần nhỏ, rõ và phản ánh điều kiện của ví dụ. TDD thường tạo fixture dần theo từng test thay vì dựng trước một graph lớn.

### 14.1. Tạo dữ liệu đúng mục tiêu

Với test insufficient funds, chỉ cần:
- Source account.
- Target account.
- Số dư source thấp hơn amount.
- Operation ID mới.

Không cần tạo transaction history hoặc customer profile nếu chúng không ảnh hưởng behavior đang kiểm tra.

### 14.2. Builder giúp test đọc được

~~~java
Account source = accountFixture()
    .withBalance(Money.of(50_000, VND))
    .active()
    .create();
~~~

Builder nên thể hiện điều kiện quan trọng. Default không nên âm thầm tạo trạng thái ảnh hưởng expected.

### 14.3. Isolation và cleanup

Test cần:
- Tự tạo fixture.
- Không dựa vào test trước.
- Dùng ID/namespace riêng khi chạy song song.
- Cleanup tài nguyên theo ownership.
- Capture evidence trước cleanup khi cần điều tra.

Nếu test xác minh transaction rollback, chọn cơ chế cleanup không làm che mất hành vi commit/rollback cần kiểm tra.

## 15. TDD cho lỗi và điều kiện biên

Happy path không đủ. TDD có thể phát triển theo từng nhóm hành vi:
- Input invalid.
- Boundary.
- Permission denied.
- State conflict.
- Dependency failure.
- Timeout/unknown outcome.
- Retry/idempotency.
- Concurrency.
- Recovery.

### 15.1. Viết test cho failure behavior

Ví dụ payment provider timeout:
- Nếu provider chưa xử lý, hệ thống có thể retry theo policy.
- Nếu provider đã commit nhưng response mất, hệ thống phải tra cứu hoặc retry an toàn bằng operation identity.
- Không tạo payment intent hoặc capture trùng.
- Trạng thái transfer/order phải phản ánh outcome chưa rõ nếu chưa có bằng chứng.

Test cần mô phỏng rõ provider state; một mock chỉ trả timeout mà không ghi nhận việc đã commit sẽ không kiểm tra được tình huống unknown outcome.

### 15.2. Test bất biến

Các invariant hữu ích:
- Tổng tiền được bảo toàn khi không có phí.
- Không tài khoản nào có số dư âm nếu policy cấm.
- Một operation ID chỉ tạo một giao dịch.
- Debit và credit cùng hoàn tất hoặc không có thay đổi.
- Tài khoản inactive không tham gia giao dịch.
- Event thành công không phát trước commit.

### 15.3. Test concurrency

Dùng barrier/latch hoặc cơ chế điều khiển đồng thời để tạo race có thể tái lập:
- Hai request cùng operation ID.
- Hai transfer cùng rút số dư.
- Lock timeout.
- Retry khi request đầu còn xử lý.

Không dùng sleep tùy ý để tạo race. Test concurrency thường cần integration test với database hoặc dependency thật.

## 16. TDD và yêu cầu phi chức năng

Không phải mọi NFR đều có thể được kiểm tra trong một vòng unit-level TDD. Tuy nhiên, test-first vẫn giúp định nghĩa cách quan sát và tiêu chí chấp nhận.

| NFR | Ví dụ test-first |
|---|---|
| Performance | Định nghĩa workload, percentile và ngưỡng trước khi tối ưu |
| Security | Viết allow/deny case cho principal, action và resource |
| Reliability | Xác định trạng thái sau timeout/restart |
| Accessibility | Xác định keyboard/focus/semantic behavior |
| Compatibility | Định nghĩa browser/OS matrix |
| Observability | Xác định correlation fields và secret redaction |
| Data integrity | Xác định invariant và reconciliation behavior |

### 16.1. Performance test-first

Định nghĩa:
- Dataset và workload.
- Concurrency.
- P95/P99 hoặc ngưỡng cần đo.
- Error rate.
- Environment.
- Warm/cold state.

Sau đó triển khai và tối ưu. Không viết một benchmark thiếu workload rồi coi thời gian chạy là yêu cầu.

### 16.2. Security test-first

Ví dụ:
- User A đọc resource của mình: allow.
- User A đọc resource User B: deny.
- Tenant A gửi tenantId của B: vẫn bị giới hạn theo identity.
- Response deny không lộ dữ liệu.
- Không có side effect khi deny.

Các test này có thể định hình API authorization boundary trước khi code endpoint hoàn tất.

### 16.3. Không ép NFR vào assertion giả

Một test unit chạy dưới một millisecond không chứng minh hệ thống đáp ứng SLA production. Chọn cấp test và môi trường có thể cung cấp bằng chứng phù hợp.

## 17. TDD với API contract và Specification by Example

Specification by Example dùng ví dụ cụ thể để làm rõ quy tắc và tạo sự thống nhất giữa business, development và test.

### 17.1. Given–When–Then

~~~gherkin
Feature: Transfer between active accounts

  Scenario: Transfer succeeds when source has sufficient funds
    Given source account has balance 1000000 VND
    And target account has balance 200000 VND
    And both accounts are active
    When 100000 VND is transferred with operation ID "OP-01"
    Then the transfer status is "COMPLETED"
    And source balance is 900000 VND
    And target balance is 300000 VND
~~~

Ví dụ này diễn đạt behavior ở mức nghiệp vụ. Có thể dùng nó làm acceptance test hoặc chuyển thành unit/component test tùy phạm vi.

### 17.2. Scenario Outline

Khi các trường hợp có cùng cấu trúc nhưng dữ liệu khác nhau:

~~~gherkin
Scenario Outline: Invalid amount is rejected
  Given source account has balance 1000000 VND
  When a transfer is requested with amount <amount>
  Then the request is rejected with <reason>
  And both balances remain unchanged

Examples:
  | amount | reason |
  | 0      | AMOUNT_MUST_BE_POSITIVE |
  | -1     | AMOUNT_MUST_BE_POSITIVE |
~~~

Mỗi row vẫn cần có ID hoặc cách liên kết với condition nếu cần truy vết riêng.

### 17.3. Contract trước implementation

Viết consumer-facing test hoặc contract example trước khi triển khai giúp làm rõ:
- Request schema.
- Response schema.
- Status/error code.
- Idempotency behavior.
- Versioning.
- Backward compatibility.

Test contract không thay thế integration test chứng minh service thực thi đúng trong môi trường thật.

## 18. TDD với hệ thống legacy

TDD trong code mới tương đối dễ vì nhóm có thể chọn thiết kế ban đầu. Với hệ thống legacy, hành vi hiện tại có thể chưa được tài liệu hóa, test khó chạy hoặc dependency khó thay thế.

### 18.1. Characterization test

Characterization test ghi lại hành vi hiện tại của hệ thống để nhóm có thể thay đổi an toàn. Nó không tự khẳng định hành vi hiện tại là đúng nghiệp vụ.

Quy trình:
1. Chọn một luồng có phạm vi rõ.
2. Chuẩn bị dữ liệu đại diện.
3. Ghi output, state và side effect hiện tại.
4. Đối chiếu với requirement hoặc chủ sở hữu nghiệp vụ.
5. Xác định behavior được giữ, behavior cần sửa và behavior chưa rõ.
6. Viết test cho behavior đã được xác nhận.
7. Refactor hoặc thay đổi từng bước.

### 18.2. Seam để đưa test vào

Có thể tạo seam tại:
- Clock.
- File system.
- Network client.
- Database access.
- Message publisher.
- External provider.
- Random generator.

Seam là ranh giới cho phép điều khiển hoặc thay thế dependency trong test. Không cần tái cấu trúc toàn bộ legacy system trước khi viết test; có thể mở một đường nhỏ cho hành vi đang thay đổi.

### 18.3. Test-first cho bug fix

Khi phát hiện defect:
1. Tái hiện lỗi bằng test.
2. Xác nhận test fail trên phiên bản lỗi.
3. Sửa code.
4. Xác nhận test pass.
5. Chạy regression liên quan.
6. Liên kết test với defect, requirement và condition.

Test tái hiện lỗi nên được giữ nếu nó bảo vệ một hành vi quan trọng có khả năng tái phát.

## 19. TDD trong nhóm và quy trình review

TDD không chỉ là kỹ thuật cá nhân. Nhóm cần thống nhất cách review test và behavior.

### 19.1. Pair programming

Một người có thể tập trung vào test và behavior; người kia đặt câu hỏi về requirement, edge case và thiết kế. Có thể luân phiên vai trò:
- Driver viết test.
- Navigator review expected và đề xuất ví dụ tiếp theo.
- Sau khi test pass, cùng refactor.

### 19.2. Review test trước code

Reviewer nên xem:
- Test có xuất phát từ requirement/risk?
- Input và precondition có rõ?
- Expected có được phê duyệt?
- Có assertion cho side effect quan trọng?
- Test có phụ thuộc implementation detail?
- Fixture có tối thiểu và độc lập?
- Failure có đủ diagnostics?

Review test trước khi triển khai giúp phát hiện sai cách hiểu nghiệp vụ sớm.

### 19.3. Definition of Done cho một vòng TDD

Có thể dùng checklist:
- Test mới đã fail vì behavior chưa có.
- Expected result đã được xác nhận.
- Implementation tối thiểu đã làm test pass.
- Test liên quan đều pass.
- Refactor đã hoàn tất.
- Fixture và cleanup ổn định.
- Traceability được cập nhật.
- Không có test bị disable để làm pipeline xanh.

## 20. TDD và các chỉ số đánh giá

Không nên đánh giá TDD bằng số lượng test hoặc coverage percentage duy nhất.

Có thể theo dõi:
- Tỷ lệ requirement/condition có test.
- Defect được phát hiện trước khi merge.
- Defect escape sau release.
- Thời gian feedback.
- Test runtime.
- Flaky rate.
- Effort điều tra.
- Maintenance hours.
- Số lần refactor làm thay đổi test không cần thiết.
- Khả năng tái lập defect.

### 20.1. Coverage không chứng minh test tốt

100% line coverage vẫn có thể thiếu:
- Boundary.
- Negative path.
- Authorization.
- Side effect.
- Error handling.
- State transition.

TDD tạo test trước nhưng không bảo đảm test có expected đúng. Cần review test design và traceability.

### 20.2. Đừng biến metric thành mục tiêu sai

Nếu team bị đánh giá theo số test, họ có thể tạo test nhỏ nhưng ít giá trị. Nếu bị đánh giá theo coverage, họ có thể viết assertion yếu để tăng số dòng được chạy. Đánh giá theo risk reduction, chất lượng expected, defect escape và chi phí điều tra phù hợp hơn.

## 21. Khi nào TDD phù hợp và khi nào cần điều chỉnh?

TDD đặc biệt hữu ích khi:
- Business rule rõ hoặc có thể làm rõ qua ví dụ.
- Logic có input/output và expected quan sát được.
- Thành phần có thể kiểm thử nhanh.
- Nhóm cần định hình API hoặc domain model.
- Refactor thường xuyên.
- Lỗi có thể được tái hiện bằng test.

Có thể điều chỉnh khi:
- Đang khám phá công nghệ hoặc giao diện chưa rõ.
- Requirement còn thay đổi và chưa có oracle.
- Tích hợp phần cứng hoặc môi trường khó tự động hóa.
- Prototype có mục tiêu học hỏi ngắn hạn.
- Test setup hiện tại quá đắt để tạo vòng lặp nhỏ.

Trong trường hợp chưa thể viết test tự động, có thể viết example, acceptance criteria, exploratory charter hoặc contract trước. Sau khi có hiểu biết và seam phù hợp, chuyển các hành vi ổn định thành test tự động.

### 21.1. Spike và prototype

Spike dùng để giảm bất định kỹ thuật. Có thể thử nghiệm ngắn rồi bỏ hoặc tái cấu trúc phần code. Không coi prototype chưa có test và kiểm soát là triển khai production-ready.

### 21.2. UI và visual behavior

Với hành vi cảm quan hoặc layout, test-first vẫn có thể xác định acceptance example, screenshot baseline, accessibility requirement và interaction. Tuy nhiên, cần kết hợp review con người vì pixel assertion không phải oracle tốt cho mọi khía cạnh trải nghiệm.

### 21.3. Hệ thống phụ thuộc external provider

Có thể bắt đầu bằng contract/stub để định hình behavior nội bộ, sau đó thêm integration test trên sandbox để kiểm tra protocol và side effect thật. Không để mock là bằng chứng duy nhất cho payment, email hoặc broker.

## 22. Các anti-pattern trong TDD

| Anti-pattern | Hệ quả | Cách cải thiện |
|---|---|---|
| Viết test sau khi code rồi gọi là TDD | Mất vòng lặp thiết kế trước | Viết behavior test trước implementation |
| Test fail vì môi trường | Red không có ý nghĩa | Xác minh test chạy và fail đúng assertion |
| Viết quá nhiều test cùng lúc | Khó xác định nguyên nhân | Vòng lặp nhỏ |
| Code quá nhiều trong Green | Over-engineering | Chỉ triển khai đủ cho ví dụ đã chọn |
| Bỏ qua Refactor | Test và code tích lũy duplication | Dành bước riêng để cải thiện cấu trúc |
| Test private method | Coupling implementation | Assert public behavior |
| Mock mọi dependency | Test chỉ xác minh interaction giả | Dùng double ở boundary |
| Assertion quá yếu | Test pass dù behavior sai | Assert state, output và invariant |
| Fixture quá lớn | Chậm và khó hiểu | Fixture tối thiểu |
| Không test failure path | Side effect lỗi không được phát hiện | Viết test negative/recovery |
| Sửa expected để test pass | Che giấu defect | Đối chiếu requirement trước khi sửa |
| Test flaky bị retry vô hạn | Che defect và tăng runtime | Điều tra nguyên nhân, giới hạn retry |
| Chạy coverage làm mục tiêu | Tăng số lượng test yếu | Đo condition/risk và chất lượng assertion |
| Refactor khi Red | Khó cô lập lỗi | Trở lại Green rồi refactor |

## 23. Bộ test case mẫu cho quy trình TDD

| Test ID | Hành động | Expected |
|---|---|---|
| TDD-01 | Viết test cho behavior chưa triển khai | Test fail đúng assertion |
| TDD-02 | Test fail do environment | Được phân loại là setup issue, không tính Red |
| TDD-03 | Thêm implementation tối thiểu | Test chuyển Green |
| TDD-04 | Chạy toàn bộ test liên quan | Không regression |
| TDD-05 | Refactor sau Green | Hành vi không đổi, suite vẫn pass |
| TDD-06 | Thay đổi private implementation | Test behavior vẫn pass |
| TDD-07 | Thay đổi requirement | Expected và traceability được review |
| TDD-08 | Thêm boundary case | Boundary behavior đúng contract |
| TDD-09 | Thêm negative case | Không có side effect bị cấm |
| TDD-10 | Test dependency timeout | Trạng thái và retry theo policy |
| TDD-11 | Test cùng operation ID | Không tạo side effect trùng |
| TDD-12 | Chạy test độc lập | Không phụ thuộc thứ tự |
| TDD-13 | Chạy test song song | Fixture và cleanup không xung đột |
| TDD-14 | Test trên database thật | Transaction/constraint đúng |
| TDD-15 | Test contract với provider | Adapter tuân thủ contract |
| TDD-16 | Characterization test legacy | Behavior hiện tại được ghi nhận rõ |
| TDD-17 | Bug fix có regression test | Test fail trước fix, pass sau fix |
| TDD-18 | Review test | Có requirement/risk, input và expected rõ |

### 23.1. Tiêu chí pass của quy trình

Không chỉ kiểm tra test cuối cùng pass. Có thể lưu bằng chứng:
- Test revision đầu tiên và kết quả Red.
- Commit/patch implementation.
- Kết quả Green.
- Thay đổi refactor.
- Kết quả regression.
- Requirement/condition link.

Không phải dự án nào cũng cần lưu mọi bước của từng vòng. Với thay đổi quan trọng hoặc quy trình yêu cầu audit, lịch sử commit và CI có thể cung cấp bằng chứng.

## 24. Quy trình áp dụng TDD cho một yêu cầu mới

1. Đọc requirement và xác định actor, input, output, state và side effect.
2. Làm rõ acceptance criteria, boundary và open question.
3. Xác định risk và invariant.
4. Chọn test level phù hợp cho behavior đầu tiên.
5. Viết test có precondition, action và expected.
6. Chạy test để xác nhận Red đúng nguyên nhân.
7. Triển khai lượng code tối thiểu để Green.
8. Chạy test mới và regression liên quan.
9. Refactor code, test và dependency boundary.
10. Chạy lại suite sau refactor.
11. Bổ sung condition tiếp theo theo risk và coverage gap.
12. Cập nhật Requirement ID, Risk ID, Condition ID và Test Case ID.
13. Thu evidence và cập nhật test execution.
14. Review residual risk và test cần chạy ở cấp tích hợp.

### 24.1. Câu hỏi sau mỗi vòng

- Test này chứng minh quy tắc nào?
- Expected có nguồn từ requirement nào?
- Test fail có đúng nguyên nhân không?
- Implementation có thêm logic chưa cần thiết không?
- Có thể đơn giản hóa API hoặc dependency không?
- Có invariant hoặc side effect chưa được assert?
- Test có độc lập và dễ điều tra không?
- Condition tiếp theo có risk cao hơn không?

## 25. Checklist review TDD và thiết kế hành vi

**Trước khi triển khai**
- Requirement và acceptance criteria đã rõ?
- Actor, input, output và state đã được xác định?
- Boundary và negative path quan trọng đã được xem xét?
- Risk và invariant đã được ghi?
- Expected result có nguồn và được xác nhận?
- Test đầu tiên có mục tiêu nhỏ, quan sát được?

**Red**
- Test chạy được trong môi trường?
- Test fail vì hành vi chưa tồn tại?
- Failure nằm ở assertion liên quan?
- Fixture và dependency có thể tái lập?

**Green**
- Implementation chỉ giải quyết behavior cần thiết?
- Không có shortcut chỉ pass một fixture?
- Test mới và test cũ đều pass?
- Side effect và invariant được xác minh?

**Refactor**
- Có giảm duplication và coupling?
- Domain behavior và dependency có trách nhiệm rõ?
- Test vẫn kiểm tra behavior công khai?
- Suite liên quan vẫn pass?
- Không thay đổi nghiệp vụ trong bước refactor?

**Chất lượng test và truy vết**
- Test có Requirement/Risk/Condition ID phù hợp?
- Input, precondition, action và expected đầy đủ?
- Boundary, error và state transition được cover theo risk?
- Fixture nhỏ và cleanup rõ?
- Test có diagnostics đủ để điều tra?
- Integration/contract evidence được bổ sung khi cần?
- Không dùng coverage percentage làm bằng chứng duy nhất?

## 26. Kết luận

TDD đặt việc thiết kế hành vi trước triển khai vào một vòng lặp có thể quan sát: viết test, xác nhận test thất bại đúng nguyên nhân, triển khai tối thiểu và refactor khi suite đã pass. Cách làm này buộc nhóm làm rõ input, expected result, invariant và side effect sớm; đồng thời cho phép dùng test như một consumer để đánh giá API, domain model và ranh giới dependency.

TDD chỉ có giá trị khi test đại diện cho yêu cầu đã được xác nhận và kiểm tra hành vi có ý nghĩa. Hãy chọn ví dụ theo risk, dùng equivalence partitioning, boundary, decision table và state transition để mở rộng có chủ đích, rồi bổ sung integration hoặc acceptance test khi cần bằng chứng ở ranh giới thật. Khi test có liên kết requirement, risk và condition, có fixture độc lập, expected rõ và diagnostics đủ dùng, TDD hỗ trợ phát triển thay đổi nhỏ, refactor an toàn và duy trì độ bao phủ có ý nghĩa trong suốt vòng đời sản phẩm.
