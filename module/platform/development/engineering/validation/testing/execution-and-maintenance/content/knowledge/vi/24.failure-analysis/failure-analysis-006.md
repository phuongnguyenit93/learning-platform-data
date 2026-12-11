# Điều tra thứ tự thực thi, race condition và trạng thái dùng chung

Một test có thể chạy xanh khi thực hiện riêng nhưng thất bại khi chạy trong suite. Test khác có thể chỉ lỗi khi chạy song song, khi một worker hoàn tất chậm hoặc khi một lần chạy trước để lại dữ liệu. Những lỗi này thường xuất phát từ giả định ngầm về thứ tự thực thi, thời điểm một thao tác hoàn tất hoặc trạng thái được nhiều test cùng sử dụng.

Điều tra đúng cần phân biệt ba vấn đề liên quan nhưng khác nhau: **phụ thuộc thứ tự** xảy ra khi test dựa vào kết quả hoặc trạng thái do test khác tạo ra; **race condition** xảy ra khi kết quả phụ thuộc vào cách các thao tác đồng thời xen kẽ; **trạng thái dùng chung** là tài nguyên hoặc dữ liệu được nhiều test, worker hay tiến trình truy cập. Một trạng thái dùng chung không tự động là lỗi, nhưng nếu không được cô lập hoặc đồng bộ đúng cách, nó dễ tạo ra phụ thuộc thứ tự và race condition.

## 1. Nhận diện các dấu hiệu

Những biểu hiện dưới đây là tín hiệu cần điều tra thứ tự và trạng thái, dù chưa đủ để kết luận nguyên nhân:

- Test chạy riêng thì pass, chạy trong toàn suite thì fail.
- Kết quả thay đổi khi đảo thứ tự test hoặc dùng seed randomization khác.
- Test chỉ lỗi khi bật nhiều worker hoặc khi CI tải cao.
- Test fail không ổn định; retry lại cùng mã nguồn đôi khi pass.
- Một test chỉ hoạt động sau khi test khác tạo tài khoản, cấu hình, cache hoặc dữ liệu.
- Test bị ảnh hưởng bởi một test khác đang cleanup, reset database hoặc xóa tệp.
- Lỗi tập trung ở một worker, shard, browser context hoặc môi trường dùng chung.
- Kết quả thay đổi theo thời gian chờ, độ trễ mạng hoặc thời điểm tác vụ nền hoàn tất.

Hãy ghi lại điều kiện của lần chạy: commit, lệnh chạy, test ID, run ID, seed, thứ tự thực tế, số worker, shard, retry, môi trường, dữ liệu ban đầu và thời điểm. Nếu thiếu các dữ kiện này, một lần chạy lại có thể không còn cùng điều kiện với lần lỗi đầu tiên.

## 2. Phân biệt phụ thuộc thứ tự, race condition và shared state

| Hiện tượng | Bản chất | Ví dụ |
|---|---|---|
| Phụ thuộc thứ tự | Test cần trạng thái được test khác chuẩn bị trước | `edit-profile` chỉ pass sau `create-user` |
| Race condition | Nhiều thao tác cạnh tranh và kết quả phụ thuộc lịch thực thi | Hai test cùng đọc số lượng tồn kho rồi cùng đặt chỗ cuối cùng |
| Trạng thái dùng chung | Nhiều test truy cập cùng dữ liệu hoặc tài nguyên | Cùng sửa một user, cùng dùng một thư mục tạm hoặc biến global |
| Race trong cleanup | Một test xóa tài nguyên khi test khác vẫn đang dùng | Teardown của test A xóa bucket mà test B đang đọc |
| Rò rỉ trạng thái giữa test | Trạng thái không được khôi phục sau khi test kết thúc | Mock, fake timer hoặc local storage còn tồn tại |

Một shared resource có thể được dùng an toàn nếu có quy tắc đồng bộ và quyền sở hữu rõ ràng. Ví dụ, nhiều test có thể đọc cùng một fixture bất biến. Rủi ro xuất hiện khi có thao tác ghi, xóa, reset hoặc thay đổi cấu hình mà các test không phối hợp với nhau.

## 3. Hiểu phụ thuộc thứ tự bằng quan hệ trước-sau

