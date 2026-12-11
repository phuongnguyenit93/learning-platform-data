# Giới hạn số lần chạy lại, khoảng chờ và backoff

Retry là việc thực hiện lại một thao tác hoặc test sau khi lần chạy trước thất bại. Retry có thể giúp vượt qua lỗi tạm thời như kết nối bị ngắt trong chốc lát, dịch vụ phụ thuộc quá tải hoặc tài nguyên chưa sẵn sàng. Nhưng nếu retry không có giới hạn, nhiều worker có thể cùng gửi lại yêu cầu, làm hệ thống đang chậm càng quá tải. Nếu retry sai loại lỗi, nhóm chỉ trì hoãn việc phát hiện defect. Vì vậy, một chính sách retry cần xác định lỗi nào được thử lại, thử tối đa bao nhiêu lần, chờ bao lâu giữa các lần và dừng khi nào.

Trong vận hành kiểm thử, retry phải phục vụ khả năng phục hồi và chẩn đoán. Mỗi lần thử cần có kết quả riêng, có giới hạn thời gian và nằm trong deadline chung của test hoặc job. Khi một test chỉ xanh sau retry, lần thất bại đầu tiên vẫn là tín hiệu cần theo dõi; không được xóa dấu vết để biến một test không ổn định thành kết quả xanh hoàn toàn.

## 1. Phân biệt lần thử, lần chạy lại và retry của test

Một *attempt* là một lần thực hiện thao tác. Lần đầu là attempt đầu tiên; các lần sau do chính sách retry kích hoạt được gọi là retry. Khi cấu hình `maxAttempts = 3`, thông thường có nghĩa là tối đa ba lần thực hiện tổng cộng: một lần đầu và hai lần chạy lại. Một số công cụ cấu hình bằng `retries = 2`, tức hai lần chạy lại sau lần đầu. Cần ghi rõ cách đếm để tránh cấu hình khác nhau giữa runner và tài liệu vận hành.

Không phải mọi retry đều có cùng phạm vi:

| Phạm vi | Ví dụ | Rủi ro khi chạy lại |
|---|---|---|
| Một request hoặc thao tác | Gửi request đọc dữ liệu, chờ tải tài nguyên | Tạo tải thêm lên dịch vụ hoặc lặp lại thao tác có tác dụng phụ |
| Một bước trong test | Chờ một điều kiện UI hoặc lấy lại trạng thái | Có thể che lỗi đồng bộ hoặc làm test đi tiếp với trạng thái không rõ |
| Toàn bộ test case | Chạy lại quy trình tạo và cập nhật hồ sơ | Có thể tạo dữ liệu trùng hoặc để lại tác dụng phụ từ lần trước |
| Toàn bộ job/suite | Khởi chạy lại job kiểm thử sau lỗi runner | Tốn nhiều thời gian và có thể lặp lại tất cả thao tác ngoài test |

Hãy chọn phạm vi nhỏ nhất có thể phục hồi an toàn. Nếu một request đọc thất bại tạm thời, retry request đó thường rẻ hơn chạy lại cả test. Nếu lỗi do trạng thái test đã hỏng hoặc fixture không còn tin cậy, chạy lại riêng request không giải quyết được nguyên nhân. Retry toàn bộ test chỉ phù hợp khi test có thể bắt đầu từ trạng thái sạch hoặc có cơ chế chống tác dụng phụ trùng lặp.

## 2. Phân loại lỗi trước khi retry

Retry chỉ có ích khi lỗi có khả năng biến mất nếu thử lại. Trước khi viết chính sách, phân loại lỗi theo nguyên nhân và khả năng phục hồi.

