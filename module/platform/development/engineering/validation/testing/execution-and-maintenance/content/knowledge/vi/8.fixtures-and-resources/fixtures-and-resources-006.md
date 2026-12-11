# Phát hiện rò rỉ tài nguyên giữa các lần chạy

Một test run có thể tạo database/schema, bản ghi, tài khoản, container, file tạm, browser session, queue, process hoặc tài nguyên trên cloud. Khi run kết thúc, những tài nguyên thuộc riêng run đó cần được thu hồi hoặc đưa về trạng thái nền đã xác định. Nếu cleanup bị bỏ qua, lỗi giữa chừng làm dừng teardown hoặc runner bị ngắt, tài nguyên có thể tồn tại sang run tiếp theo. Theo thời gian, chúng làm tăng chi phí, gây xung đột dữ liệu, chiếm cổng và kết nối, hoặc khiến test sau thất bại dù mã kiểm thử không thay đổi.

**Rò rỉ tài nguyên giữa các lần chạy (resource leak across test runs)** xảy ra khi tài nguyên được tạo cho một test, worker hoặc run không được giải phóng đúng vòng đời và tiếp tục tồn tại ngoài phạm vi sở hữu dự kiến. Phát hiện rò rỉ cần kết hợp định danh tài nguyên, kiểm kê trước/sau run, kiểm tra cleanup, theo dõi xu hướng và đối chiếu với baseline. Chỉ nhìn trạng thái pass/fail của test là không đủ để nhận ra vấn đề này.

Trong module **VALIDATION_TESTING_EXECUTION_AND_MAINTENANCE**, việc phát hiện và xử lý resource leak là một phần của bảo trì fixture, quản lý môi trường và giữ cho kết quả CI/CD có thể tái lập. Nhóm cần biết tài nguyên nào được tạo, ai sở hữu, khi nào hết hạn, cách thu hồi và bằng chứng chứng minh cleanup đã hoàn tất.

## 1. Phân biệt resource leak và data/state leakage

Hai hiện tượng thường xuất hiện cùng nhau nhưng cần phân loại riêng:

- **Resource leak:** tài nguyên không được giải phóng, ví dụ container còn chạy, database connection chưa đóng, file handle bị giữ, browser session còn mở hoặc cloud namespace không bị xóa.
- **Data/state leakage:** trạng thái do một test tạo hoặc thay đổi còn ảnh hưởng đến test khác, ví dụ bản ghi đơn hàng còn sót, account vẫn bị khóa, feature flag chưa reset hoặc queue còn message cũ.

Một bản ghi database còn sót vừa là dữ liệu tồn dư vừa tiêu thụ tài nguyên lưu trữ. Một browser session không đóng là resource leak dù nó không tạo dữ liệu nghiệp vụ. Ngược lại, một cấu hình dùng chung bị thay đổi có thể gây state leakage mà không tạo thêm tài nguyên. Khi điều tra, hãy ghi nhận cả hai nếu cùng xuất hiện, nhưng không gộp chúng thành một nguyên nhân duy nhất.

| Khía cạnh | Resource leak | Data/state leakage |
|---|---|---|
| Đối tượng | Container, process, connection, file, namespace, session, lock, bản ghi hoặc tài nguyên khác | Giá trị, trạng thái, bản ghi hoặc cấu hình còn ảnh hưởng đến test khác |
| Dấu hiệu | Số lượng tài nguyên tăng, handle còn mở, quota bị chiếm, cleanup không hoàn tất | Test phụ thuộc thứ tự, dữ liệu cũ xuất hiện, expected state thay đổi |
| Cách phát hiện | Inventory, số đo trước/sau, ownership tag, TTL, kiểm tra teardown | Kiểm tra baseline dữ liệu, chạy test độc lập/đảo thứ tự, xác minh reset |
| Cách xử lý | Đóng, xóa hoặc thu hồi đúng tài nguyên thuộc run | Reset, rollback, xóa dữ liệu đúng phạm vi hoặc tạo namespace riêng |

## 2. Những tài nguyên thường bị rò rỉ

Rò rỉ có thể xảy ra ở nhiều lớp của test stack, không chỉ ở database hoặc container.