Một test độc lập phải tự chuẩn bị điều kiện đầu vào cần thiết. Nếu test B chỉ pass sau test A, giữa hai test đang tồn tại một quan hệ trước-sau không được khai báo. Có thể test A tạo bản ghi, thiết lập quyền, đăng nhập, làm nóng cache hoặc cập nhật cấu hình mà test B ngầm dựa vào.

Ví dụ:

```text
Thứ tự hiện tại:
  Test A: tạo user test@example.invalid
  Test B: tìm user test@example.invalid rồi sửa hồ sơ
  Test C: xóa user test@example.invalid

Thứ tự khác:
  Test C: xóa user (chưa tồn tại)
  Test B: tìm user (không tìm thấy) -> fail
  Test A: tạo user
```

Vấn đề nằm ở việc test B không sở hữu dữ liệu đầu vào của nó. Cách sửa thường là để B tạo user fixture riêng, dùng ID duy nhất và cleanup dữ liệu đó sau test. Nếu mục tiêu thực sự là kiểm tra luồng tạo rồi sửa hồ sơ, hãy viết một test workflow thể hiện cả hai bước trong cùng một kịch bản và quản lý trạng thái của workflow tường minh.

Đừng giải quyết phụ thuộc bằng cách ép suite luôn chạy A trước B, trừ khi thứ tự đó là một phần có chủ đích của kịch bản tích hợp. Cố định thứ tự có thể che lỗi cho đến khi runner thay đổi, test mới được thêm hoặc suite chạy trên shard khác.

## 4. Race condition và cách thao tác xen kẽ tạo ra lỗi

Race condition xảy ra khi kết quả phụ thuộc vào thứ tự tương đối của các thao tác đồng thời. Hai thao tác riêng lẻ có thể đúng, nhưng khi xen kẽ, chúng cùng quan sát một trạng thái cũ hoặc ghi đè thay đổi của nhau.

Ví dụ hai khách hàng cùng đặt một chỗ cuối cùng:

```text
Ban đầu: available = 1

Worker A                         Worker B
--------                         --------
Đọc available = 1
                                 Đọc available = 1
Thấy còn chỗ
                                 Thấy còn chỗ
Ghi available = 0
                                 Ghi available = 0
Tạo reservation A               Tạo reservation B

Kết quả: hai reservation thành công dù chỉ có một chỗ.
```

Đây là lỗi read-modify-write không được bảo vệ. Chỉ thêm `sleep` hoặc tăng timeout không sửa được tính không nguyên tử của thao tác. Cần dùng transaction, khóa hoặc câu lệnh cập nhật nguyên tử phù hợp với cơ sở dữ liệu và quy tắc nghiệp vụ.

Một ví dụ JavaScript minh họa việc nhường quyền thực thi giữa lúc đọc và ghi:

```ts
let available = 1;

async function reserve(): Promise<boolean> {
  const observed = available;
  await Promise.resolve(); // Nhường lượt để lời gọi khác cũng đọc trạng thái

  if (observed < 1) return false;

  await Promise.resolve();
  available = observed - 1;
  return true;
}

const results = await Promise.all([reserve(), reserve()]);
console.log(results); // Có thể là [true, true]
```

Đoạn mã là mô hình minh họa trong một tiến trình JavaScript; các điểm `await` cho phép hai lời gọi cùng quan sát giá trị ban đầu. Trong hệ thống thực tế, race thường xuất hiện giữa nhiều request, process hoặc transaction trên database. Đừng dùng ví dụ này để suy ra mọi thao tác JavaScript đồng bộ đều có race: một đoạn mã đồng bộ không nhường event loop thường chạy đến hết trước khi callback khác được thực thi.

## 5. Lập bản đồ trạng thái dùng chung

Khi test không ổn định, hãy liệt kê tài nguyên mà test đọc, ghi, tạo hoặc xóa. Tập trung vào những tài nguyên vượt qua ranh giới của một test case.