| Loại lỗi | Quyết định thường dùng | Lý do |
|---|---|---|
| Kết nối bị reset, DNS tạm thời, socket đóng bất ngờ | Có thể retry có giới hạn | Lỗi có thể do gián đoạn ngắn; cần xác minh thao tác an toàn |
| Timeout khi gọi dịch vụ phụ thuộc | Có thể retry nếu còn deadline và thao tác an toàn | Dịch vụ có thể phục hồi, nhưng request đầu có thể đã được xử lý |
| HTTP 429 hoặc 503 | Có thể retry theo `Retry-After` và ngân sách | Máy chủ đang giới hạn tải hoặc tạm thời không sẵn sàng |
| Một số HTTP 5xx | Có thể retry tùy hợp đồng dịch vụ | Lỗi máy chủ có thể tạm thời; không phải mọi 5xx đều tự động phục hồi |
| HTTP 400, 401, 403, 404 hoặc lỗi validation | Thường không retry | Gửi lại cùng yêu cầu thường không thay đổi dữ liệu đầu vào hoặc quyền |
| Assertion sai hoặc defect giao diện | Không retry để che lỗi | Kết quả sai là vấn đề cần sửa, không phải gián đoạn tạm thời |
| Selector không tồn tại, cấu hình sai, thiếu fixture | Không retry | Lỗi test hoặc môi trường cần được xử lý trực tiếp |
| Lỗi hủy chủ động (cancellation) | Không retry mặc định | Caller đã yêu cầu dừng; retry có thể vi phạm deadline hoặc ý định hủy |

Đây là hướng dẫn chung, không phải bảng ánh xạ tuyệt đối. Ví dụ, 404 có thể là kết quả nhất thời trong một hệ thống eventual consistency nếu tài liệu API quy định tài nguyên vừa tạo sẽ xuất hiện sau một khoảng trễ. Ngược lại, một số lỗi 5xx có thể là lỗi logic cố định và không nên retry. Chính sách phải dựa trên hợp đồng của dịch vụ, loại thao tác và bằng chứng quan sát được.

Với test UI, phân biệt lỗi của sản phẩm với lỗi của môi trường test. Một phần tử chưa hiển thị do request đang tải có thể cần chờ theo điều kiện. Một nút không xuất hiện vì regression giao diện không nên được thử lại nhiều lần cho đến khi tình cờ xanh. Retry không thay thế assertion rõ ràng và điều kiện chờ đúng.

## 3. Chọn số lần thử tối đa

Giới hạn số lần thử cần đủ để vượt qua gián đoạn ngắn, nhưng không quá lớn đến mức làm tăng tải hoặc kéo dài thời gian phát hiện lỗi. Không có một con số phù hợp cho mọi loại test và mọi dịch vụ.

Khi chọn `maxAttempts` hoặc `retries`, hãy cân nhắc:

- **Tần suất và thời lượng lỗi tạm thời:** gián đoạn thường kéo dài bao lâu và có thể phục hồi trong khoảng nào.
- **Chi phí mỗi lần thử:** request, khởi động browser, tạo fixture hoặc chạy lại workflow mất bao nhiêu thời gian và tài nguyên.
- **Tính an toàn:** thao tác có idempotent không, có thể tạo bản ghi hoặc gửi thông báo trùng không.
- **Deadline còn lại:** số lần thử và thời gian chờ có thể hoàn tất trước khi test hoặc job hết giờ không.
- **Mức tải:** bao nhiêu worker có thể cùng retry và ảnh hưởng lên dịch vụ phụ thuộc.
- **Mức độ quan trọng của lỗi:** test phát hành trọng yếu có thể cần ghi nhận và dừng ngay khi thất bại đầu tiên thay vì retry.

Ví dụ, một request đọc có thể được cấu hình tối đa ba attempt. Một test UI tạo giao dịch có thể chỉ chạy một lần để tránh tạo giao dịch lặp, trừ khi fixture và thao tác đã được thiết kế để tái lập an toàn. Một tác vụ xử lý lâu có thể cần polling theo trạng thái thay vì gửi lại lệnh tạo tác vụ.

Hãy ghi rõ số lần thử bao gồm lần đầu hay chỉ số lần chạy lại. Ví dụ:

```text
maxAttempts = 3  -> tối đa 3 lần thực hiện tổng cộng
retries = 2      -> 1 lần đầu + tối đa 2 lần chạy lại
```

