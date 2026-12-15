# Tạo nhiệm vụ rà soát và xác nhận đã hoàn tất

Trong nhóm phát triển dùng Bitbucket, một pull request (PR) thường nhận nhiều nhận xét: có ý kiến nhằm giải thích thiết kế, có câu hỏi cần trả lời, và có lỗi **phải sửa trước khi tích hợp mã**. Nếu tất cả chỉ nằm trong luồng bình luận, nhóm dễ bỏ sót việc cần làm, nhất là khi tác giả tiếp tục push commit, người rà soát đổi ca hoặc PR kéo dài nhiều ngày. **Nhiệm vụ rà soát (review task)** giúp biến một vấn đề cụ thể thành mục việc có trạng thái cần theo dõi và có thể đánh dấu hoàn tất sau khi xác minh.

Bài học thuộc chương **Rà soát mã** của mô-đun **`COLLABORATION_BITBUCKET`**: tổ chức cộng tác qua workspace, repository Git, branch, pull request, code review và merge checks; kết hợp Bitbucket Pipelines, runner, webhook cùng biện pháp bảo mật để quản lý thay đổi và phát hành. Trọng tâm của bài này là **tạo task có thể hành động, sửa và kiểm tra kết quả, xác nhận task đã được giải quyết** — không chỉ nhấn nút đóng task.

> **Lưu ý phiên bản:** Ví dụ dùng quy trình thường thấy trên **Bitbucket Cloud**. Tên mục như **Tasks**, **Create task**, **Add task**, **Resolve** và vị trí thao tác có thể khác theo giao diện, quyền tài khoản hoặc Bitbucket Data Center. Tính năng, mức cưỡng chế merge checks và quyền quản trị phụ thuộc cấu hình, gói dịch vụ và phiên bản; không suy ra tất cả tùy chọn đều có trên mọi workspace.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **comment**, **review task**, **approval**, **merge check** và quyền **merge**.
2. Tạo một review task gắn với thay đổi trong PR, mô tả rõ việc cần sửa và điều kiện chấp nhận.
3. Theo dõi trạng thái **chưa hoàn tất/đã giải quyết**, tìm lại task trong PR và cập nhật khi có commit mới.
4. Xác minh bản sửa bằng diff, commit, test và phản hồi của tác giả trước khi xác nhận hoàn tất.
5. Hiểu cách nhiệm vụ chưa giải quyết liên quan đến merge checks, cùng các trường hợp cần reviewer kiểm tra lại.
6. Xây checklist review có thể áp dụng cho repository Git, mã nghiệp vụ, API, bảo mật và quy trình CI/CD.

## 2. Phân biệt comment, task, approval và merge check

| Đối tượng | Mục đích | Ví dụ | Có thay thế nhau không? |
| --- | --- | --- | --- |
| **Comment (nhận xét)** | Đặt câu hỏi, trao đổi, giải thích hoặc đề xuất không bắt buộc. | “Vì sao sử dụng cache ở bước này?” | Không tự động có trạng thái nhiệm vụ cần giải quyết. |
| **Review task (nhiệm vụ)** | Theo dõi một việc cụ thể mà tác giả/nhóm phải xử lý và cần xác nhận kết quả. | “Thêm test khi người dùng không phải chủ giao dịch yêu cầu hoàn tiền.” | Không phải approval hoặc bằng chứng tự động rằng mã đã đúng. |
| **Approval (chấp thuận)** | Reviewer biểu thị đánh giá tổng thể về PR tại thời điểm review. | “Đã xem các thay đổi và chấp thuận theo quy trình nhóm.” | Không tự giải quyết mọi task; có thể cần review lại sau commit mới. |
| **Merge check** | Điều kiện kỹ thuật/quy trình được cấu hình để kiểm tra trước khi merge. | “Không còn unresolved tasks”, “cần số lượng approval”, “build thành công”. | Mức cưỡng chế phải xác minh ở môi trường thực tế. |
| **Quyền merge** | Quyền của người/tài khoản thực hiện hành động hợp nhất. | Maintainer được phép merge vào `main`. | Có quyền merge không có nghĩa PR đã thỏa mọi điều kiện. |

**Ví dụ:** Reviewer ghi “Tên hàm này hơi khó hiểu” dưới dạng comment; tác giả có thể giải thích. Nhưng nếu reviewer phát hiện thiếu kiểm tra quyền trước thao tác hoàn tiền, nên tạo task với điều kiện chấp nhận rõ. Khi tác giả sửa mã và reviewer đánh giá bản sửa đạt yêu cầu, task có thể được **Resolve**. PR vẫn có thể phải đợi pipeline và các approval khác trước khi merge.

### 2.1. Khi nào tạo task thay vì chỉ comment?

Nên dùng task khi:

- Vấn đề có **hành động bắt buộc** trước khi merge, chẳng hạn lỗi logic, thiếu test quan trọng hoặc rủi ro bảo mật.
- Có thể nêu **tiêu chí hoàn thành** và kiểm tra khách quan.
- Cần theo dõi việc xử lý qua nhiều commit hoặc qua các lượt reviewer khác nhau.
- Nhóm có chính sách phải đóng các task đã thống nhất trước khi tích hợp.

Nên dùng comment thông thường khi:

- Chỉ đặt câu hỏi tìm hiểu hoặc trao đổi một lựa chọn thiết kế chưa có kết luận.
- Gợi ý cải tiến không nằm trong phạm vi PR hiện tại và không phải điều kiện merge.
- Ghi nhận ưu điểm hoặc hướng dẫn mang tính thông tin.

**Không biến mọi comment thành task.** Quá nhiều nhiệm vụ nhỏ, mơ hồ hoặc trùng lặp làm mất tín hiệu quan trọng. Ngược lại, cũng không dùng comment bình thường cho lỗi nghiêm trọng rồi trông đợi mọi người tự nhớ.

## 3. Vòng đời một nhiệm vụ rà soát

```mermaid
flowchart TD
    A["Reviewer đọc diff và xác định vấn đề"] --> B["Tạo task có hành động và tiêu chí đạt"]
    B --> C["Task chưa giải quyết / Open"]
    C --> D["Tác giả sửa mã, thêm test, push commit"]
    D --> E["Phản hồi bằng chứng và commit mới"]
    E --> F{"Reviewer xác minh tiêu chí đạt?"}
    F -->|"Chưa"| G["Giữ task mở; giải thích điểm còn thiếu"]
    G --> D
    F -->|"Đạt"| H["Resolve task / đánh dấu đã giải quyết"]
    H --> I["Rà soát tổng thể PR và các merge checks"]
    I --> J{"Có thay đổi mới làm phát sinh vấn đề?"}
    J -->|"Có"| K["Review lại; tạo hoặc mở lại task nếu tính năng hỗ trợ"]
    K --> C
    J -->|"Không"| L["PR được xem xét merge theo chính sách"]
```

Một task đi qua **ba quyết định riêng**:

1. **Có việc cần sửa hay không?** Reviewer nhận diện lỗi và tạo nhiệm vụ.
2. **Tác giả đã thực hiện việc sửa hay chưa?** Tác giả cung cấp code/test/giải thích.
3. **Việc sửa đã thỏa tiêu chí chưa?** Người rà soát có trách nhiệm kiểm tra và xác nhận.

Trong Bitbucket, trạng thái task có thể biểu diễn dưới dạng đang mở và đã giải quyết. Hành động bấm **Resolve** chủ yếu thay đổi trạng thái theo dõi; nó **không chạy test, không xác minh logic tự động và không tạo approval**.

## 4. Chuẩn bị PR để reviewer tạo task có chất lượng

Trước khi review, hãy xác định:

- **Source và destination:** PR lấy commit từ branch nào, vào `main` hay release branch nào?
- **Phạm vi yêu cầu:** ticket/báo lỗi, hành vi dự kiến và những trường hợp không thuộc PR.
- **Thay đổi mã:** file diff, commit, cấu hình, migration, tài liệu và test liên quan.
- **Trạng thái CI:** Bitbucket Pipelines hoặc hệ thống kiểm thử đã chạy trên **commit nào**? Thành công, thất bại hay chưa chạy?
- **Rủi ro tích hợp:** dữ liệu, API contract, quyền truy cập, biến môi trường, webhook, runner và khả năng rollback.
- **Quy tắc nhóm:** những nhiệm vụ nào bắt buộc xử lý trước merge; ai có thẩm quyền chấp thuận ngoại lệ?

Việc tạo task trên đúng phiên bản diff giúp người xử lý hiểu ngữ cảnh. Nếu PR đã có commit mới, hãy kiểm tra mình đang nhìn **diff hiện tại** hay phần thảo luận từ commit cũ; một comment gắn với đoạn mã trước đó có thể trở thành *outdated*.

### 4.1. Mẫu PR đủ thông tin để bắt đầu review

```markdown
## Mục tiêu
PAY-142: Người dùng chỉ được hoàn tiền giao dịch thuộc quyền của mình.

## Thay đổi
- Kiểm tra quyền sở hữu giao dịch ở phía server.
- Xử lý trường hợp yêu cầu không được phép.
- Bổ sung unit/integration test cho các trường hợp biên.

## Kiểm thử
- Unit tests: đã chạy cục bộ.
- Bitbucket Pipelines: xem build gắn với commit cuối của PR.

## Rủi ro
- Thay đổi mã lỗi trả về cho API refund.
- Cần theo dõi tỷ lệ yêu cầu bị từ chối sau phát hành.
```