| Nhóm tài nguyên | Ví dụ còn sót sau run | Tác động có thể gặp |
|---|---|---|
| Process và container | App process, test server, Docker container, sidecar | CPU/RAM bị chiếm, cổng vẫn bận, runner thiếu tài nguyên. |
| Database | Connection, transaction, schema, database, bản ghi test | Connection pool cạn, dung lượng tăng, dữ liệu cũ gây xung đột. |
| File system | File tạm, thư mục download, log lớn, socket file | Disk đầy, file trùng tên, dữ liệu nhạy cảm tồn tại lâu hơn dự kiến. |
| Browser và UI automation | Browser context, tab, driver, profile, download | RAM tăng, port debug bị giữ, test sau dùng nhầm session/cookie. |
| Network và messaging | Port binding, queue, topic, consumer, subscription | Message cũ được xử lý lại, consumer cạnh tranh, port không thể bind. |
| Cloud và orchestration | Namespace, VM, bucket, volume, load balancer, preview app | Phát sinh chi phí, quota cạn, endpoint thử nghiệm còn truy cập được. |
| Runtime và concurrency | Thread, executor, timer, socket, lock, semaphore | Process không thoát, deadlock, worker bị treo hoặc giới hạn file descriptor bị chạm. |
| Danh tính và phiên | Tài khoản tạm, access token, session, lease | Tài khoản tích lũy, session chiếm quota hoặc quyền tồn tại ngoài thời hạn. |

Một số tài nguyên dùng chung là có chủ đích, ví dụ connection pool của test runner hoặc image cache trên máy CI. Không coi mọi tài nguyên còn tồn tại sau một test là leak. Cần xác định rõ vòng đời mong đợi và phân biệt tài nguyên nền được phép tồn tại với tài nguyên phải thuộc riêng một run.

## 3. Dấu hiệu nhận biết rò rỉ giữa các run

Rò rỉ thường biểu hiện qua xu hướng hoặc khác biệt giữa các lần chạy hơn là một lỗi đơn lẻ:

- Thời gian chạy tăng dần khi cùng một runner xử lý nhiều job liên tiếp.
- CPU, RAM, disk, số process hoặc file descriptor không trở về mức nền sau teardown.
- Số container, namespace, volume, database, account hoặc bản ghi gắn với test tăng theo số run.
- Các run mới gặp lỗi `address already in use`, connection pool exhausted, quota exceeded hoặc không tạo được tài nguyên.
- Test pass khi chạy trên runner mới nhưng fail trên runner đã xử lý nhiều run.
- Browser test dùng nhầm cookie, tab hoặc profile từ lần chạy trước.
- Message cũ trong queue làm consumer xử lý trùng hoặc khiến assertion nhận dữ liệu ngoài scenario.
- Cleanup job báo thành công nhưng inventory vẫn thấy tài nguyên thuộc run đã kết thúc.
- Chi phí cloud hoặc dung lượng lưu trữ tăng dù số lượng test và thời gian chạy không đổi.

Một lần đo cao bất thường chưa đủ kết luận có leak. Cache, JIT warm-up, connection pool hoặc dữ liệu fixture dùng chung có thể làm tài nguyên tăng rồi ổn định ở mức mới. Hãy so sánh sau warm-up, đo nhiều run liên tiếp và kiểm tra xu hướng cùng ownership metadata.

## 4. Gắn định danh và quyền sở hữu cho tài nguyên

Không thể xác định an toàn tài nguyên nào cần thu hồi nếu không biết ai đã tạo và nó thuộc run nào. Mỗi fixture hoặc provisioning step nên gắn metadata sở hữu ngay khi tạo tài nguyên.

Các trường hữu ích gồm:

- `owner`: thành phần hoặc nhóm sở hữu, ví dụ `ci-test`.
- `run_id`: định danh duy nhất của test run hoặc pipeline job.
- `worker_id`/`shard_id`: worker hoặc shard tạo tài nguyên.
- `test_id` hoặc `fixture`: test/fixture liên quan nếu có thể xác định.
- `created_at`: thời điểm tạo theo UTC hoặc timestamp có múi giờ.
- `expires_at`/`ttl`: thời hạn dự kiến của tài nguyên tạm.
- `resource_type`: loại tài nguyên và định danh gốc của nó.
- `environment`: local, integration, staging hoặc môi trường tương ứng.