| Loại trạng thái | Ví dụ | Lỗi thường gặp |
|---|---|---|
| Database | Bản ghi, schema, sequence, transaction | Ghi đè, xóa nhầm, đọc dữ liệu cũ, transaction giữ khóa |
| Cache | Redis key, in-memory cache, CDN test | Dữ liệu cũ, key trùng, invalidation không đồng bộ |
| Filesystem | Tệp tải xuống, snapshot, thư mục tạm | Tên tệp trùng, test khác xóa hoặc ghi đè |
| Process/global | Biến module, singleton, mock, event listener | Trạng thái rò rỉ giữa test hoặc worker |
| Browser/session | Cookie, local storage, IndexedDB, service worker | Dùng chung session hoặc dữ liệu đăng nhập |
| Mạng/dịch vụ | Port, queue, API sandbox, test server | Port collision, rate limit, message xử lý trễ |
| Cấu hình | Environment variable, feature flag, timezone | Test đổi cấu hình làm test khác quan sát giá trị khác |
| Tài khoản | User, role, token, quota | Test thay đổi quyền hoặc session của nhau |

Với từng tài nguyên, ghi rõ: ai tạo, ai sở hữu, ai có thể đọc/ghi, khi nào cleanup, có thể chạy song song không và cơ chế cô lập nào đang được dùng. Một bảng ownership nhỏ thường giúp tìm ra điểm tranh chấp nhanh hơn việc đọc toàn bộ log mà không có giả thuyết.

## 6. Tái hiện lỗi có kiểm soát

Mục tiêu đầu tiên là tái hiện cùng một điều kiện. Đừng thay đồng thời thứ tự, dữ liệu, số worker, browser và môi trường vì sẽ khó biết yếu tố nào tạo ra khác biệt.

Thực hiện theo trình tự:

1. Lưu nguyên trạng lần chạy lỗi: commit, command, seed, browser, worker, shard, log và artifact.
2. Chạy test lỗi riêng với dữ liệu và môi trường tương đương.
3. Chạy nhóm test chứa test lỗi theo thứ tự ban đầu.
4. Đảo ngược thứ tự hoặc dùng seed randomization đã ghi nhận.
5. Chạy lại với một worker để xem lỗi có cần concurrency hay không.
6. Chạy với nhiều worker và giữ nguyên seed, dữ liệu cùng cấu hình để kiểm tra race.
7. Thêm log ở điểm đọc/ghi trạng thái và ghi ID tài nguyên được chia sẻ.
8. Thu hẹp nhóm test hoặc thao tác gây nhiễu cho đến khi tìm được điều kiện nhỏ nhất tái hiện lỗi.

Kết quả mỗi bước nên được lưu riêng. Ví dụ, nếu lỗi xuất hiện ở một worker khi đảo thứ tự, đó là bằng chứng cho phụ thuộc thứ tự. Nếu lỗi chỉ xuất hiện khi có nhiều worker, nghi vấn race hoặc tranh chấp tài nguyên tăng lên. Nếu lỗi xuất hiện cả khi chạy riêng, hãy xem lại chính test, fixture hoặc môi trường.

## 7. Thu hẹp test gây nhiễu

Khi một test chỉ lỗi trong suite, cần tìm test hoặc tác vụ tạo ra trạng thái làm thay đổi điều kiện đầu vào. Có thể dùng cách chia nhóm:

1. Chia danh sách test thành hai nhóm và chạy nhóm có test lỗi cùng một nửa còn lại.
2. Nếu lỗi còn, tiếp tục chia nhóm đó; nếu không, thử nửa kia hoặc kiểm tra tương tác giữa hai nửa.
3. Khi còn ít test, chạy từng test nghi vấn trước test lỗi và sau test lỗi.
4. Thử cặp test theo cả hai thứ tự.
5. Kiểm tra hook `beforeAll`, `beforeEach`, `afterEach`, `afterAll`, fixture và tác vụ nền.

Kỹ thuật chia đôi (binary search) có thể giảm số lần chạy khi một test gây nhiễu độc lập. Tuy nhiên, một số race chỉ xảy ra khi có nhiều test cùng chạy hoặc khi một tập hợp tài nguyên cụ thể cùng bị truy cập. Khi đó, cần giữ nguyên concurrency và chia nhóm theo worker hoặc tài nguyên, thay vì chỉ chạy tuần tự từng test.

Ví dụ cặp test:

| Thứ tự | Kết quả | Gợi ý |
|---|---|---|
| A rồi B | B pass | A có thể đang chuẩn bị trạng thái cho B |
| B rồi A | B fail | B có phụ thuộc thứ tự vào A |
| A và B song song | Kết quả thay đổi | Có thể tranh chấp tài nguyên hoặc cleanup xen kẽ |
| B chạy riêng với fixture sạch | B pass | Fixture hoặc trạng thái bên ngoài là nghi vấn |

## 8. Cô lập dữ liệu theo test, worker và run

Biện pháp hiệu quả nhất thường là làm cho mỗi test sở hữu dữ liệu riêng. Định danh nên duy nhất và có thể truy ngược về run/test để dọn dẹp có mục tiêu.

Ví dụ tạo email test theo run và test ID:

```ts
function testEmail(runId: string, testId: string): string {
  const safeRun = runId.replace(/[^a-zA-Z0-9]/g, '').slice(-10);
  const safeTest = testId.replace(/[^a-zA-Z0-9]/g, '').slice(0, 20);
  return `qa+${safeRun}-${safeTest}@example.invalid`;
}
```

Trong hệ thống thật, cần bảo đảm địa chỉ hoặc khóa được tạo không va chạm giữa các lần retry và worker. Có thể thêm `test_execution_id` hoặc UUID. Dùng namespace theo run cho schema, bucket, thư mục tạm và key cache. Cleanup chỉ xóa tài nguyên do test hoặc run hiện tại sở hữu; tránh lệnh xóa rộng theo prefix dùng chung nếu nhiều job đang chạy.

Các lựa chọn cô lập phổ biến:

- Database hoặc schema riêng theo run; transaction rollback cho test phù hợp.
- Bản ghi fixture riêng theo test ID và xóa theo ID cụ thể.
- Redis key và queue topic có prefix riêng.
- Thư mục tạm riêng theo worker hoặc test execution.
- Browser context riêng cho từng test; không dùng chung cookie hoặc local storage.
- Environment variable được lưu và khôi phục trong phạm vi test.
- Service container riêng khi chi phí và mức độ rủi ro cho phép.

Không phải tài nguyên nào cũng cần tạo instance riêng. Một database container có thể dùng chung nếu schema và dữ liệu được cô lập; một file fixture chỉ đọc có thể chia sẻ an toàn. Điều cần chứng minh là thao tác ghi, reset và cleanup không tác động lên test khác.

## 9. Đồng bộ thao tác ghi và đọc

Khi nhiều test cần truy cập cùng tài nguyên có thể thay đổi, hãy chọn cơ chế đồng bộ phù hợp với nơi lưu trạng thái.

### Cập nhật nguyên tử trong database

Thay vì đọc số lượng rồi ghi số lượng mới ở hai thao tác riêng, dùng một câu lệnh có điều kiện:

```sql
UPDATE inventory
SET available = available - 1
WHERE sku = :sku
  AND available > 0;
```

Sau câu lệnh, kiểm tra số dòng được cập nhật. Nếu một dòng được cập nhật, reservation đã giữ được chỗ; nếu không có dòng nào, tài nguyên đã hết hoặc SKU không tồn tại. Câu lệnh này để database thực hiện kiểm tra và cập nhật như một thao tác nguyên tử ở mức hàng theo cơ chế của hệ quản trị.

Với logic phức tạp hơn, dùng transaction và khóa hàng như `SELECT ... FOR UPDATE` khi phù hợp. Cần hiểu isolation level, deadlock và thời gian giữ khóa của database đang dùng. Transaction không tự động ngăn mọi race ở mọi isolation level; kiểm tra lại các bất biến nghiệp vụ và cách retry transaction sau deadlock hoặc serialization failure.

### Khóa và mutex

Một mutex hoặc distributed lock có thể bảo vệ đoạn cập nhật không thể thực hiện nguyên tử bằng một thao tác duy nhất. Khóa cần có timeout, lease hoặc cơ chế giải phóng khi tiến trình chết. Với distributed lock, phải cân nhắc clock skew, lease expiration, fencing token và trường hợp client cũ tiếp tục ghi sau khi mất khóa.