Tác giả không cần trình bày tất cả thông tin kỹ thuật trong PR, nhưng phải cung cấp đủ để reviewer biết **đúng kỳ vọng** khi tạo task và kiểm chứng.

## 5. Tạo review task trong Bitbucket

### 5.1. Từ đoạn mã trong diff

Quy trình thường dùng trên Bitbucket Cloud:

1. Mở **workspace** và **repository** chứa PR cần review.
2. Vào **Pull requests**, chọn PR đúng mã/ticket và xác nhận source/destination.
3. Mở phần **Files changed** hoặc trang diff tương đương.
4. Tìm file và các dòng chứa vấn đề. Chọn dòng hoặc mở ô bình luận ở ngữ cảnh đó.
5. Sử dụng thao tác **Create task / Add task** nếu được hiển thị trong vùng review; tùy giao diện, có thể thêm task trong phần bình luận hoặc khu vực **Tasks** của PR.
6. Nhập mô tả **hành động cụ thể** và **điều kiện hoàn thành**, rồi lưu.
7. Tìm task vừa tạo trong phần danh sách nhiệm vụ của PR để kiểm tra đã lưu đúng và còn trạng thái chưa giải quyết.

Nếu giao diện không hiển thị nút tạo task ở vị trí vừa nêu, hãy tìm chức năng quản lý nhiệm vụ trong PR theo phiên bản đang dùng. Không tự suy ra mọi comment đều có thể chuyển sang task, hay mọi người có quyền xem PR đều có quyền tạo/giải quyết task.

### 5.2. Từ danh sách Tasks của PR

Một số giao diện cho phép tạo task ở phần tổng quan hoặc danh sách nhiệm vụ của PR mà không cần gắn trực tiếp vào một dòng. Cách này phù hợp với vấn đề xuyên file: thiếu kiểm thử tích hợp, cần cập nhật tài liệu, chưa đánh giá chiến lược migration hoặc cần bổ sung kế hoạch rollback.

Khi tạo task không gắn dòng, **nêu rõ file, hàm, phạm vi và link commit/diff** trong nội dung để tránh tình trạng “chưa biết phải sửa chỗ nào”.

Ví dụ task tổng thể:

> **Bổ sung test cho luồng hoàn tiền không hợp lệ:** cần kiểm thử người dùng A gửi yêu cầu hoàn tiền giao dịch của B; xác nhận API từ chối và không tạo bản ghi refund. Đính kèm kết quả test trên commit cuối trước khi Resolve.

### 5.3. Viết task theo mẫu có thể kiểm chứng

Công thức gợi ý:

```text
[Hành động cần làm] + [Vị trí/điều kiện] + [Kết quả mong đợi] + [Bằng chứng kiểm tra]
```

Ví dụ:

| Task yếu | Task tốt hơn |
| --- | --- |
| “Sửa bảo mật.” | “Ở `refundService.authorize()`, dùng định danh từ phiên xác thực thay vì `userId` do client gửi; test truy cập chéo phải bị từ chối.” |
| “Thiếu test.” | “Thêm integration test gửi hai yêu cầu hoàn tiền cùng idempotency key; xác nhận không tạo hai khoản hoàn.” |
| “Tối ưu query.” | “Tránh N+1 khi tải danh sách 100 giao dịch; thêm benchmark/trace so sánh số truy vấn trước và sau.” |
| “Cập nhật docs.” | “Mô tả mã lỗi mới của API refund trong tài liệu API và ví dụ cho client; xác nhận nhóm tích hợp nhận được thay đổi.” |
| “Xem pipeline.” | “Xác minh job kiểm thử bảo mật chạy trên SHA cuối của PR và kết quả đạt; cung cấp liên kết build trong thảo luận.” |

Một task tốt có thể dài hai đến ba câu nhưng không nên chứa **nhiều yêu cầu độc lập** không liên quan. Nếu có ba lỗi cần sửa ở ba file khác nhau, nên tạo ba nhiệm vụ để người xử lý và reviewer có thể xác nhận từng việc riêng biệt.

## 6. Tình huống minh họa: thiếu kiểm tra quyền hoàn tiền

Giả sử PR `PAY-142` thay đổi hàm xử lý hoàn tiền. Đây là đoạn mã TypeScript **rút gọn để minh họa rủi ro**, không phải API của Bitbucket:

```typescript
// Trước khi sửa: userId do client gửi không phải bằng chứng xác thực.
async function refund(request: RefundRequest) {
  const ownerId = request.body.userId;
  const payment = await payments.findById(request.body.paymentId);
  if (payment.ownerId !== ownerId) {
    throw new ForbiddenError();
  }
  return refunds.create(payment.id);
}
```