Ví dụ metadata:

```yaml
resource_owner:
  owner: "ci-test"
  run_id: "pipeline-8421-job-3"
  worker_id: "shard-2"
  test_id: "test_creates_order_with_valid_items"
  fixture: "temporary-order"
  resource_type: "database-record"
  created_at: "2026-12-11T09:00:00Z"
  expires_at: "2026-12-11T10:00:00Z"
  environment: "integration"
```

Đây là ví dụ cấu trúc; tên nhãn cần phù hợp với API hoặc nền tảng đang dùng. Không đưa password, token, dữ liệu cá nhân thật hoặc thông tin xác thực vào label/tag. `run_id` phải duy nhất trong phạm vi nền tảng quản lý tài nguyên; không dùng tên chung như `test-temp` cho nhiều job song song.

Với tài nguyên không hỗ trợ label, lưu registry bên ngoài gồm resource ID, owner, run ID, thời điểm tạo và trạng thái cleanup. Đăng ký tài nguyên ngay sau khi tạo thành công; nếu bước tạo tiếp theo thất bại, cleanup vẫn biết những gì đã được cấp phát.

## 5. Kiểm kê trước và sau mỗi test run

Một cách phát hiện có hệ thống là chụp inventory ở các mốc của vòng đời run rồi so sánh. Inventory cần giới hạn trong namespace hoặc loại tài nguyên mà run sở hữu.

Quy trình cơ bản:

1. **Xác định baseline:** đo các tài nguyên nền trước run, sau khi runner và dịch vụ dùng chung đã warm-up.
2. **Ghi inventory đầu run:** lấy danh sách tài nguyên hiện có theo owner, namespace và môi trường.
3. **Ghi nhận cấp phát:** mỗi tài nguyên mới được tạo phải có resource ID và metadata sở hữu.
4. **Chạy test và cleanup:** fixture thực hiện teardown; pipeline thu log trước khi hủy môi trường.
5. **Chờ tác vụ bất đồng bộ kết thúc:** chỉ chờ trong thời hạn có giới hạn để job cleanup hoặc eventual deletion hoàn tất.
6. **Ghi inventory cuối run:** truy vấn lại theo `run_id`, worker và resource type.
7. **So sánh:** mọi tài nguyên tạm thuộc run phải ở trạng thái deleted/released; tài nguyên nền được phép tồn tại phải nằm trong allowlist.
8. **Báo cáo phần dư:** ghi resource ID, loại, tuổi, owner và lỗi cleanup; không xóa tài nguyên không xác định được owner.

Có thể biểu diễn số tài nguyên dư của một run như sau:

\[
L_{run} = N_{owned,after} - N_{expected,after}
\]

Trong đó `N_owned,after` là số tài nguyên thuộc run còn tồn tại sau cleanup; `N_expected,after` là số tài nguyên được phép tồn tại theo thiết kế, thường bằng 0 với tài nguyên tạm. Với tài nguyên dùng chung, phải so sánh theo baseline và allowlist thay vì yêu cầu toàn hệ thống trở về 0.

Một phép kiểm tra đơn giản có thể gọi API inventory:

```python
def assert_run_resources_released(resource_api, run_id):
    remaining = resource_api.list_resources(owner_run_id=run_id)
    unexpected = [
        item for item in remaining
        if item["lifecycle"] not in {"shared", "retained-by-policy"}
    ]

    assert not unexpected, (
        f"Run {run_id} left {len(unexpected)} resource(s): "
        + ", ".join(item["resource_id"] for item in unexpected)
    )
```

`resource_api` là API minh họa của hệ thống quản lý tài nguyên; trường và trạng thái thực tế tùy nền tảng. Chỉ đưa vào allowlist những tài nguyên có owner, lý do lưu giữ và thời hạn rõ ràng. Nếu inventory API có eventual consistency, chờ trong một grace period hữu hạn rồi kiểm tra lại và lưu cả thời điểm quan sát.