Đặt giới hạn trên cả số lần thử và tổng thời gian. Một thao tác có ba attempt nhưng mỗi attempt được phép chạy vô hạn vẫn có thể treo vô hạn. Mỗi attempt cần timeout riêng; toàn bộ retry cần `maxElapsedTime` hoặc deadline bao ngoài.

## 4. Chọn khoảng chờ giữa các lần thử

Khoảng chờ là thời gian từ khi một attempt thất bại đến khi attempt tiếp theo bắt đầu. Không nên lập tức gửi lại mọi request, vì nhiều worker có thể cùng phản ứng với một sự cố và tạo thành đợt tải mới.

Có ba cách cơ bản:

| Chiến lược | Cách tính | Khi phù hợp | Hạn chế |
|---|---|---|---|
| Cố định (fixed delay) | Luôn chờ cùng một khoảng, ví dụ 500 ms | Tác vụ nhẹ, môi trường ít cạnh tranh | Nhiều worker có thể đồng bộ retry cùng lúc |
| Tăng dần tuyến tính | Mỗi lần tăng thêm một lượng, ví dụ 500, 1.000, 1.500 ms | Khi muốn tăng thời gian chờ từ từ | Tăng tải chậm hơn nhưng vẫn có thể đồng bộ |
| Lũy thừa (exponential backoff) | Nhân khoảng chờ theo hệ số, thường là 2 | Dịch vụ quá tải hoặc lỗi có thể cần thời gian phục hồi | Có thể tăng rất nhanh nếu không đặt trần |

Ví dụ exponential backoff với `baseDelay = 500 ms` và hệ số 2:

| Lần chạy lại | Khoảng chờ trước lần đó |
|---|---:|
| Retry 1 | 500 ms |
| Retry 2 | 1.000 ms |
| Retry 3 | 2.000 ms |
| Retry 4 | 4.000 ms |

Đặt `maxDelay` để giới hạn khoảng chờ lớn nhất. Nếu không có trần, phép nhân lũy thừa có thể tạo thời gian chờ quá dài, làm worker bị giữ mà không có khả năng hoàn tất trước deadline.

## 5. Thêm jitter để tránh nhiều worker retry cùng lúc

Exponential backoff đơn thuần vẫn có thể khiến nhiều worker cùng thất bại tại một thời điểm rồi cùng chờ 500 ms, 1 giây và 2 giây. Khi tất cả retry đồng bộ, tải lên dịch vụ vẫn tăng theo từng đợt. *Jitter* thêm độ ngẫu nhiên vào khoảng chờ để phân tán các lần thử.

Một số biến thể thường gặp:

- **Full jitter:** chọn ngẫu nhiên từ 0 đến giới hạn backoff hiện tại. Dễ triển khai và phân tán mạnh.
- **Equal jitter:** chờ ít nhất một nửa giới hạn, phần còn lại chọn ngẫu nhiên. Hạn chế việc có khoảng chờ quá ngắn.
- **Decorrelated jitter:** khoảng chờ tiếp theo phụ thuộc khoảng chờ trước đó và được giới hạn bởi trần. Có thể giảm đồng bộ khi retry kéo dài.

Ví dụ full jitter:

```ts
type BackoffPolicy = {
  baseDelayMs: number;
  maxDelayMs: number;
};

function fullJitterDelay(
  retryNumber: number,
  policy: BackoffPolicy,
  random: () => number = Math.random,
): number {
  if (!Number.isInteger(retryNumber) || retryNumber < 1) {
    throw new Error('retryNumber must start at 1');
  }

  const ceiling = Math.min(
    policy.maxDelayMs,
    policy.baseDelayMs * 2 ** (retryNumber - 1),
  );
  return Math.floor(random() * (ceiling + 1));
}

const policy = { baseDelayMs: 500, maxDelayMs: 8_000 };
const delay = fullJitterDelay(3, policy);
console.log(`Wait ${delay} ms before retry 3`);
```