Một client có thể gửi `userId` của người khác. Reviewer không chỉ comment “không an toàn” mà tạo task:

```text
TASK — Xác minh chủ sở hữu bằng danh tính đã được xác thực

Vị trí: refund() trong payment/refund service của PR PAY-142.
Việc cần làm:
- Lấy actorId từ ngữ cảnh xác thực tin cậy phía server.
- So sánh actorId với ownerId của giao dịch trước khi tạo refund.
- Giữ nguyên nguyên tắc không tiết lộ dữ liệu giao dịch người khác.

Tiêu chí chấp nhận:
1. Người sở hữu có thể hoàn tiền khi thỏa điều kiện nghiệp vụ.
2. Người không sở hữu nhận phản hồi từ chối phù hợp.
3. Không phát sinh refund khi yêu cầu không được phép.
4. Unit/integration test cho các trường hợp trên đạt ở commit cuối của PR.
```

Tác giả có thể sửa theo hướng:

```typescript
// Ví dụ minh họa: request.auth được middleware đã xác minh cung cấp.
async function refund(request: AuthenticatedRefundRequest) {
  const actorId = request.auth.userId;
  const payment = await payments.findById(request.body.paymentId);
  if (!payment || payment.ownerId !== actorId) {
    throw new ForbiddenError();
  }
  return refunds.create(payment.id);
}
```

Đây là phác thảo, không phải bản vá hoàn chỉnh: ứng dụng thực tế vẫn cần xử lý trạng thái giao dịch, tính nguyên tử, idempotency, phân quyền theo vai trò và giao thức trả lỗi. Để Resolve task về chủ sở hữu, reviewer phải thấy **cách lấy danh tính đáng tin cậy** và **test chứng minh điều kiện đã đạt**, thay vì chỉ thấy đổi tên biến.

## 7. Xử lý task từ phía tác giả PR

Sau khi reviewer tạo nhiệm vụ, tác giả có trách nhiệm **đọc hiểu yêu cầu** và phản hồi có thể truy vết.

### 7.1. Xác định việc cần sửa

1. Mở PR và xem danh sách **Tasks** còn mở.
2. Đọc ngữ cảnh comment/diff và tiêu chí chấp nhận của từng task.
3. Nếu yêu cầu mơ hồ, hỏi reviewer trước khi sửa; ghi lại quyết định trong cùng luồng thảo luận.
4. Phân loại: cần sửa code, thêm test, bổ sung tài liệu, điều chỉnh cấu hình hay cần giải thích để đóng task hợp lệ.
5. Kiểm tra task có gắn với dòng bị thay đổi sau commit mới hay không; không bỏ qua vì chú thích bị đánh dấu *outdated*.

### 7.2. Sửa trên source branch, không đẩy thẳng vào nhánh đích

```bash
# Trong bản clone của repository, kiểm tra branch đang làm việc.
git status
git branch --show-current

# Ví dụ tên source branch của PR.
git switch feature/PAY-142-refund

# Sau khi sửa code/test, xem diff và kiểm tra lỗi khoảng trắng.
git diff
git diff --check

# Chỉ stage các file liên quan đến bản sửa.
git add src/refunds/refund-service.ts tests/refunds/refund-service.test.ts
git commit -m "Verify authenticated refund ownership and add tests"

# Với PR từ cùng repository: origin trỏ về kho chung.
# Với PR từ fork: origin thường trỏ về fork của người đóng góp.
git push origin feature/PAY-142-refund
```

Đây là tên file và branch minh họa; thay bằng giá trị thật và chạy bộ test/build của dự án. Trước khi push, xác nhận remote và branch của PR. Không dùng force push hoặc tài khoản admin để né branch restrictions chỉ nhằm làm task “xong”.

### 7.3. Cung cấp bằng chứng và đề nghị kiểm tra lại

Một phản hồi tốt:

> **Đã xử lý task kiểm tra quyền hoàn tiền:** commit `<sha>` lấy `actorId` từ ngữ cảnh xác thực server; bổ sung test người dùng không sở hữu giao dịch, khẳng định không tạo refund. Pipeline trên commit mới đã đạt. Nhờ reviewer kiểm tra lại tiêu chí 1–4 trước khi Resolve.

Tùy quy trình của nhóm, tác giả có thể được phép tự chuyển trạng thái task. Tuy vậy, với vấn đề bảo mật hoặc rủi ro cao, **nên để reviewer/người chịu trách nhiệm độc lập xác nhận**. Nếu nhóm cho tác giả Resolve, vẫn cần có bằng chứng để người rà soát kiểm tra và có thể mở lại yêu cầu nếu chưa đạt.

## 8. Xác nhận task hoàn tất từ phía reviewer