## 6. Phát hiện bằng số đo trước/sau

Không phải tài nguyên nào cũng có API liệt kê. Với process, socket, memory hoặc file handle, cần đo số lượng và mức sử dụng ở đầu/cuối run.

Các phép đo thường hữu ích:

- **Process/thread count:** số process và thread thuộc runner hoặc service.
- **Open file descriptors/handles:** số file, socket và pipe đang mở.
- **Active connections:** số database connection, HTTP connection và broker consumer.
- **Container/namespace count:** số tài nguyên có label của run.
- **Disk usage:** dung lượng thư mục temp, log, download, volume và workspace.
- **Memory/CPU:** mức sử dụng của process hoặc container sau khi workload hoàn tất.
- **Queue depth:** số message còn tồn trong queue/topic test.
- **Cloud resource count/cost:** số VM, volume, IP, load balancer, bucket hoặc preview deployment còn tồn tại.

Đối với tài nguyên nền như connection pool hoặc cache, đặt baseline sau khi warm-up và xác định biên dao động cho phép. Đối với tài nguyên thuộc riêng run như browser context, temporary database hoặc process con, kỳ vọng sau cleanup thường là không còn tồn tại. Tránh dùng một ngưỡng chung cho mọi loại tài nguyên.

Nếu đo memory, không yêu cầu process luôn trả toàn bộ memory cho hệ điều hành ngay sau test; allocator và runtime có thể giữ vùng nhớ để tái sử dụng. Hãy quan sát xu hướng qua nhiều run, số object/handle còn sống và mức tăng không giới hạn. Phân biệt memory retention có chủ đích với leak bằng heap/profile hoặc bằng chứng vòng đời object khi cần.

## 7. Kiểm tra teardown và cleanup của fixture

Fixture cần quản lý cả setup và teardown. Một lỗi thường gặp là tạo được một phần tài nguyên rồi bước setup tiếp theo thất bại trước khi cleanup được đăng ký. Để tránh điều này, hãy đăng ký cleanup ngay sau mỗi lần cấp phát thành công.

Ví dụ dùng `ExitStack` trong pytest:

```python
from contextlib import ExitStack

import pytest


@pytest.fixture
def temporary_workspace(api_client):
    with ExitStack() as cleanup:
        workspace = api_client.create_workspace()
        cleanup.callback(api_client.delete_workspace, workspace["id"])

        account = api_client.create_test_account(workspace["id"])
        cleanup.callback(api_client.delete_test_account, account["id"])

        yield {"workspace": workspace, "account": account}
```

`ExitStack` gọi callback theo thứ tự ngược với thứ tự đăng ký. Nếu tạo account thất bại sau khi workspace đã được tạo, callback xóa workspace vẫn được thực hiện. Trong dự án thực tế, API delete cần xử lý trường hợp tài nguyên đã được xóa hoặc không tồn tại; cleanup nên idempotent và ghi log khi thất bại. Lỗi teardown cần xuất hiện trong báo cáo test, không được âm thầm bỏ qua.

Với file tạm, ưu tiên context manager:

```python
from pathlib import Path
from tempfile import TemporaryDirectory


def test_export_creates_report(export_service):
    with TemporaryDirectory(prefix="qa-export-") as temp_dir:
        output_path = Path(temp_dir) / "report.csv"
        export_service.write_report(output_path)

        assert output_path.exists()
        assert output_path.stat().st_size > 0
```

Thư mục được dọn khi rời khỏi `with`, kể cả khi assertion ném exception. Nếu file cần được giữ làm bằng chứng, hãy copy artifact đã được kiểm tra và làm sạch vào nơi lưu report trước khi context kết thúc; không giữ toàn bộ thư mục tạm vô thời hạn.

## 8. Phát hiện theo từng loại tài nguyên

### Process, thread và cổng mạng

Ghi PID hoặc process group do test tạo, cổng được cấp và owner run. Sau test, xác minh process đã thoát và socket được đóng. Ưu tiên cổng động hoặc port allocator thay vì gán một cổng cố định cho nhiều worker. Nếu process con được tạo qua shell hoặc test server, bảo đảm runner có cơ chế terminate và chờ process kết thúc trong timeout hữu hạn.