Không dùng khóa toàn cục chỉ để làm suite pass nếu có thể cô lập dữ liệu. Khóa quá rộng làm giảm concurrency, tạo điểm nghẽn và che đi thiết kế trạng thái dùng chung không an toàn.

### Đồng bộ tác vụ bất đồng bộ

Khi test chờ một job nền, hãy chờ trạng thái nghiệp vụ hoặc sự kiện hoàn tất có thể quan sát được. Tránh `sleep(5000)` với giả định job sẽ xong sau năm giây. Có thể polling theo khoảng chờ có giới hạn, dùng webhook/test hook hoặc đợi message acknowledgement theo kiến trúc.

Nếu test phát message rồi lập tức đọc database, hãy xác định điều kiện đồng bộ: message đã được nhận chưa, consumer đã xử lý chưa, transaction đã commit chưa và dữ liệu đã hiển thị theo consistency model nào. Chờ đúng sự kiện sẽ ổn định hơn chờ một khoảng thời gian tùy ý.

## 10. Quản lý vòng đời fixture và cleanup

Fixture có thể tạo trạng thái dùng chung mà không dễ nhận ra. Một `beforeAll` tạo một tài khoản rồi nhiều test sửa cùng tài khoản là nguồn gây race phổ biến. Nếu test chạy song song, mỗi test có thể ghi đè profile, quyền hoặc session của test khác.

Hãy chọn phạm vi fixture theo quyền sở hữu:

- **Per test:** dữ liệu có thể thay đổi, tài khoản riêng, browser context, mock và tệp tạm.
- **Per worker:** service hoặc database schema có thể chia sẻ giữa test trong worker nhưng không giữa worker khác.
- **Per suite/run:** tài nguyên khởi tạo tốn kém và bất biến, hoặc dịch vụ dùng chung có namespace riêng.
- **Global:** chỉ dùng cho cấu hình bất biến và an toàn khi nhiều tiến trình đọc.

Cleanup phải chạy ngay cả khi assertion fail hoặc test bị hủy nếu runner còn thời gian. Dùng `try/finally` hoặc hook teardown được runner quản lý. Cleanup nên idempotent: gọi nhiều lần không gây hỏng dữ liệu hoặc xóa tài nguyên của test khác. Nếu test bị kill cứng và cleanup không chạy, cần có cơ chế TTL hoặc job dọn tài nguyên cũ theo run ID.

Tránh reset toàn bộ database hoặc xóa toàn bộ cache trong `afterEach` nếu nhiều worker đang dùng chung môi trường. Một test có thể đang chạy trong lúc test khác reset dữ liệu. Hãy dùng namespace riêng hoặc chỉ xóa những tài nguyên do test hiện tại tạo.

## 11. Điều tra trạng thái trong process và browser

Không phải mọi shared state đều nằm trong database. Kiểm tra cả:

- Biến global, module singleton và cache của thư viện.
- Mock không được restore, fake timer chưa được tắt và event listener chưa được gỡ.
- Environment variable bị thay đổi mà không khôi phục giá trị ban đầu.
- Server test dùng chung port hoặc giữ lại connection.
- Cookie, local storage, session storage, IndexedDB và service worker.
- Browser context hoặc profile được tái sử dụng ngoài ý muốn.
- Tệp snapshot, download hoặc log dùng chung tên.

Với browser test, tạo context riêng cho từng test khi có thể. Nếu cần tái sử dụng browser process để tiết kiệm tài nguyên, vẫn phải tách context, page và storage state. Sau test, đóng page/context và kiểm tra service worker, popup hoặc download còn chạy nền hay không.

Với unit test, dùng hook restore mock và dọn timer. Với Node.js, tránh thay đổi `process.env` ở nhiều test song song; nếu cần thay đổi, cô lập tiến trình hoặc dùng helper lưu giá trị cũ và khôi phục trong `finally`.

## 12. Phân biệt race condition với flaky do môi trường

Flaky test là test cho kết quả không ổn định trong điều kiện được cho là tương đương. Race condition là một nguyên nhân có thể tạo flaky, nhưng không phải mọi flaky đều do race.