**Xác nhận hoàn tất** không chỉ là nhìn thấy câu “done” hay một commit mới. Reviewer cần đánh giá **bản sửa hiện hành**:

1. **Đọc phản hồi của tác giả:** xác định commit hoặc phần diff chứa bản sửa; xem task đang yêu cầu điều gì.
2. **So sánh code với tiêu chí:** kiểm tra logic, trường hợp biên, lỗi mới phát sinh và tương tác với file khác.
3. **Đọc test:** test phải mô phỏng đúng nguy cơ, có assertion phù hợp và thất bại nếu lỗi quay lại.
4. **Kiểm tra CI:** pipeline/build phải tương ứng với **commit mới nhất** hoặc revision được nhóm yêu cầu; trạng thái “success” của commit cũ không đủ.
5. **Kiểm tra tác động vận hành:** migration, logging, secret, webhook hoặc runner có bị ảnh hưởng không; cần bổ sung kiểm thử triển khai hoặc tài liệu không?
6. **Phản hồi trong task:** ghi ngắn gọn bằng chứng xác nhận; nếu chưa đạt, giữ task mở và chỉ rõ điều kiện còn thiếu.
7. **Resolve khi đạt:** dùng thao tác Resolve/Mark complete tương ứng trong giao diện, sau đó kiểm tra danh sách tasks cho thấy nhiệm vụ đã được giải quyết.

Nếu không tìm thấy nút Resolve, kiểm tra quyền và phiên bản giao diện; đừng coi việc không thể bấm nút là lý do xóa comment hoặc bỏ qua điều kiện merge.

### 8.1. Ma trận bằng chứng cho những loại task khác nhau

| Loại nhiệm vụ | Điều kiện nên kiểm tra trước khi Resolve |
| --- | --- |
| **Sửa logic nghiệp vụ** | Mã xử lý đúng trường hợp hợp lệ/không hợp lệ; test minh họa hành vi. |
| **Thiếu test** | Test đã được thêm, chạy trên commit liên quan và có assertion chặn hồi quy. |
| **Bảo mật/phân quyền** | Không tin dữ liệu chưa xác thực; có test âm tính, kiểm tra phạm vi truy cập và luồng lỗi. |
| **Hiệu năng** | Có bằng chứng đo lường phù hợp (truy vấn, latency, bộ nhớ), không chỉ khẳng định “nhanh hơn”. |
| **Tài liệu/API contract** | Có thay đổi tài liệu tương ứng, ví dụ request/response và người tiêu thụ API có thể hiểu. |
| **CI/CD** | Trạng thái pipeline trên revision phù hợp, cấu hình tránh lộ secret và không phá quy trình release. |
| **Migration/schema** | Có kế hoạch tương thích, rollback hoặc xác nhận an toàn với dữ liệu đang có. |

### 8.2. Nếu tác giả phản biện yêu cầu

Một task có thể được đóng vì **không còn áp dụng**, không nhất thiết vì đã có dòng mã mới. Ví dụ reviewer yêu cầu thêm retry nhưng nhóm thống nhất endpoint là thao tác không idempotent và retry tự động sẽ gây rủi ro. Khi đó cần:

- Thảo luận có lý do và bằng chứng, không chỉ viết “won't fix”.
- Ghi quyết định trong PR: bỏ yêu cầu, thay giải pháp khác hoặc chuyển thành công việc có owner/ticket riêng.
- Nếu vấn đề ảnh hưởng điều kiện an toàn trước merge, phải có người đủ thẩm quyền chấp thuận ngoại lệ.
- Resolve task theo quy trình sau khi quyết định được ghi lại; không “đóng cho sạch” mà thiếu đồng thuận.

Để tránh nhầm lẫn, nên nêu rõ **“đã sửa và kiểm chứng”** hay **“đã thống nhất không cần sửa trong PR này”** khi đóng task.

## 9. Sử dụng Tasks cùng branch restrictions và merge checks

Trong repository có branch `main` được bảo vệ, nhóm có thể cấu hình merge checks liên quan đến **nhiệm vụ PR chưa giải quyết**, approval và build. Tuy nhiên tính khả dụng cũng như việc check chỉ cảnh báo hay thực sự ngăn merge phải được kiểm tra theo gói Bitbucket Cloud và chính sách thực tế.

### 9.1. Cơ chế bảo vệ nên kết hợp