Một lỗi thường gặp là test khởi chạy server nền nhưng chỉ đóng client connection, không dừng server. Run tiếp theo gặp `address already in use`. Khi điều tra, đối chiếu port, PID, thời điểm tạo và run ID; không kết thúc process chỉ dựa trên số cổng nếu chưa xác minh owner.

### Database và connection

Theo dõi số connection mở, transaction chưa kết thúc, schema/database tạm và bản ghi có run ID. Dùng pool metrics hoặc `pg_stat_activity`/công cụ tương đương để xác định connection idle kéo dài. Kiểm tra cả connection của test runner và connection do ứng dụng mở. Với database tạm, lưu resource ID và xác minh trạng thái xóa; không drop database theo pattern tên rộng nếu chưa xác minh owner.

### Container và tài nguyên Kubernetes

Gắn label cho container, network, volume và namespace theo run. Kiểm tra container đã dừng, volume/network đã được thu hồi và namespace không còn resource do run tạo. Với Kubernetes, theo dõi cả Pod, Job, PVC, Service, ConfigMap và Secret tạm; xóa namespace chỉ khi namespace được tạo riêng cho run và owner đã được xác minh.

### Browser và automation session

Đóng page, browser context, driver và process browser theo đúng thứ tự. Không chỉ đóng tab nếu browser context hoặc driver còn giữ process. Dùng fixture teardown và lưu PID/session ID để chẩn đoán. Kiểm tra profile, download directory và debug port không bị chia sẻ giữa các worker.

### Queue, topic và subscription

Tách queue/topic theo run hoặc worker nếu test có publish/consume. Sau run, xác minh subscription và consumer đã dừng; message test đã được drain hoặc xóa theo namespace. Nếu dùng queue chung, thêm correlation ID và quy tắc lọc message theo run để dữ liệu cũ không làm test mới pass/fail sai.

### Cloud và dịch vụ bên ngoài

Gắn tag owner, run ID, môi trường, thời điểm hết hạn và mã ticket nếu có. Kiểm kê VM, disk, IP, load balancer, bucket, database instance, secret tạm và preview deployment. Dùng API inventory của nhà cung cấp để so sánh tài nguyên theo tag; không dựa vào tên hiển thị đơn lẻ vì tên có thể trùng hoặc bị đổi.

## 9. Kiểm tra tài nguyên còn sót qua nhiều lần chạy

Một run đơn lẻ có thể không làm lộ leak vì số lượng còn sót quá nhỏ. Chạy lặp lại cùng suite trên cùng runner hoặc cùng môi trường tạm có thể làm xu hướng rõ hơn.

Một bài kiểm tra soak đơn giản:

1. Khởi tạo runner và dependency, chờ warm-up hoàn tất.
2. Ghi baseline của process, connection, container, file tạm và resource inventory.
3. Chạy suite một lần, thu kết quả và xác minh cleanup.
4. Lặp lại nhiều lần với run ID khác nhau trên cùng runner.
5. Sau mỗi lần, ghi số tài nguyên còn lại và mức sử dụng.
6. So sánh xu hướng với baseline, ngưỡng cho phép và allowlist.
7. Nếu số lượng tăng liên tục hoặc không trở về vùng ổn định, lưu inventory và profile để điều tra.

Ví dụ bảng theo dõi:

| Run | Container thuộc run còn lại | DB connection của test | File tạm còn lại | Kết quả cleanup |
|---|---:|---:|---:|---|
| Baseline | 0 | 0 | 0 | Sạch |
| `run-01` | 0 | 0 | 0 | Pass |
| `run-02` | 1 | 0 | 2 | Cần điều tra |
| `run-03` | 2 | 1 | 4 | Leak có xu hướng tăng |

Số liệu trên chỉ minh họa cách đọc xu hướng. Trong thực tế, định nghĩa chính xác “còn lại” theo resource owner, thời gian chờ cleanup và tài nguyên được phép giữ. Một cache hoặc connection pool dùng chung có thể tồn tại qua nhiều run; điều cần phát hiện là phần tăng không có giới hạn hoặc tài nguyên riêng của run không được giải phóng.