Hàm trên chỉ tính khoảng chờ; nó chưa thực hiện retry, timeout hay cancellation. Trong test cần tái lập, truyền một hàm `random` có seed thay vì dựa vào `Math.random()` toàn cục. Trong môi trường production, nguồn ngẫu nhiên nên phân tán đủ để tránh đồng bộ giữa worker.

Jitter không có nghĩa là chờ ngẫu nhiên vô hạn. Khoảng chờ vẫn phải nằm trong `maxDelay`, `maxElapsedTime` và deadline của tầng cha. Nếu server trả chỉ dẫn thời gian chờ, hãy xem xét `Retry-After` trước khi áp dụng jitter theo chính sách của dịch vụ.

## 6. Tôn trọng Retry-After và tín hiệu từ dịch vụ

Một số API trả header `Retry-After` trong response như 429 Too Many Requests hoặc 503 Service Unavailable. Giá trị có thể biểu diễn số giây cần chờ hoặc một thời điểm HTTP-date. Client nên đọc và xử lý theo hợp đồng API, tránh gửi lại sớm hơn chỉ dẫn của máy chủ.

Khi nhận `Retry-After`:

1. Xác định header có hợp lệ và đúng định dạng hay không.
2. Chuyển giá trị thành khoảng chờ không âm.
3. So sánh với thời gian còn lại của deadline và giới hạn chính sách.
4. Nếu thời gian chờ vượt quá deadline, dừng và trả lỗi phù hợp thay vì bắt đầu retry không thể hoàn tất.
5. Ghi nhận status code, giá trị header và quyết định của client để truy vết.

Không nên tùy tiện rút ngắn thời gian máy chủ yêu cầu chỉ để giữ retry trong một vòng lặp ngắn. Nếu khoảng chờ được chỉ dẫn dài hơn ngân sách của caller, hãy trả lỗi để tầng điều phối quyết định hoãn tác vụ hoặc đưa vào hàng đợi khác. Với HTTP-date, đồng hồ hệ thống sai lệch có thể ảnh hưởng phép tính; cần tính thời gian cẩn thận và giới hạn khoảng chờ hợp lý theo hợp đồng.

## 7. Tính tổng thời gian và deadline của retry

Số attempt và khoảng chờ cộng lại tạo thành tổng thời gian retry. Giả sử có ba attempt, timeout mỗi attempt là 4 giây và khoảng chờ là 500 ms rồi 1 giây. Trường hợp xấu nhất có thể tiêu thụ gần 13,5 giây, chưa tính setup, teardown và thời gian ghi báo cáo.

Có thể ước tính ngân sách như sau:

\[
T_{total} \leq \sum_{i=1}^{N} T_{attempt,i} + \sum_{i=1}^{N-1} T_{wait,i} + T_{overhead}
\]

Trong đó:

- (N) là tổng số attempt tối đa, gồm lần đầu.
- (T_{attempt,i}) là thời gian tối đa dành cho attempt thứ (i).
- (T_{wait,i}) là khoảng chờ trước attempt kế tiếp.
- (T_{overhead}) gồm setup, xử lý lỗi, cleanup và ghi nhận kết quả.

Deadline bao ngoài phải lớn hơn ngân sách retry dự kiến và còn chỗ cho teardown. Khi deadline là thời điểm tuyệt đối, mỗi lần thử nên dùng thời gian còn lại thay vì khởi động lại toàn bộ timeout từ đầu. Ví dụ, nếu test chỉ còn 2 giây thì không nên bắt đầu request có timeout 5 giây.

Một chính sách retry nên dừng khi xảy ra một trong các điều kiện: đã đạt `maxAttempts`, lỗi không thuộc nhóm retryable, thời gian còn lại không đủ cho một attempt nữa, caller đã hủy, hoặc dịch vụ yêu cầu không gửi thêm request. Dừng sớm là hành vi đúng khi không còn cơ hội hoàn tất an toàn.

## 8. Bảo đảm tính idempotent trước khi retry