| Lớp bảo vệ | Câu hỏi được trả lời | Điều không thể thay thế |
| --- | --- | --- |
| **Review tasks** | Những công việc đã thống nhất phải xử lý chưa? | Không tự chứng minh chất lượng code và test. |
| **Reviewer approval** | Người có trách nhiệm đã xem và chấp thuận PR chưa? | Không tự đóng các task đang mở. |
| **Build/CI status** | Test và các bước tự động đã chạy thành công cho revision phù hợp chưa? | Không thay thế đánh giá bảo mật và nghiệp vụ của con người. |
| **Branch restrictions** | Ai được push/merge nhánh đích và bằng con đường nào? | Không tự xác minh task đã được giải quyết đúng. |
| **Merge checks** | Các điều kiện đã cấu hình để hợp nhất có đạt không? | Không bảo đảm mọi rủi ro ngoài phạm vi check đã được xem xét. |

Ví dụ cấu hình chính sách nhóm:

```text
Đối với PR vào main:
- Không push trực tiếp main bằng tài khoản phát triển thông thường.
- Mọi task được đánh dấu là bắt buộc phải có bằng chứng giải quyết.
- Có reviewer độc lập xem bản sửa cho vấn đề bảo mật.
- CI/test trên commit cuối đạt yêu cầu.
- Người có quyền merge kiểm tra tất cả trạng thái trước khi hợp nhất.
```

Đây là **quy ước đề xuất**, không phải cấu hình máy có thể chép vào Bitbucket. Cần điều chỉnh theo mức rủi ro và khả năng của gói/phiên bản; nếu merge check “no unresolved tasks” không được cưỡng chế trên hệ thống đang dùng, nhóm phải có bước rà soát thủ công hoặc kiểm soát tương đương.

### 9.2. Thao tác kiểm tra trước merge

1. Xem danh sách Tasks: còn mục chưa giải quyết không? Nếu có, lý do và người xử lý là ai?
2. Xem phần comment còn thảo luận vấn đề quan trọng nhưng **chưa được tạo task** không?
3. Xem trạng thái approval và các yêu cầu reviewer của PR.
4. Xem pipeline/build cho commit đúng với PR hiện tại; nếu PR từ fork, kiểm soát secret/runner khi chạy mã chưa tin cậy.
5. Xem cảnh báo xung đột merge hoặc branch đã lỗi thời.
6. Chỉ merge khi chính sách nhánh đích, quyền thao tác và bằng chứng đáp ứng yêu cầu.

Đặc biệt, **Resolve hết task không tự làm cho nút Merge hợp lệ**: vẫn có thể thiếu approval, thiếu quyền hoặc CI thất bại.

## 10. Task gắn với diff cũ và PR thay đổi liên tục

PR là một đối tượng sống: tác giả có thể push thêm commit, rebase hoặc chỉnh cấu trúc file khiến các comment tại dòng cụ thể chuyển sang trạng thái cũ. Cần đánh giá task theo **ý nghĩa** của yêu cầu, không chỉ theo địa chỉ dòng.

- **Dòng bị xóa nhưng lỗi vẫn có ở nơi khác:** giữ task mở và chỉ rõ vị trí mới; đừng Resolve vì dòng cũ đã biến mất.
- **Đã đổi thiết kế khiến yêu cầu không còn áp dụng:** reviewer kiểm tra giải pháp mới và giải thích lý do Resolve.
- **Task đã Resolve rồi phát sinh hồi quy:** mở lại nếu UI hỗ trợ; nếu không, tạo task mới có liên kết tới thảo luận cũ.
- **Sau commit mới, CI chưa chạy:** không dùng trạng thái xanh ở commit trước làm bằng chứng.
- **PR được chuyển hướng sang branch/repository khác:** kiểm tra source/destination, commit và phạm vi review; task cũ có thể không còn đủ bối cảnh.

Nếu cần dẫn chứng bền vững, gửi **permalink đến tệp/dòng tại commit SHA** thay vì chỉ viết “dòng 42 trên main”. Khi reviewer kiểm tra bản sửa, so sánh đúng SHA tạo ra PR hiện tại và bản sửa của task.

## 11. Quyền, trách nhiệm và bảo mật khi quản lý task

### 11.1. Phân vai rõ ràng

| Vai trò | Trách nhiệm với task | Không nên làm |
| --- | --- | --- |
| **Tác giả PR** | Đọc yêu cầu, sửa mã, thêm test, phản hồi bằng chứng. | Đánh dấu xong khi chưa có sửa đổi/đồng thuận cần thiết. |
| **Reviewer** | Xác định lỗi, tạo task, kiểm tra bản sửa, xác nhận tiêu chí. | Chuyển tất cả sở thích cá nhân thành điều kiện chặn merge. |
| **Maintainer/repository admin** | Thiết lập quy trình review, branch restrictions và merge checks trong quyền được cấp. | Cấp workspace admin chỉ để người dùng tạo/đóng task. |
| **Người phụ trách bảo mật/DevOps** | Rà soát các task liên quan credential, pipeline, runner, webhook và triển khai. | Đưa secret vào comment, task hoặc log chỉ để chứng minh sự cố. |
| **Người merge** | Kiểm tra quyền, trạng thái task, approval và các checks theo chính sách. | Coi việc nút Merge bật là chứng cứ đã kiểm tra mọi rủi ro. |