## 10. Phân biệt leak thật với tài nguyên được giữ có chủ đích

Không phải mọi tài nguyên tồn tại sau teardown đều là lỗi. Một số hệ thống giữ image cache, connection pool, browser binary hoặc database dùng chung để giảm thời gian chạy. Để tránh false positive, hãy định nghĩa chính sách lưu giữ:

- **Shared baseline:** tài nguyên được tạo trước run hoặc thuộc nền tảng CI, có owner và mục đích rõ.
- **Run-scoped:** tài nguyên chỉ thuộc một run, phải được thu hồi khi run kết thúc.
- **Worker-scoped:** tài nguyên có thể tồn tại trong thời gian worker hoạt động nhưng phải được thu hồi khi worker kết thúc hoặc hết lease.
- **Retained by policy:** tài nguyên được giữ lại để điều tra, snapshot hoặc audit; cần người phê duyệt và TTL.

Baseline cần được chụp sau khi thành phần dùng chung đã khởi tạo. Nếu so sánh với mức 0 trước khi warm-up, test có thể báo leak giả cho các pool hoặc cache bình thường. Ngược lại, không đưa mọi tài nguyên cũ vào allowlist vô thời hạn; allowlist phải có owner, lý do, phạm vi và thời hạn xem xét.

## 11. Tự động thu hồi orphan resource bằng TTL và janitor

Một janitor job có thể tìm tài nguyên tạm đã hết hạn hoặc thuộc run đã kết thúc nhưng vẫn tồn tại. Cơ chế này là lớp bảo vệ dự phòng khi teardown của pipeline không chạy được.

Quy tắc thu hồi an toàn:

1. Chỉ truy vấn resource type và environment nằm trong phạm vi janitor được phép quản lý.
2. Xác minh owner, run ID và tag/label trước khi xử lý.
3. Kiểm tra run đã kết thúc hoặc lease đã hết hạn; không thu hồi tài nguyên của run còn hoạt động.
4. Áp dụng grace period để tránh xóa tài nguyên vừa được tạo hoặc đang trong giai đoạn eventual cleanup.
5. Chạy chế độ dry-run và ghi danh sách resource ID dự kiến xử lý trước khi bật xóa tự động.
6. Bỏ qua tài nguyên thiếu owner hoặc có dấu hiệu thuộc môi trường dùng chung; chuyển sang hàng chờ điều tra.
7. Ghi audit log trước/sau thao tác và xác minh tài nguyên đã được thu hồi.

Không dùng lệnh xóa tổng quát như prune toàn bộ container, volume hoặc namespace trên runner dùng chung để xử lý leak của một run. Thu hồi phải dựa trên resource ID và ownership đã xác minh. Một janitor không có giới hạn phạm vi có thể gây sự cố lớn hơn chính leak cần xử lý.

## 12. Theo dõi chỉ số và cảnh báo

Để phát hiện sớm, lưu các chỉ số theo run và theo worker thay vì chỉ ghi tổng mức sử dụng của máy:

| Chỉ số | Ý nghĩa | Dấu hiệu cần điều tra |
|---|---|---|
| Orphan resource count | Tài nguyên run đã kết thúc nhưng còn tồn tại | Số lượng lớn hơn 0 ngoài allowlist |
| Cleanup failure rate | Tỷ lệ teardown thất bại | Tăng theo thời gian hoặc tập trung ở một fixture |
| Resource age | Tuổi của tài nguyên tạm | Tài nguyên vượt TTL hoặc grace period |
| Open connection/handle count | Connection và handle còn mở | Tăng sau mỗi run hoặc không về vùng baseline |
| Disk usage by run | Dung lượng file/volume thuộc run | Thư mục hoặc volume tích lũy không giới hạn |
| Container/namespace count | Số môi trường tạm đang tồn tại | Run kết thúc nhưng tài nguyên vẫn còn |
| Queue depth by namespace | Message chưa được xử lý | Queue của run cũ còn dữ liệu sau cleanup |
| Cost per run | Chi phí cloud quy về run | Chi phí tăng dù workload không đổi |