Idempotency là thuộc tính mà việc thực hiện cùng một yêu cầu nhiều lần tạo ra hiệu ứng nghiệp vụ tương đương với việc thực hiện một lần. Các thao tác đọc thường có thể retry dễ hơn thao tác ghi, nhưng cần xem xét cache, quota và tác dụng phụ phía server. Các thao tác tạo đơn hàng, chuyển tiền, gửi email hoặc phát hành lệnh thường cần bảo vệ chống trùng lặp.

Ví dụ, client gửi yêu cầu tạo đơn hàng. Server đã tạo đơn nhưng response bị mất trên đường về. Client thấy timeout và gửi lại. Nếu server không có cơ chế idempotency, hai đơn hàng có thể được tạo. Một cách phổ biến là gửi `Idempotency-Key` duy nhất cho một ý định nghiệp vụ; server lưu kết quả gắn với key đó và trả lại kết quả tương ứng khi nhận yêu cầu lặp. Cần tuân theo cách triển khai cụ thể của API, vì không phải mọi server đều hỗ trợ header này.

Với test suite, tạo dữ liệu theo run ID và test ID, dùng fixture riêng, dọn dẹp bằng teardown và kiểm tra trạng thái sau timeout trước khi gửi lại thao tác ghi. Không giả định rằng client hủy request đồng nghĩa server chưa xử lý request.

## 9. Tránh retry storm và khuếch đại tải

Retry có thể làm tình trạng quá tải nghiêm trọng hơn. Khi một dịch vụ phụ thuộc chậm, nhiều test cùng retry làm số request tăng nhanh. Nếu mỗi tầng đều retry, số lần gọi có thể nhân lên. Ví dụ, client retry ba lần, service trung gian retry ba lần và thư viện HTTP retry ba lần có thể tạo tới 27 lần gọi cho một thao tác ban đầu.

Để tránh khuếch đại:

- Chỉ một tầng sở hữu chính sách retry cho một thao tác, trừ khi có lý do rõ ràng để phân tầng.
- Đặt giới hạn attempt và tổng thời gian ở tất cả tầng có retry.
- Dùng exponential backoff với jitter cho dịch vụ chịu tải chung.
- Giới hạn concurrency và số request đồng thời theo dịch vụ hoặc endpoint.
- Tôn trọng 429, 503 và `Retry-After` theo hợp đồng.
- Dùng circuit breaker hoặc cơ chế ngắt luồng khi dịch vụ liên tục lỗi, nếu kiến trúc hỗ trợ.
- Theo dõi tỷ lệ retry, tỷ lệ thành công sau retry và tổng request phát sinh.

Trong CI, nếu nhiều worker cùng kiểm thử một môi trường dùng chung, hãy giới hạn số worker và không cho tất cả job retry cùng một dịch vụ với nhịp cố định. Nếu dịch vụ đang bảo trì hoặc ngừng hoạt động, retry hàng loạt không giúp kiểm thử có ý nghĩa; cần đánh dấu môi trường không sẵn sàng và dừng theo chính sách.

## 10. Phân biệt retry request với retry toàn bộ test

Retry request và retry test có mục tiêu khác nhau. Request retry phục hồi một thao tác có thể thực hiện lại an toàn. Test retry chạy lại toàn bộ kịch bản và có thể tạo lại trạng thái từ đầu. Không nên dùng retry test để che một request flaky mà không lưu nguyên nhân ban đầu.

Với Playwright Test, có thể cấu hình số lần retry cho test run:

```ts
import { defineConfig } from '@playwright/test';

export default defineConfig({
  retries: process.env.CI ? 1 : 0,
  reporter: [['list'], ['html', { open: 'never' }]],
});
```

Trong ví dụ, `retries: 1` có nghĩa test có thể chạy lại một lần sau attempt đầu nếu thất bại. Kết quả của test thành công sau retry cần được báo cáo là flaky hoặc trạng thái tương ứng của runner, không được xem như chưa từng thất bại. Cần đọc báo cáo từng attempt và điều tra test không ổn định.

Chỉ bật retry toàn test khi dữ liệu có thể được chuẩn bị lại, tài nguyên được cô lập và tác dụng phụ có thể kiểm soát. Với test tạo giao dịch, gửi thông báo hoặc thay đổi trạng thái dùng chung, hãy cân nhắc giữ retry ở mức 0 và sửa nguyên nhân trước khi tăng.