Không phải mọi hành động trong bảng là quyền hệ thống độc lập của Bitbucket. **Vai trò làm việc** và **quyền tài khoản** có thể khác nhau; cần kiểm tra thao tác thực tế của người được cấp quyền.

### 11.2. Task bảo mật phải chứa đủ ngữ cảnh nhưng không làm lộ dữ liệu

Khi thấy secret, token, SSH private key hoặc dữ liệu khách hàng trong PR:

1. Dừng việc chia sẻ chi tiết nhạy cảm ra comment/task công khai; chuyển sang kênh xử lý bảo mật đã được duyệt.
2. Tạo task an toàn như “Thu hồi credential xuất hiện trong thay đổi và thay bằng secret được quản lý; xác minh không còn sử dụng credential cũ”.
3. Phối hợp thu hồi/xoay vòng token, kiểm tra log và phạm vi ảnh hưởng.
4. Kiểm tra phương án làm sạch lịch sử nếu cần; **xóa secret ở commit mới không làm giá trị bí mật cũ hết hiệu lực**.
5. Không Resolve chỉ vì chuỗi secret không còn xuất hiện trong diff hiện tại; cần xác nhận credential đã được thu hồi theo chính sách.

Task dành cho hạ tầng CI nên yêu cầu kiểm tra job/runner trên môi trường phù hợp. Script của PR từ fork hoặc của người đóng góp chưa được tin cậy không nên được tự động cấp biến triển khai production khi kiểm thử bản sửa.

## 12. Các lỗi thường gặp và cách khắc phục

| Vấn đề | Nguyên nhân hay gặp | Cách xử lý |
| --- | --- | --- |
| Reviewer comment nhưng tác giả bỏ sót. | Nhận xét chưa được ghi thành task có hành động. | Tạo task rõ tiêu chí, theo dõi qua danh sách Tasks của PR. |
| Task chỉ ghi “fix this” nên bị sửa sai. | Thiếu vị trí, hành vi mong đợi và test chấp nhận. | Viết lại nội dung task cụ thể và thống nhất với tác giả. |
| Task đã được đánh dấu xong nhưng code chưa sửa. | Nhầm thay đổi trạng thái với xác minh kết quả. | Kiểm tra diff/commit/test; mở lại hoặc tạo task tiếp nếu chưa đạt. |
| Task cũ bị *outdated* sau push. | Vị trí diff đã thay đổi. | Đọc yêu cầu gốc, tìm vị trí mới và quyết định theo ý nghĩa task. |
| Reviewer thấy test xanh nhưng là commit cũ. | Pipeline không chạy hoặc thất bại cho bản sửa mới. | Xác minh SHA của build, chạy kiểm thử lại theo quy trình. |
| PR không merge được dù không còn task mở. | Còn merge checks khác, thiếu approval, conflict hoặc thiếu quyền. | Xem thông báo PR và xử lý đúng điều kiện. |
| PR merge được dù vẫn có task. | Merge check chưa bật hoặc không được cưỡng chế; chính sách lỏng. | Rà soát thiết lập thực tế, thêm bước kiểm tra thủ công hoặc kiểm soát được hỗ trợ. |
| Một task chứa quá nhiều thay đổi. | Nhiều vấn đề độc lập gộp thành một. | Tách thành các task có tiêu chí riêng. |
| Tác giả đã sửa nhưng reviewer không biết. | Không phản hồi trong task, không trỏ tới commit. | Bình luận link commit/bằng chứng và đề nghị re-review. |
| Reviewer muốn Resolve nhưng không có nút. | Khác phiên bản/UI hoặc không đủ quyền. | Kiểm tra quyền và chức năng trong giao diện; nhờ người có thẩm quyền theo quy trình. |
| Comment vô tình lộ thông tin mật. | Đưa log chứa token, dữ liệu khách hàng vào PR. | Dừng chia sẻ, xử lý sự cố và dùng mô tả đã loại bỏ bí mật. |

## 13. Bài tập thực hành: review PR PAY-142

### 13.1. Bối cảnh

Repository minh họa `acme-engineering/payments-api` có PR từ branch `feature/PAY-142-refund` vào `main`. PR bổ sung API hoàn tiền nhưng thiếu test âm tính và đang sử dụng `userId` từ client thay vì identity được xác thực.

**Người tham gia:** An là tác giả PR, Bình là reviewer backend, Cường là reviewer bảo mật; người phụ trách repository quản lý nhánh và merge checks.

### 13.2. Các bước thực hiện trong môi trường thử nghiệm