| Bằng chứng | Giả thuyết nên kiểm tra |
|---|---|
| Chỉ lỗi khi test chạy song song | Shared state, khóa, database, port hoặc giới hạn service |
| Chỉ lỗi sau một test cụ thể | Phụ thuộc thứ tự, fixture rò rỉ hoặc cleanup sai |
| Lỗi tăng khi CI tải cao | Timing race, CPU starvation, timeout, service quá tải |
| Cùng seed và cùng thứ tự vẫn lúc pass lúc fail | Lịch bất đồng bộ, dữ liệu ngoài, clock, network hoặc yếu tố chưa được kiểm soát |
| Lỗi luôn tái hiện với cùng dữ liệu | Defect ổn định hoặc điều kiện đầu vào sai, không nhất thiết là flaky |
| Lỗi chỉ xuất hiện trên một worker | Trạng thái process, filesystem, port hoặc tài nguyên gắn với worker |

Khi retry pass, hãy giữ log và artifact của attempt đầu. Đừng tăng timeout hoặc thêm retry để che vấn đề. Ghi tần suất, worker, thứ tự, seed và dữ liệu để xác định yếu tố tương quan.

## 13. Dùng thứ tự ngẫu nhiên và concurrency để phát hiện lỗi

Randomization và parallel execution là công cụ kiểm tra tính độc lập của test. Dùng chúng theo chiến dịch có kiểm soát:

1. Chạy baseline theo cấu hình hiện tại.
2. Đảo thứ tự test để phát hiện quan hệ trước-sau.
3. Xáo trộn với seed đã ghi để thử nhiều thứ tự và có thể tái hiện.
4. Chạy một worker để tách phụ thuộc thứ tự khỏi race đồng thời.
5. Tăng worker từng bước để tìm ngưỡng xuất hiện tranh chấp.
6. Giữ lại seed, danh sách thứ tự, worker count và shard khi lỗi xuất hiện.
7. Sau khi sửa, chạy lại đúng seed và cấu hình lỗi, rồi mở rộng sang seed khác.

Không thay seed dữ liệu và seed thứ tự cùng lúc nếu mục tiêu là tìm nguyên nhân. Tốt nhất tách hai nguồn ngẫu nhiên: seed dùng để tạo fixture và seed dùng để sắp xếp test. Dùng ID ổn định cho test để thêm một test mới không làm thay đổi dữ liệu ngẫu nhiên của tất cả test còn lại.

Với race khó tái hiện, có thể tạo test đồng bộ hóa có chủ đích bằng barrier hoặc latch để hai thao tác cùng đi đến điểm đọc trước khi cho phép ghi. Cách này giúp tái hiện lịch xen kẽ cụ thể thay vì hy vọng tải cao tự tạo ra race. Trong test đa tiến trình, barrier cần dựa trên cơ chế IPC hoặc tài nguyên đồng bộ dùng chung phù hợp.

## 14. Ví dụ kiểm tra cập nhật tồn kho an toàn

Một test tích hợp có thể xác minh chỉ một trong hai request đặt được chỗ cuối cùng. Điều kiện quan trọng là hai request phải cạnh tranh thật sự và kết quả được kiểm tra ở database, không chỉ ở mock.

```ts
const results = await Promise.all([
  reserveSeat({ sku: 'SEAT-1', requestId: 'request-a' }),
  reserveSeat({ sku: 'SEAT-1', requestId: 'request-b' }),
]);

expect(results.filter((result) => result.reserved)).toHaveLength(1);
expect(await getAvailableSeats('SEAT-1')).toBe(0);
```

Test này cần fixture database sạch với đúng một chỗ trống, hai request ID riêng và không có test khác dùng cùng SKU. Nếu API có retry hoặc idempotency key, cần bảo đảm hai request đại diện cho hai ý định đặt chỗ khác nhau. Sau test, cleanup theo fixture ID hoặc rollback transaction nếu kiến trúc cho phép.

Nếu hệ thống dùng hàng đợi hoặc xử lý bất đồng bộ, kết quả trả về có thể chỉ xác nhận message đã được nhận. Khi đó, test phải chờ trạng thái reservation cuối cùng theo điều kiện có timeout, và kiểm tra invariant ở nguồn dữ liệu có thẩm quyền.