## 11. Theo dõi và điều chỉnh chính sách retry

Một chính sách tốt cần được đánh giá bằng dữ liệu. Theo dõi ít nhất:

- Tổng số attempt và số retry theo test, endpoint, môi trường và browser.
- Tỷ lệ thành công ngay lần đầu so với thành công sau retry.
- Tỷ lệ lỗi vẫn thất bại sau khi hết số lần thử.
- Phân bố thời gian chờ, thời gian từng attempt và tổng thời gian retry.
- Số request phát sinh thêm và mức tải lên dịch vụ phụ thuộc.
- Số test bị đánh dấu flaky, số lần timeout và thời gian xử lý defect.

Nếu tỷ lệ thành công sau retry tăng, đó có thể là dấu hiệu môi trường có lỗi tạm thời thường xuyên. Không nên chỉ tăng số lần retry để cải thiện tỷ lệ xanh. Hãy tìm endpoint, browser, worker hoặc giai đoạn pipeline có tỷ lệ lỗi cao, sau đó xử lý nguyên nhân. Nếu retry hiếm khi thành công, rút ngắn số lần thử có thể giúp phát hiện lỗi nhanh hơn và giảm tải.

Mỗi thay đổi chính sách cần ghi lý do, người chịu trách nhiệm, phạm vi áp dụng và ngày xem xét lại. Đối với seed hoặc jitter trong test, ghi lại giá trị để tái hiện chính xác lịch chờ. Trong production, jitter có thể dùng nguồn ngẫu nhiên phân tán; trong kiểm thử xác định, nên tiêm nguồn random có seed để kết quả có thể lặp lại.

## 12. Mẫu chính sách và checklist

Một chính sách mẫu cho request đọc trong môi trường test có thể được ghi như sau. Đây là điểm khởi đầu để nhóm điều chỉnh theo dữ liệu thực tế:

```yaml
retryPolicy:
  maxAttempts: 3        # Bao gồm lần đầu
  baseDelayMs: 500
  maxDelayMs: 4000
  backoff: exponential
  jitter: full
  maxElapsedMs: 12000
  retryable:
    - connection-reset
    - temporary-network-error
    - http-429
    - http-503
  respectRetryAfter: true
  retryWrites: false
```

Trước khi áp dụng, xác nhận thư viện hoặc runner có hỗ trợ các trường này hay không; đây là cấu trúc minh họa để mô tả chính sách, không phải cấu hình chung có thể dán vào mọi công cụ.

- [ ] Đã xác định lỗi nào được retry và lỗi nào phải dừng ngay.
- [ ] Đã làm rõ `maxAttempts` có bao gồm lần đầu hay không.
- [ ] Có timeout cho từng attempt và giới hạn tổng thời gian retry.
- [ ] Có khoảng chờ, backoff, trần `maxDelay` và jitter phù hợp.
- [ ] Đã xử lý `Retry-After` nếu API cung cấp.
- [ ] Đã xác minh thao tác an toàn để chạy lại hoặc có idempotency key.
- [ ] Không retry cancellation, assertion sai hoặc lỗi cấu hình theo mặc định.
- [ ] Đã giới hạn retry ở một tầng có trách nhiệm rõ ràng.
- [ ] Đã ghi kết quả từng attempt, khoảng chờ và nguyên nhân retry.
- [ ] Test xanh sau retry vẫn được theo dõi như tín hiệu flaky.
- [ ] Đã đo tỷ lệ retry và tác động lên thời gian pipeline, tải dịch vụ.

Giới hạn số lần thử, khoảng chờ và backoff giúp hệ thống phục hồi có kiểm soát khi gặp lỗi tạm thời. Khi chính sách tôn trọng deadline, phân biệt lỗi có thể phục hồi, bảo vệ thao tác ghi và lưu kết quả từng attempt, retry trở thành một phần đáng tin cậy của vận hành kiểm thử thay vì cơ chế che giấu defect.