Đặt ngưỡng dựa trên baseline và mục tiêu vận hành. Với tài nguyên tạm phải được xóa ngay, ngưỡng có thể là một tài nguyên dư sau grace period. Với memory hoặc cache, cần ngưỡng tăng trưởng và số lần đo liên tiếp để tránh cảnh báo do dao động ngắn hạn.

Alert nên chứa run ID, resource type, resource ID, owner, tuổi tài nguyên và liên kết log cleanup. Không đưa secret hoặc thông tin nhạy cảm vào label hay nội dung cảnh báo.

## 13. Quy trình điều tra và xử lý khi phát hiện leak

Khi inventory hoặc metric báo có tài nguyên tồn dư, xử lý theo trình tự để xác định nguyên nhân gốc:

1. **Khoanh vùng:** xác định run, worker, test và fixture đã tạo tài nguyên; đối chiếu thời điểm tạo với thời điểm teardown.
2. **Xác minh ownership:** kiểm tra label, registry hoặc audit log. Không xóa nếu chưa biết tài nguyên thuộc ai.
3. **Kiểm tra vòng đời:** xem setup có hoàn tất không, cleanup callback đã đăng ký chưa, teardown có chạy và có lỗi không.
4. **Tái hiện:** chạy test riêng, chạy lặp trên cùng worker hoặc cố tình làm fail giữa setup để xem cleanup có xử lý được không.
5. **Tìm nguyên nhân:** thiếu `finally`, callback đăng ký quá muộn, exception bị nuốt, process con không được chờ, async task chưa kết thúc hoặc resource ID không được lưu.
6. **Khôi phục an toàn:** thu bằng chứng, xác minh owner và thu hồi đúng tài nguyên hoặc chuyển người quản lý môi trường xử lý.
7. **Sửa gốc:** bổ sung teardown idempotent, quản lý context, TTL, ownership tag hoặc kiểm tra hậu cleanup.
8. **Xác minh lại:** chạy test trong điều kiện pass, fail giữa setup, timeout và cancel; kiểm tra inventory sau mỗi trường hợp.

Nếu leak nằm ở hạ tầng dùng chung, phối hợp với owner của runner hoặc nền tảng. Không tự ý xóa tài nguyên chưa xác định hoặc tài nguyên có thể đang phục vụ job khác.

## 14. Ví dụ xuyên suốt: phát hiện container và database còn sót

Giả sử CI tạo một Compose project cho mỗi pipeline job. Sau một số run, runner bắt đầu hết disk và job mới báo không thể tạo database. Nhóm kiểm tra inventory thấy một số container và volume vẫn mang label của các run đã kết thúc.

1. **Đối chiếu run ID:** lấy danh sách container/volume theo label `owner=ci-test` và `run_id`; so với trạng thái pipeline.
2. **Xác minh tuổi và owner:** kiểm tra run đã kết thúc, resource không thuộc preview environment còn hoạt động và đã qua grace period.
3. **Tìm teardown log:** phát hiện job test fail trước bước `docker compose down`; cleanup script không chạy khi process bị terminate.
4. **Sửa lifecycle:** đưa teardown vào bước `always` của pipeline, lưu log trước khi xóa và dùng project name riêng cho từng run.
5. **Thêm kiểm tra hậu cleanup:** truy vấn inventory theo run ID và đánh dấu cleanup failure nếu còn container hoặc volume ngoài allowlist.
6. **Thêm janitor:** chạy dry-run định kỳ, sau khi xác minh owner mới thu hồi resource quá TTL thuộc run đã kết thúc.
7. **Kiểm thử tình huống lỗi:** cố tình làm test fail, timeout và hủy job; xác minh resource được thu hồi hoặc được janitor phát hiện.

Sau thay đổi, nhóm theo dõi số orphan resource, disk usage và cleanup failure rate qua nhiều run. Nếu số tài nguyên dư trở về mức mong đợi và không tăng theo thời gian, biện pháp đã có bằng chứng cải thiện. Chỉ thấy một pipeline xanh sau sửa chưa đủ để kết luận leak đã được xử lý hoàn toàn.