## 15. Thu thập bằng chứng để truy vết

Khi mở defect về thứ tự hoặc race, báo cáo nên có:

- `run_id`, `test_id`, `test_execution_id` và attempt.
- Commit, lệnh chạy, runner, browser, OS, container và môi trường.
- Seed dữ liệu, seed thứ tự, danh sách test thực tế và thứ tự chạy.
- Worker count, shard, concurrency và worker ID của test liên quan.
- ID của tài nguyên dùng chung: record, schema, key cache, file, account hoặc queue message.
- Thời điểm đọc, ghi, cleanup và kết quả quan sát được.
- Log có timestamp, request/correlation ID, trace, screenshot hoặc report liên quan.
- Kết quả khi chạy riêng, theo thứ tự ban đầu, đảo thứ tự và chạy song song.

Không đưa token, cookie, mật khẩu hoặc dữ liệu cá nhân vào ticket. Dùng dữ liệu giả lập hoặc đã làm sạch. Nếu cần lưu bản ghi database, chỉ trích xuất các trường cần cho tái hiện và tuân thủ quyền truy cập.

## 16. Quy trình sửa và xác minh

Sau khi tìm được nguyên nhân, sửa tại nơi sở hữu trạng thái hoặc nơi thực hiện thao tác không an toàn. Không chỉ chỉnh test order hay tăng thời gian chờ.

1. Mô tả bất biến cần bảo vệ, ví dụ một chỗ chỉ được đặt bởi một request.
2. Xác định nơi cần cô lập hoặc đồng bộ: test fixture, database, cache, queue, browser hay process.
3. Sửa cơ chế tạo dữ liệu, cập nhật nguyên tử, khóa hoặc cleanup.
4. Thêm kiểm tra hồi quy tái hiện điều kiện lỗi.
5. Chạy test riêng và test liên quan theo cả hai thứ tự.
6. Chạy với nhiều worker và seed đã từng gây lỗi.
7. Kiểm tra không còn tài nguyên rò rỉ sau khi test fail hoặc bị hủy.
8. Theo dõi flaky rate và thời gian chạy trong CI sau khi thay đổi.

Nếu bắt buộc phải serialize một nhóm test vì tài nguyên không thể cô lập, ghi rõ phạm vi và lý do, giới hạn chỉ nhóm cần thiết và tạo công việc xem xét lại. Không serialize toàn bộ suite chỉ để che một shared state có thể được tách riêng.

## 17. Checklist điều tra

- [ ] Đã lưu nguyên trạng run lỗi, seed, thứ tự và cấu hình worker.
- [ ] Đã phân biệt phụ thuộc thứ tự với race condition do thực thi đồng thời.
- [ ] Đã lập danh sách shared state mà test đọc, ghi, tạo hoặc xóa.
- [ ] Đã thử chạy riêng, theo thứ tự ban đầu và đảo thứ tự.
- [ ] Đã so sánh chạy một worker với nhiều worker.
- [ ] Đã kiểm tra fixture, hook, global state, browser storage và cleanup.
- [ ] Dữ liệu test có ID riêng hoặc namespace theo test/run/worker.
- [ ] Thao tác read-modify-write được bảo vệ bằng transaction, khóa hoặc cập nhật nguyên tử phù hợp.
- [ ] Tác vụ bất đồng bộ được đồng bộ theo trạng thái/sự kiện, không dựa vào sleep cố định.
- [ ] Retry và lần chạy thất bại đầu tiên đều được lưu bằng chứng.
- [ ] Đã xác minh lại bằng seed, thứ tự và concurrency từng gây lỗi.
- [ ] Không còn cleanup xóa nhầm tài nguyên của test khác.

Điều tra thứ tự thực thi, race condition và trạng thái dùng chung đòi hỏi phải tái hiện được điều kiện xen kẽ và xác định quyền sở hữu tài nguyên. Khi test tự chuẩn bị dữ liệu, thao tác ghi được đồng bộ đúng cách, cleanup có phạm vi rõ ràng và CI lưu lại seed cùng thứ tự thực tế, suite sẽ ít phụ thuộc lẫn nhau hơn và kết quả ổn định hơn khi chạy song song.