1. **Mở PR:** Bình xem tiêu đề, mô tả, commit, diff và Pipelines, xác nhận đúng source/destination.
2. **Tạo task bảo mật:** Bình chọn vùng mã sử dụng `userId` từ request, viết nhiệm vụ chuyển sang danh tính xác thực phía server với tiêu chí xử lý người không sở hữu.
3. **Tạo task kiểm thử:** Cường tạo nhiệm vụ bổ sung integration test cho người dùng A yêu cầu hoàn tiền giao dịch của B, khẳng định không tạo refund.
4. **Tác giả sửa:** An cập nhật source branch, push commit và phản hồi bằng SHA cùng kết quả test cho từng task.
5. **Review lại:** Bình so sánh nguồn danh tính, kiểm tra rủi ro lộ dữ liệu; Cường đọc test âm tính và kiểm tra build đúng commit cuối.
6. **Xác nhận:** Nếu đạt, hai task được Resolve theo quy trình; nếu chưa, giữ mở và ghi điều kiện còn thiếu.
7. **Kiểm tra trước merge:** Xem Tasks, approval, CI, branch restrictions và merge checks; nhờ người có quyền merge thực hiện khi mọi điều kiện thật sự đạt.
8. **Theo dõi sau merge:** Ghi nhận PR/ticket và giám sát luồng refund theo quy trình release; nếu phát sinh lỗi hồi quy, tạo công việc mới thay vì coi task cũ là bảo đảm mã luôn đúng.

### 13.3. Đánh giá kết quả

| Tiêu chí | Kết quả mong đợi |
| --- | --- |
| Tạo task | Có hai task cụ thể, không trùng nhau, mỗi task có điều kiện đạt. |
| Truy vết | Mỗi task gắn file/đoạn mã hoặc ngữ cảnh PR phù hợp. |
| Phản hồi | Tác giả cung cấp commit và kết quả test tương ứng. |
| Xác nhận | Reviewer kiểm tra mã/test trên revision mới, không chỉ tin lời “done”. |
| Trạng thái | Task đạt yêu cầu được đánh dấu đã giải quyết; task chưa đạt vẫn mở. |
| Quy trình merge | Approval, CI và merge checks được xét độc lập với trạng thái task. |
| Bảo mật | Không lộ secret hay bỏ qua kiểm tra trên mã chưa tin cậy. |

## 14. Checklist dành cho nhóm review

**Khi tạo task**

- [ ] Đã xác nhận đúng PR, nhánh nguồn/đích và commit đang xem.
- [ ] Vấn đề thật sự cần hành động; không chỉ là ý kiến tùy chọn.
- [ ] Mô tả chỉ rõ vị trí hoặc ngữ cảnh cần xử lý.
- [ ] Có kết quả mong đợi và tiêu chí kiểm chứng.
- [ ] Có thể xác định người/phía chịu trách nhiệm và mức ưu tiên theo quy trình nhóm.
- [ ] Không đưa thông tin bí mật hoặc dữ liệu khách hàng vào task.

**Khi tác giả xử lý**

- [ ] Đã đọc toàn bộ danh sách task còn mở.
- [ ] Đã hỏi lại nếu yêu cầu mơ hồ.
- [ ] Đã sửa code/test/tài liệu trên đúng source branch.
- [ ] Đã đẩy commit và phản hồi bằng bằng chứng.
- [ ] Không đánh dấu xong sớm khi chưa có kiểm tra hoặc thỏa thuận.

**Khi reviewer xác nhận**

- [ ] Đã kiểm tra diff/commit mới nhất và tiêu chí task.
- [ ] Test có assertion phù hợp và chạy trên revision được yêu cầu.
- [ ] Những điều kiện bảo mật và vận hành liên quan đã được xem xét.
- [ ] Đã ghi lý do khi Resolve theo hướng “không cần sửa”.
- [ ] Task đã được Resolve hoặc giữ mở với hướng dẫn rõ ràng.
- [ ] Sau đó vẫn kiểm tra approval, CI, quyền merge và merge checks.

## 15. Ghi nhớ

**Review task** biến nhận xét có tính hành động thành công việc có trạng thái theo dõi trong PR. Một nhiệm vụ hữu ích phải nêu **vấn đề, vị trí, việc cần làm và bằng chứng hoàn tất**. Tác giả sửa mã và cung cấp commit/test; người rà soát kiểm chứng bản sửa rồi mới xác nhận task đã giải quyết. **Resolve task không phải approval, không tự chạy kiểm thử và không tự cho phép merge.** Kết hợp task với branch restrictions, reviewer approval, Bitbucket Pipelines và merge checks theo khả năng của môi trường giúp nhóm giảm bỏ sót lỗi mà vẫn giữ được quy trình cộng tác minh bạch, an toàn và có thể truy vết.