## 15. Những sai lầm thường gặp

- **Chỉ kiểm tra test pass/fail:** test có thể pass nhưng vẫn để lại container, account hoặc file tạm.
- **Không gắn owner/run ID:** không thể xác định tài nguyên thuộc run nào và cleanup dễ xóa nhầm.
- **Chụp baseline trước warm-up:** cache hoặc pool hợp lệ bị nhận diện nhầm là leak.
- **So sánh tổng tài nguyên toàn hệ thống:** tài nguyên của job khác làm sai kết quả; cần lọc theo owner và namespace.
- **Chỉ cleanup ở đường chạy thành công:** exception, timeout hoặc cancellation để lại tài nguyên.
- **Đăng ký teardown sau khi tạo tất cả tài nguyên:** nếu setup thất bại giữa chừng, phần đã tạo không được thu hồi.
- **Nuốt lỗi cleanup:** pipeline báo pass dù tài nguyên chưa được xóa.
- **Dùng lệnh prune/xóa diện rộng:** có thể ảnh hưởng run khác hoặc môi trường dùng chung.
- **Không chờ eventual deletion:** kiểm tra quá sớm tạo false positive; chờ vô hạn lại che leak thật.
- **Chỉ xử lý orphan mà không sửa nguyên nhân:** tài nguyên tiếp tục bị tạo rò rỉ trong các run tiếp theo.
- **Giữ tài nguyên điều tra không có TTL:** ngoại lệ tạm thời trở thành leak lâu dài.
- **Không kiểm tra tình huống fail/cancel:** teardown có thể hoạt động khi pass nhưng không hoạt động khi runner bị dừng.

## 16. Checklist phát hiện và ngăn rò rỉ

**Trước run**

- [ ] Có run ID và owner duy nhất cho tài nguyên tạm.
- [ ] Xác định tài nguyên nền được phép tồn tại và baseline sau warm-up.
- [ ] Mỗi loại tài nguyên có cách kiểm kê hoặc quan sát phù hợp.
- [ ] TTL và chính sách lưu giữ được định nghĩa.

**Trong run**

- [ ] Đăng ký cleanup ngay sau mỗi lần cấp phát thành công.
- [ ] Lưu resource ID, owner, worker và fixture tạo tài nguyên.
- [ ] Dùng context manager, `finally` hoặc teardown tương đương.
- [ ] Cleanup có thể chạy nhiều lần mà không gây lỗi ngoài dự kiến.
- [ ] Không chia sẻ tài nguyên có trạng thái thay đổi giữa các worker nếu chưa cô lập.

**Sau run**

- [ ] Thu log và bằng chứng trước khi teardown.
- [ ] Kiểm kê tài nguyên theo run ID sau grace period hữu hạn.
- [ ] So sánh với baseline và allowlist.
- [ ] Ghi cleanup failure và orphan resource vào report.
- [ ] Xác minh tài nguyên được thu hồi trước khi đánh dấu cleanup hoàn tất.
- [ ] Chỉ janitor thu hồi tài nguyên đã xác minh owner và run hết hạn.

**Kiểm tra định kỳ**

- [ ] Chạy lặp suite trên cùng runner để tìm xu hướng tăng tài nguyên.
- [ ] Kiểm tra teardown khi setup lỗi, assertion fail, timeout và cancellation.
- [ ] Theo dõi orphan count, cleanup failure, resource age và disk/connection usage.
- [ ] Rà soát allowlist và TTL; loại bỏ ngoại lệ hết hạn.

Phát hiện rò rỉ tài nguyên cần bằng chứng về quyền sở hữu và vòng đời, không chỉ một con số tăng bất thường. Khi mọi tài nguyên tạm đều có run ID, cleanup được đăng ký ngay sau cấp phát, inventory được đối chiếu sau teardown và xu hướng được theo dõi qua nhiều run, nhóm có thể phát hiện sớm nguyên nhân, thu hồi đúng phạm vi và giữ cho test suite ổn định trong CI/CD.
