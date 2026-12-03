# Xóa dữ liệu tạm đúng lúc

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích tại sao **xóa dữ liệu tạm đúng thời điểm** là một biện pháp **minimized sharing**, giảm thời gian dữ liệu nhạy cảm xuất hiện ở những vùng và tiến trình không còn cần đến nó.
- Phân biệt **dữ liệu tạm**, **bản sao dẫn xuất**, **cache**, **artifact kết quả**, **log** và **bản sao lưu**; xác định loại nào cần xóa, loại nào cần giữ theo chính sách có thẩm quyền.
- Thiết kế vòng đời **tạo → sử dụng → công bố có kiểm soát → dọn dẹp → xác minh** cho file, object, thư mục, bộ nhớ đệm và công việc bất đồng bộ.
- Xác định **đúng lúc**: không giữ quá nhu cầu, không xóa khi job còn sử dụng, nhưng cũng không phụ thuộc duy nhất vào một nhánh `finally` có thể không chạy khi process bị dừng đột ngột.
- Hiểu giới hạn của thao tác xóa logic, `unlink`, TTL, xóa theo phiên bản, mã hóa và các khái niệm **secure erasure** trên SSD, snapshot, backup hoặc vùng lưu trữ phân tán.
- Thiết kế **owner, phạm vi tenant/job, expiry, janitor, quota, xử lý retry và đồng thời** để cleanup không xóa nhầm dữ liệu của chủ thể khác.
- Lập threat model, ma trận kiểm thử âm, fault injection và checklist nghiệm thu cho vòng đời dữ liệu tạm trước khi triển khai.

## 1. Vì sao dữ liệu tạm vẫn là tài sản phải bảo vệ?

Nhiều hệ thống đặt dữ liệu vào nơi lưu trữ tạm để xử lý: nhận tệp upload, giải nén một archive, chuyển đổi PDF, tạo ảnh thumbnail, xuất báo cáo ZIP, trích xuất nội dung, kiểm tra virus hoặc ghi kết quả trung gian cho một job. Tên gọi **temporary** chỉ diễn tả ý định sử dụng ngắn hạn; nó **không tự làm dữ liệu ít nhạy cảm hơn**.

Một hóa đơn chỉ nằm trong thư mục tạm vài giờ vẫn có thể chứa thông tin khách hàng, mã định danh, tài chính hoặc dữ liệu thuộc tenant khác. Nếu job kết thúc mà file còn nằm trong volume dùng chung, một tiến trình khác, operator, bản backup hoặc attacker có thể đọc được nó sau đó.

Theo nguyên tắc **minimized sharing**, cần giảm cả:

1. **Số người và workload được tiếp cận** dữ liệu tạm.
2. **Số nơi có bản sao** của dữ liệu.
3. **Số hành động được phép** trên bản sao đó.
4. **Thời gian** bản sao tồn tại và có thể truy cập.
5. **Khả năng dữ liệu lan sang** cache, log, backup, export và môi trường khác.

> **Quy tắc cốt lõi:** Dữ liệu tạm chỉ nên sống trong **khoảng thời gian ngắn nhất vẫn đáp ứng tính đúng đắn, khả năng phục hồi và nghĩa vụ lưu giữ của tác vụ**. Cleanup phải có người chịu trách nhiệm, điều kiện kích hoạt và bằng chứng kiểm chứng.

### Ví dụ mở đầu

Dịch vụ SaaS nhận file PDF của tenant A, tạo thumbnail rồi trả kết quả:

- **Thiết kế yếu:** lưu PDF ở `/mnt/shared/input.pdf`, thumbnail ở `/mnt/shared/preview.png`; chỉ xóa trên nhánh thành công, không có TTL hoặc kiểm tra quyền. Sau khi worker crash, file còn ở đó.
- **Thiết kế tốt hơn:** workspace riêng theo job, quyền đọc/ghi giới hạn, tên tài nguyên server cấp, cleanup khi công việc kết thúc, và một tiến trình đối soát phát hiện dữ liệu tạm mồ côi sau crash. Thumbnail cần lưu lâu hơn được **chuyển thành artifact có owner, quyền và retention riêng** trước khi workspace bị dọn.

Điều này làm rõ: **xóa đúng lúc không có nghĩa xóa tất cả ngay lập tức**. Cần biết kết quả nào đã được cam kết phục vụ hợp lệ và tệp trung gian nào không còn cần.

## 2. Phân biệt các lớp dữ liệu và thời gian sống

| Loại dữ liệu | Ví dụ | Khi nào thường hết nhu cầu tạm? | Rủi ro khi quên xử lý |
| --- | --- | --- | --- |
| **Upload staging** | PDF chưa kiểm tra/quét | Sau khi kết quả hợp lệ đã được chuyển sang nơi lưu chính hoặc bị từ chối | File chưa kiểm tra bị lộ/được phục vụ |
| **Processing scratch** | File giải nén, trang render, intermediate image | Khi bước xử lý dùng nó đã kết thúc | Job khác đọc/ghi, làm đầy đĩa |
| **Job workspace** | Thư mục chứa đầu vào/đầu ra riêng job | Sau khi job terminal và không còn reader hợp lệ | Lẫn dữ liệu khi retry/tái dùng tên |
| **Temporary export** | ZIP đang tạo, CSV đang xuất | Sau khi kết quả đã được công bố riêng tư hoặc job bị hủy | Bản sao dữ liệu nhiều tenant không được kiểm soát |
| **Session cache** | Dữ liệu tạm liên quan user và quyền | Theo TTL/thu hồi/phiên bản được định nghĩa | Dùng lại quyền hoặc thông tin đã hết hiệu lực |
| **Authorization cache** | Quyết định `ALLOW` / `DENY` | Khi policy, principal, resource/context thay đổi hoặc hết TTL | Truy cập sai quyền sau thu hồi |
| **Message/payload tạm** | Queue chứa tham chiếu job hoặc thông tin truyền tác vụ | Sau xử lý/ack theo ngữ nghĩa queue và retention | Bản copy còn trong DLQ, replay trái dự kiến |
| **Memory buffer** | Bytes của file, token, secret trong RAM | Khi thao tác không còn cần | Core dump, swap, trace hoặc đọc nhầm vùng nhớ |
| **Published artifact** | Báo cáo đã được cấp quyền tải | Theo retention của sản phẩm, không phải TTL scratch | Xóa sớm làm hỏng chức năng; giữ quá lâu tăng rủi ro |
| **Log/audit/backup** | Dấu vết sự kiện, snapshot dữ liệu | Theo chính sách riêng có căn cứ | Rò rỉ bản sao hoặc xóa sai bằng chứng cần giữ |

**Bài học phân loại:** Một file chỉ chuyển từ `/tmp` sang object storage chưa chắc đã “được xử lý xong”. Nếu nó vẫn là bản sao trung gian không có owner, scope hoặc retention, vấn đề chỉ được chuyển sang nơi khác.

### Từ ngữ cần phân biệt

- **Ephemeral:** dự kiến tồn tại ngắn hoặc phụ thuộc vòng đời process/pod; không đồng nghĩa tự xóa an toàn mọi byte.
- **TTL (time to live):** mốc hoặc khoảng hạn sử dụng; chỉ có hiệu lực nếu hệ thống thực thi expiration/cleanup tương ứng.
- **Retention:** thời gian phải hoặc được phép giữ dữ liệu theo nghiệp vụ/chính sách.
- **Deletion:** loại bỏ một tham chiếu, object hay bản ghi theo giao diện storage.
- **Purge:** xử lý dữ liệu theo chính sách sao cho bản sao đã biết không còn được truy cập như dữ liệu sống.
- **Secure erasure:** mục tiêu loại bỏ khả năng khôi phục nội dung theo mô hình đe dọa và công nghệ lưu trữ; **không được suy ra chỉ từ thao tác xóa file**.

## 3. “Đúng lúc” là một quyết định về an toàn và tính đúng đắn

Nếu xóa **quá muộn**, dữ liệu bị giữ không cần thiết. Nếu xóa **quá sớm**, job, người dùng hợp lệ hoặc cơ chế khôi phục có thể bị lỗi. Cần thiết kế bằng **điểm kết thúc nhu cầu sử dụng** chứ không đặt một hằng số “24 giờ” cho mọi loại file.

### Ma trận tình huống

| Tình huống | Điều kiện dọn dẹp phù hợp | Điều không nên làm |
| --- | --- | --- |
| Request đồng bộ hoàn thành | Sau khi đầu ra đã được xử lý theo contract, đóng reader và không còn dùng bản tạm | Xóa file trước khi response/consumer đọc xong |
| Validation hoặc quét thất bại | Dọn bản staging theo luồng xử lý từ chối; giữ metadata tối thiểu cần cho audit | Chuyển file chưa kiểm tra sang vùng công khai |
| Worker kết thúc thành công | Sau khi artifact chính đã ghi bền vững và publish state an toàn | Giữ toàn bộ workspace chỉ vì job đã `COMPLETED` |
| Job thất bại có thể retry | Quy định phần nào phải tái sử dụng, phần nào cần tạo mới; dọn khi job terminal hoặc hết thời hạn phục hồi | Xóa input duy nhất cần retry trước khi có nguồn dữ liệu đáng tin |
| Job bị hủy | Ngăn worker tiếp tục xuất, chờ/đồng bộ với thao tác còn hoạt động rồi cleanup | Xóa workspace của job khác vì trùng tên hoặc cùng tenant |
| Process/pod crash | Janitor quét trạng thái mồ côi sau khi xác minh không còn owner đang dùng | Tin `finally` luôn chạy hoặc xóa ngay khi lease timeout đơn lẻ |
| Session bị thu hồi | Token/authorization state không còn dùng theo cam kết hiệu lực; xóa bản cache tương ứng | Tiếp tục dùng `lastAllow` hoặc chấp nhận token do thiếu cache |
| Thời hạn pháp lý/retention áp dụng | Thực hiện chính sách lưu giữ rồi xóa đúng phạm vi, kể cả bản sao được quản lý | Tùy tiện xóa hồ sơ cần bảo quản hoặc để mặc dữ liệu mãi mãi |

### Hai đồng hồ khác nhau

Đôi khi cần phân biệt:

- **Thời hạn sử dụng (validity):** từ khi nào data/capability **không còn được phép dùng**.
- **Thời hạn dọn thực tế (cleanup deadline):** từ khi nào và trong giới hạn nào storage phải loại bỏ dữ liệu tạm.

Một session bị thu hồi phải bị từ chối theo chính sách hiệu lực **ngay cả khi record còn ở store chờ cleanup**. Không được nhầm “chưa xóa bytes” với “vẫn được cho phép”. Ngược lại, TTL đã qua nhưng backend chưa chạy janitor thì file vẫn có thể còn tồn tại nếu storage/IAM không chặn đường đọc.

## 4. Vòng đời dữ liệu tạm: tạo, xử lý, công bố, dọn và xác minh

Một thiết kế nên làm rõ trạng thái, owner và điều kiện chuyển trạng thái của từng artifact.

```mermaid
stateDiagram-v2
    [*] --> CREATED: Tạo workspace riêng
    CREATED --> PROCESSING: Bắt đầu job có quyền
    PROCESSING --> STAGED: Sinh output trung gian
    STAGED --> PUBLISHED: Xác minh và đưa artifact hợp lệ vào vùng riêng tư
    PROCESSING --> FAILED: Lỗi không thể tiếp tục
    STAGED --> FAILED: Validation/publish lỗi
    PROCESSING --> CANCELLED: Hủy có kiểm soát
    PUBLISHED --> CLEANUP_PENDING: Không còn phụ thuộc vào scratch
    FAILED --> CLEANUP_PENDING: Hết nhu cầu retry/giữ tạm
    CANCELLED --> CLEANUP_PENDING: Dừng writer và giải phóng lease
    CLEANUP_PENDING --> CLEANING: Claim dọn an toàn
    CLEANING --> DELETED: Dọn thành công, ghi evidence
    CLEANING --> CLEANUP_PENDING: Lỗi tạm thời, lên lịch lại
    DELETED --> [*]
```

Sơ đồ là **mô hình trạng thái tham khảo**, không bắt buộc mọi hệ thống phải có đúng từng trạng thái. Nó làm nổi bật ba điều:

1. **Artifact chính thức và scratch khác nhau.** Chỉ công bố dữ liệu đã qua guard; không trả đường dẫn vùng tạm như một download URL.
2. **Cleanup có thể thất bại.** Phải có cơ chế retry, giám sát và xác minh, không mặc định gọi hàm xóa là hoàn tất.
3. **Không xóa khi writer còn hoạt động.** Janitor phải phối hợp với job state/lease và kiểm soát tương tranh.

### Sơ đồ ranh giới dữ liệu

```mermaid
flowchart TD
    U["User / Tenant A"] --> API["Upload API: authn, authz, validation"]
    API --> S[("Staging riêng theo job")]
    API --> J[("Job store: owner, scope, expiry, generation")]
    J --> W["Worker với quyền tối thiểu"]
    W --> S
    W --> V{"Kết quả được phép công bố?"}
    V -->|"Có"| P[("Private published artifact")]
    V -->|"Không/lỗi"| F["Job failed / rejected"]
    V --> C["Cleanup request với resource ID"]
    F --> C
    C --> Q["Cleanup registry / reconciler"]
    Q -->|"Xác minh owner, state, generation"| S
    Q --> M["Audit: IDs, kết quả, lỗi; không log bytes"]
    P --> DL["Download API kiểm tra quyền"]
```

**Ranh giới tin cậy:** client được gửi dữ liệu nhưng không được quyết định đường xóa; API/worker phải lưu owner và scope ở nguồn server có thẩm quyền; cleanup chỉ nhận **ID tài nguyên đã đăng ký**, không nhận arbitrary path từ client.

## 5. Những loại bản sao thường bị quên khi xóa

Hệ thống có thể xóa file đầu vào nhưng dữ liệu vẫn còn ở những nơi khác. Cần lập **data-copy inventory** từ khi thiết kế.

| Nơi có bản sao | Khi nào có thể xuất hiện | Cần làm gì? |
| --- | --- | --- |
| HTTP reverse proxy | Buffer upload/download ra đĩa | Kiểm tra cấu hình buffer/temp directory, quyền và cleanup |
| Framework/runtime | Tệp multipart upload tạm | Đóng handle và kiểm tra vòng đời temporary upload |
| Worker filesystem | Giải nén, render, conversion scratch | Workspace riêng, try/finally và janitor |
| Object storage | Multipart parts, staging objects, object versions | Lifecycle/abort incomplete upload, kiểm tra versioning và policy |
| Cache | Nội dung PDF, thumbnail, quyết định quyền | TTL, invalidation, partition đúng tenant/quyền |
| CDN/browser | Preview/download được cache | Header/đường cấp quyền thích hợp, tránh cache nội dung private không kiểm soát |
| Database | BLOB hoặc record staging | State/TTL và truy vấn dọn dựa trên owner/generation |
| Queue/DLQ | Body event có thể chứa dữ liệu | Chỉ gửi ID khi có thể; retention/cleanup cho DLQ |
| Log/trace/APM | Path, token, signed URL hoặc content | Redaction và hạn chế field, retention riêng |
| Backup/snapshot | Ảnh chụp volume hoặc database | Lịch giữ/xóa theo chính sách, kiểm soát restore |
| Memory/swap/crash dump | Bytes/secret khi xử lý | Giảm số bản sao, thời gian sống và quyền debug/dump |
| Staging/test | Bản sao dữ liệu thật từ production | Ưu tiên dữ liệu giả/giảm nhạy cảm; quản trị retention |

**Không thể chứng minh xóa sạch chỉ vì** `Path.unlink()` **thành công** khi dữ liệu từng đi qua nhiều vùng lưu trữ. Cần định nghĩa phạm vi tuyên bố: “đã xóa object tạm khỏi vùng staging và không còn được API phục vụ” khác với “không thể khôi phục byte từ mọi snapshot và thiết bị”.

## 6. Thiết kế ownership và namespace cho dữ liệu tạm

Một workspace tạm nên được quản lý theo **job hoặc request có định danh server cấp**, không dùng filename nguyên gốc làm tên tài nguyên để phân tách giữa tenant.

### Mẫu phân vùng

```text
temporary-root/
  job-<opaque-random-id-A>/
    input.bin
    page-01.bin
    output.partial
  job-<opaque-random-id-B>/
    input.bin
    output.partial
```

Giữ các nguyên tắc:

- **Mỗi job có owner và scope:** tenant, actor, loại hành động, thời hạn và vùng lưu trữ.
- **Tên do server cấp:** đủ ngẫu nhiên, không trùng; filename do client đưa chỉ là metadata đã được chuẩn hóa, không được dùng làm đường dẫn.
- **Quyền thư mục hạn chế:** UID/GID, ACL và mount phù hợp; không coi tên ngẫu nhiên là phân quyền.
- **Không dùng chung state mutable:** không có `currentJob` hoặc `lastTempPath` toàn cục bị request khác thay.
- **Quota:** giới hạn kích thước, số file, thời gian CPU, số job đồng thời và dung lượng theo tenant.
- **Giới hạn đường xóa:** cleanup không nhận path tùy ý, chỉ xóa tài nguyên đã được server gắn ID/owner và kiểm chứng.
- **Không gian riêng giữa các cấp tin cậy:** job xử lý file không đáng tin có thể cần process/container/volume riêng với quyền tối thiểu.

### Không được coi mỗi thư mục riêng là isolation hoàn chỉnh

Nếu tất cả worker và API đều chạy cùng UID, có mount read/write toàn bộ `temporary-root`, các job vẫn **có khả năng** đọc dữ liệu của nhau ở mức OS. App-level access control và quyền máy/mount phải được kiểm tra thực tế. Với dữ liệu rất nhạy cảm hoặc parser không đáng tin, cân nhắc tách workload identity và filesystem namespace.

## 7. Cleanup trong request/process đồng bộ

Một cách giảm rủi ro phổ biến là dùng **API quản lý vòng đời theo scope**: context manager, `try/finally` hoặc cơ chế resource management tương đương. Điều này giúp tệp tạm được dọn khi thao tác kết thúc bình thường hoặc có exception được xử lý theo đường unwinding của ngôn ngữ.

### Ví dụ Python: thư mục tạm riêng của mỗi công việc

```python
from pathlib import Path
from tempfile import TemporaryDirectory


def convert_document(job_id: str, source_bytes: bytes, converter, publisher):
    # Ví dụ minh họa, không phải API production.
    # precondition: job_id và source_bytes đã được liên kết với
    # job được ủy quyền, và process có quyền OS tối thiểu.
    with TemporaryDirectory(prefix="document-job-") as temp_dir:
        workspace = Path(temp_dir)
        source = workspace / "source.bin"
        scratch = workspace / "converted.bin"

        # Workspace do tempfile tạo riêng; "xb" tránh ghi đè
        # một tệp đã tồn tại nếu giả định bị vi phạm.
        with source.open("xb") as writer:
            writer.write(source_bytes)

        converter.process(source_path=source, output_path=scratch)

        # Chỉ publish sau validation/authorization/state guard
        # được triển khai trong publisher và job workflow.
        artifact_ref = publisher.publish_private(
            job_id=job_id, data=scratch.read_bytes()
        )
        return artifact_ref
    # Context manager cố dọn workspace sau return hoặc exception.
```

**Lợi ích của ví dụ:** thư mục riêng được tạo qua API chuyên dụng; không đặt tên file theo input client; không giữ scratch sau khi hàm kết thúc bình thường; có chỗ rõ để kiểm soát công bố artifact.

**Các giới hạn cần nêu rõ:**

- `TemporaryDirectory` không thể bảo đảm cleanup khi máy mất nguồn, process bị kill không cho chạy handler, container/runtime bị hỏng hoặc ổ đĩa không phản hồi.
- Bên gọi `converter` hoặc `publisher` có thể tự tạo các bản sao **ngoài workspace**; chúng phải có vòng đời riêng.
- `source_bytes` và `scratch.read_bytes()` tạo bản sao trong RAM; không chứng minh dữ liệu được xóa khỏi bộ nhớ hay swap sau khi biến không còn tham chiếu.
- Một lời gọi `publisher.publish_private` phải đảm bảo artifact đã được lưu đúng quyền, đúng job và đúng trạng thái; tên phương thức **không tự bảo đảm** điều đó.
- Nếu kết quả cần được stream trả client hoặc được job khác đọc, **không được xóa nguồn trước khi consumer đã hoàn tất theo hợp đồng**.
- Trong môi trường thật cần giới hạn dung lượng và dùng streaming khi file lớn, kiểm tra quyền thư mục cha, đường symlink và cơ chế quản lý lỗi cleanup.

### Thứ tự thao tác phải đúng

Một luồng hợp lệ nên có trình tự:

```text
1. Xác minh actor + action + job scope.
2. Tạo workspace/job tạm được bảo vệ.
3. Ghi input và chạy xử lý trong giới hạn tài nguyên.
4. Kiểm tra output/trạng thái và ghi artifact private bền vững.
5. Chỉ sau khi artifact chính có quyền và trạng thái hợp lệ,
   cập nhật job thành trạng thái có thể phục vụ.
6. Đóng handle, hủy scratch và ghi nhận cleanup.
7. Đối soát lại những workspace không được xóa vì lỗi/crash.
```

Nếu bước 4 hoặc 5 lỗi, **không công bố output**. Nếu bước 6 lỗi, job cần mang trạng thái cleanup pending, giám sát và xử lý lại; không tự tuyên bố mọi dữ liệu tạm đã biến mất.

## 8. Tại sao `try/finally` vẫn chưa đủ?

Các tình huống sau có thể khiến cleanup inline không chạy hoặc không hoàn tất:

- Process bị terminate đột ngột, kernel panic, container bị xóa không theo shutdown logic.
- Host mất kết nối đến volume/network filesystem khi dọn.
- Cleanup đụng file còn đang mở hoặc gặp lỗi quyền/lock.
- Worker timeout nhưng một tiến trình con vẫn đang ghi file.
- Job được retry, trong khi lần chạy cũ chưa hoàn toàn dừng.
- API báo lỗi sau khi đã tạo tệp nhưng trước khi ghi registry.
- Dữ liệu có mặt ở multipart upload, cache, DLQ hoặc backup không nằm trong workspace.
- Giới hạn quota/dung lượng gây lỗi khi ghi metadata cleanup hoặc audit.

Đây là lý do cần kết hợp **cleanup trong scope** với **cơ chế đối soát nền có trạng thái bền vững** (*janitor/reconciler*), thay vì chỉ tin vào một callback khi kết thúc request.

### Hai tuyến dọn dẹp bổ sung nhau

| Tuyến | Khi chạy | Mục đích |
| --- | --- | --- |
| **Inline cleanup** | Khi request/job kết thúc trong điều kiện bình thường hoặc exception xử lý được | Rút ngắn thời gian tồn tại |
| **Reconciliation cleanup** | Theo lịch/quét hệ thống có điều kiện, sau crash hoặc khi inline cleanup lỗi | Xử lý tài nguyên mồ côi, lỗi tạm và lệch state |

Janitor **không được tự xóa toàn bộ thư mục chỉ vì “nó cũ hơn 1 giờ”** nếu không xác minh owner, trạng thái job và khả năng worker còn hoạt động. Ngược lại, janitor cũng không được bỏ qua file rác vô thời hạn chỉ vì job state chưa bao giờ chuyển sang terminal; cần **chính sách xử lý orphan** và bằng chứng không còn chủ thể hợp lệ sử dụng.

## 9. Đối soát cleanup trong hệ thống bất đồng bộ

Với pipeline PDF, có thể dùng **cleanup registry** ghi thông tin tối thiểu do server quản lý:

```yaml
# Schema minh họa cho một resource tạm, không phải cấu hình bắt buộc.
temporary_resource:
  id: "tmp-opaque-id"
  tenant_id: "tenant-A"
  job_id: "job-opaque-id"
  storage_ref: "internal-key-not-client-path"
  generation: 7
  state: "ACTIVE"
  created_at: "2026-12-03T02:00:00Z"
  eligible_after: null
  cleanup_lease_owner: null
  cleanup_attempts: 0
  retention_class: "short-lived-processing"
```

Registry phục vụ việc trả lời: **cái gì tồn tại, do ai tạo, ai sở hữu, còn được ai sử dụng, bao giờ đủ điều kiện dọn và đã dọn đến đâu**. Các trường như `storage_ref` phải do server tạo và kiểm soát, không lấy arbitrary path từ queue event.

### Trình tự janitor an toàn

1. Lấy các mục **đủ điều kiện**: job terminal hoặc orphan đã qua thủ tục xác minh; không có lease/reader còn hiệu lực theo mô hình.
2. Dùng một thao tác **claim có điều kiện** để chỉ một janitor sở hữu việc dọn trong khoảng thời gian xác định.
3. Đọc lại **tenant, job, storage reference và generation** có thẩm quyền.
4. Xóa **đúng tài nguyên** qua storage API có scope và điều kiện version/generation nếu được hỗ trợ.
5. Xác minh trạng thái xóa theo semantics của backend; lưu evidence tối thiểu.
6. Đánh dấu `DELETED` chỉ khi đã đạt điều kiện đã định; lỗi tạm phải retry có backoff, giới hạn và cảnh báo.
7. Không xóa nhật ký audit bắt buộc hoặc artifact chính chỉ vì chúng có cùng `job_id` với scratch.

### Pseudocode cho cleanup worker

```python
# PSEUDOCODE: registry/storage cung cấp các thao tác atomic thực tế.
def reconcile_temporary_resource(resource_id, registry, storage, now):
    record = registry.get_authoritative(resource_id)
    if record is None:
        return "NOT_FOUND"

    # Eligible phải xem job terminal, owner/lease/fencing và
    # thời điểm lưu giữ cho phép; không chỉ xem tuổi file.
    if not registry.is_safe_to_cleanup(record, at_time=now):
        return "NOT_ELIGIBLE"

    lease = registry.try_claim_cleanup(
        resource_id=record.id,
        expected_generation=record.generation,
        at_time=now,
    )
    if lease is None:
        return "ANOTHER_WORKER_OWNS_CLEANUP"

    try:
        # Chỉ xóa theo server-owned storage reference; backend
        # phải chặn xóa ngoài scope và kiểm tra generation.
        storage.delete_temporary(
            tenant_id=record.tenant_id,
            storage_ref=record.storage_ref,
            expected_generation=record.generation,
        )
        registry.mark_deleted_if_claim_matches(
            resource_id=record.id,
            cleanup_claim=lease,
        )
        return "DELETED"
    except TemporaryStorageError:
        registry.schedule_retry_if_claim_matches(
            resource_id=record.id,
            cleanup_claim=lease,
        )
        return "RETRY_PENDING"
```

**Đây là mô hình contract, không chạy nguyên trạng.** Các phương thức atomic, quyền storage, độ mới của job status, fencing token và idempotency phải được thiết kế theo backend thật. Một thao tác “xóa object thành công” có thể chỉ đặt delete marker nếu bucket bật versioning; khi đó `DELETED` trong registry phải được định nghĩa rõ để không đưa ra lời khẳng định sai.

### Race condition nguy hiểm

Worker A mất kết nối, lease hết hạn, janitor đánh dấu resource đủ điều kiện và bắt đầu xóa; ngay lúc đó worker A phục hồi và tiếp tục ghi vào workspace. Nếu chỉ dùng TTL mà không có **phối hợp trạng thái/fencing**, janitor có thể xóa dữ liệu worker còn dùng hoặc worker tạo lại file sau khi cleanup.

Hướng giảm rủi ro là **job generation và fencing token**, chuyển job sang trạng thái không thể tiếp tục trước khi cleanup, ngăn writer cũ thao tác tại storage theo token/điều kiện có hiệu lực, và thiết kế retry sinh workspace mới thay vì tái dùng thư mục không chắc trạng thái. Cơ chế cụ thể tùy job store và storage thực tế.

## 10. Xóa đúng tài nguyên: ngăn cleanup thành công cụ tấn công

Cleanup thường có quyền xóa rộng hơn worker xử lý dữ liệu. Nếu API `delete_temp(path)` nhận đường dẫn do user tự nhập và janitor chạy với quyền cao, attacker có thể cố yêu cầu xóa file của tenant khác hoặc tài sản không phải tạm.

### Những điều cần tránh

- Ghép `tenant_id` hoặc filename do client gửi thành đường dẫn rồi gọi xóa đệ quy.
- Cho phép queue message chứa `path_to_delete` mà worker tin ngay.
- Xóa theo prefix quá rộng như `tenant-A/` thay vì đúng ID và generation của object tạm.
- Dùng một cleanup service account có quyền xóa tất cả bucket production nếu chỉ cần xóa prefix staging.
- Theo symlink từ thư mục bị attacker sửa được tới dữ liệu ngoài workspace.
- Xóa một thư mục dựa vào tuổi file nhưng không kiểm tra job đang chạy.
- Đánh dấu `cleanup_success=true` khi thực tế vẫn còn object version hoặc bản sao được lưu theo chế độ khác.

### Phòng vệ đề xuất

| Ranh giới | Kiểm soát |
| --- | --- |
| API → registry | Chỉ nhận job/resource ID; kiểm tra caller được phép yêu cầu hủy job |
| Registry → janitor | Storage reference và owner từ nguồn có thẩm quyền |
| Janitor → filesystem | Thư mục gốc đáng tin, không đi theo đường do attacker thay; dùng cơ chế path/descriptor an toàn phù hợp OS |
| Janitor → object storage | IAM chỉ cho xóa tài nguyên staging trong scope; điều kiện version nếu có |
| Retry/concurrent delete | Claim/lease/fencing, thao tác idempotent, không xóa ID đã tái sử dụng |
| Audit | Ghi resource ID, generation, outcome, thời gian; không log nội dung nhạy cảm |

**Cảnh báo về `shutil.rmtree` và các hàm xóa đệ quy:** nếu đường dẫn hoặc các thành phần trong cây có thể bị tác nhân khác sửa trong lúc dọn, cần xem xét race/symlink theo nền tảng và triển khai được hỗ trợ. Không coi việc kiểm tra `path.startswith(root)` hay `resolve()` một lần là đủ trước một thao tác xóa kéo dài.

### Tên tài nguyên không được tái sử dụng tùy tiện

Nếu job J1 dùng `/tmp/result-123` rồi bị xóa, job J2 tái sử dụng đúng tên đó và một cleanup retry cũ của J1 chạy muộn, dữ liệu J2 có thể bị xóa. Dùng **ID/generation không tái sử dụng** và điều kiện xóa theo owner/version để phân biệt các đời của tài nguyên.

## 11. Semantics xóa trên filesystem: `unlink` không đồng nghĩa tẩy mọi byte

Trên hệ Unix-like, `unlink(path)` xóa một entry tên khỏi filesystem; dữ liệu có thể còn được một process đọc qua file descriptor đang mở. Nội dung cũng có thể xuất hiện ở snapshot, backup hoặc bộ nhớ đệm thiết bị.

Trên Windows, việc xóa một file đang mở tùy thuộc sharing mode, handle và semantics của API/filesystem. Không nên viết cleanup dựa trên giả định “xóa file đang mở luôn thành công” trên mọi hệ điều hành.

### Các trạng thái cần phân biệt

| Kiểm tra | Đang chứng minh điều gì? | **Không** chứng minh |
| --- | --- | --- |
| Đường dẫn không còn tồn tại | Không thể mở bằng tên đó qua cùng namespace và thời điểm | Không còn handle đang mở hoặc hardlink khác |
| API storage trả delete success | Backend đã nhận/áp dụng thao tác theo contract | Mọi version, replica, backup đã bị xóa vĩnh viễn |
| Không thể tải qua API | Chính sách truy cập/đường phục vụ không cấp dữ liệu | Không còn bản sao raw trên host hay backup |
| Volume bị unmount | Workload không còn mount volume đó | Dữ liệu nền đã bị hủy |
| `tmpfs`/memory volume bị dỡ | Dữ liệu không còn trong namespace của workload | Mọi dấu vết trong swap, dump hoặc memory đã không thể khôi phục |
| File bị ghi đè rồi xóa | Một lượng byte đã được ghi theo đường logic | Dữ liệu cũ trên SSD/wear leveling/snapshot không còn khôi phục được |

### Không tự xây “secure delete” bằng cách ghi đè

Trên SSD, copy-on-write filesystem, journaled filesystem, storage ảo, snapshot hoặc object storage, thao tác **ghi đè file N lần rồi xóa** không bảo đảm mọi bản sao vật lý trước đó đã bị ghi đè. Cơ chế **cryptographic erasure** có thể hỗ trợ giảm khả năng khôi phục nếu dữ liệu được mã hóa đúng từ đầu và khóa liên quan có thể bị hủy phù hợp; nhưng vẫn phải xét bản sao, khóa dự phòng, key wrapping, retention và cách triển khai.

Khi cần yêu cầu xóa không thể khôi phục hoặc có nghĩa vụ tuân thủ, phải xác định **tiêu chuẩn/chính sách và khả năng của nền tảng lưu trữ**, không suy ra từ việc một lệnh `rm` hay `del` trả thành công.

## 12. Container, Kubernetes và volume tạm

Trong container orchestration, “ephemeral” chỉ là thuộc tính vòng đời, không đồng nghĩa tự dọn an toàn theo mọi kịch bản.

### Ví dụ loại lưu trữ

| Nơi lưu | Điểm mạnh | Giới hạn cần kiểm tra |
| --- | --- | --- |
| Container writable layer | Tệp tạm dễ tạo | Dữ liệu sống theo container/runtime; dung lượng và log/snapshot vẫn cần xem |
| Kubernetes `emptyDir` | Workspace gắn với pod, thuận tiện cho job | Dữ liệu thường tồn tại trong vòng đời pod, có thể được nhiều container trong cùng pod truy cập |
| `emptyDir.medium: Memory` | Lưu vào vùng memory-backed phù hợp workload | Có thể ảnh hưởng giới hạn RAM; không phải bằng chứng tẩy sạch mọi bản sao trong swap/dump |
| PersistentVolume | Dữ liệu tồn tại vượt vòng đời pod | Cần owner, quyền mount, cleanup và retention độc lập |
| `hostPath` | Truy cập đường host | Có nguy cơ chia sẻ quá rộng và ảnh hưởng host; cần hạn chế đặc biệt |
| Object storage staging bucket | Dễ áp lifecycle/TTL và policy riêng | Có versioning, multipart, consistency, replication và backup cần xử lý |

### Manifest minh họa: workspace riêng của một pod

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: document-job-example
  namespace: processing
spec:
  automountServiceAccountToken: false
  restartPolicy: Never
  securityContext:
    runAsNonRoot: true
    runAsUser: 20001
    runAsGroup: 20001
  containers:
    - name: converter
      image: example.invalid/converter:reviewed-version
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          ephemeral-storage: "256Mi"
        limits:
          ephemeral-storage: "1Gi"
      volumeMounts:
        - name: scratch
          mountPath: /scratch
  volumes:
    - name: scratch
      emptyDir:
        sizeLimit: "1Gi"
```

Đây là ví dụ cấu hình **một phần**. `emptyDir` thường được dọn khi pod bị loại khỏi node theo semantics Kubernetes; nếu container restart trong cùng pod, dữ liệu có thể còn tồn tại. Nó **không có nghĩa tự động xóa ngay sau từng job**, không thay thế cleanup ứng dụng, và không đảm bảo file trên node không thể được khôi phục.

Giới hạn `ephemeral-storage` và `sizeLimit` giúp điều tiết dung lượng nhưng không thay quyền truy cập hoặc cleanup trong trường hợp parser tạo file nhạy cảm ở nơi khác. Nếu nhiều container trong pod cùng mount `scratch`, chúng chia sẻ nội dung; đánh giá UID/GID và quyền thực tế theo threat model.

### Thêm kiểm soát vận hành

- Mỗi job nhạy cảm nên có workspace/volume riêng phù hợp, tránh đồng tenant khác nhau dùng một đường mặc định.
- Cấu hình security context, quyền mount và quyền máy **giảm tối thiểu**.
- Có quota/tài nguyên cho file tạm, tránh một tenant làm đầy đĩa node.
- Có TTL cho job đã hoàn thành và chính sách dọn resource mồ côi.
- Không dựa vào preStop hook hoặc shutdown grace period như bảo đảm duy nhất khi node chết.
- Test restart container, xóa pod, failover và worker crash để xác minh dữ liệu/volume còn tồn tại tới đâu.

## 13. Object storage, versioning và multipart upload

Trên object storage, “xóa object” không nhất thiết đồng nghĩa “mọi version đã biến mất”. Điều này quan trọng với bucket bật **versioning**, **replication** hoặc chính sách **retention/object lock**.

### Những nơi cleanup có thể bỏ sót

1. **Current object:** key staging hiện tại.
2. **Noncurrent versions:** phiên bản cũ vẫn được lưu.
3. **Delete marker:** xóa theo key có thể tạo marker thay vì xóa bytes của tất cả version.
4. **Incomplete multipart uploads:** các phần upload chưa hoàn tất có thể tồn tại theo chính sách riêng.
5. **Replica/copy:** bản sao ở region khác hoặc bucket khác.
6. **Derived object:** thumbnail, preview, ZIP và file phân tích.
7. **Backup/archival:** bản lưu theo lớp storage hoặc cơ chế vận hành khác.

**Cách thiết kế:** dùng vùng staging/bucket/prefix có quyền riêng, quản lý object ID/generation, cấu hình lifecycle phù hợp **với từng loại bản sao**, và kiểm thử xóa trên chính cấu hình versioning/replication của môi trường. Lifecycle policy thường chạy theo cơ chế xử lý riêng của nhà cung cấp; **không coi đúng mốc TTL là thời điểm xóa vật lý tức thì** nếu nhà cung cấp không cam kết như vậy.

### Mô hình tối giản cho object tạm

```text
Staging:
  key = staging/<server-generated-job-id>/<opaque-object-id>
  owner = tenant + job
  access = only scoped worker/API
  lifecycle = cleanup when terminal + retry/reconcile
  maximum retention = policy-defined, enforceable target

Published:
  key = private-artifacts/<server-generated-artifact-id>
  owner = authorized recipient/tenant
  access = download only through approved policy/capability
  retention = product/business policy, separate from scratch
```

Nếu một object staging được **copy sang vùng published**, phải kiểm tra kết quả publish được tạo với quyền phù hợp **trước khi xóa** staging. Nếu publish thất bại, không được lộ một object “nửa công bố” hoặc mất dữ liệu cần retry ngoài chính sách.

## 14. Cache, session và dữ liệu tạm không nằm ở file

“Xóa dữ liệu tạm” bao gồm trạng thái lưu tạm trong Redis, bộ nhớ process, CDN và các cache truy vấn.

### Cache cần hai cơ chế riêng

- **Expiration:** TTL ngăn dùng dữ liệu ngoài cửa sổ hiệu lực được định nghĩa.
- **Invalidation:** khi quyền/owner/state đổi trước TTL, những cache entry liên quan có thể phải bị vô hiệu hóa hoặc buộc re-evaluate.

Ví dụ, một quyết định `ALLOW` bị cache trong 30 phút nhưng người dùng bị thu hồi quyền sau 2 phút. Nếu chính sách yêu cầu thu hồi nhanh hơn, TTL 30 phút là **không phù hợp**, dù entry sẽ “tự xóa sau này”.

### Phân biệt hết hiệu lực với loại bỏ vật lý

Một key Redis hết TTL **không được xem là bằng chứng mọi bản sao dữ liệu đã bị loại khỏi snapshot/AOF/backup hay RAM vật lý tại đúng thời điểm**. API phải từ chối sử dụng kết quả đã hết hạn hoặc sai scope, và vòng đời lưu trữ backend được kiểm soát riêng.

Cache key phải phản ánh các thuộc tính có ảnh hưởng tới nội dung/quyền: principal, tenant, action, resource, version, context hoặc policy state theo thiết kế. Một key `lastAllow:userA` có thể gây lộ dữ liệu người khác **ngay cả khi TTL chỉ vài giây**.

### Dữ liệu tạm trong memory

- Giảm tạo bản sao raw secret, token hoặc bytes nhạy cảm khi không cần.
- Không giữ mutable global `currentUser`, `lastToken` hoặc `currentTenant` giữa các request.
- Đừng để debug/trace/core dump ghi bytes nhạy cảm không cần thiết.
- Sử dụng API quản lý tài nguyên và hạn chế tuổi thọ buffer khi có thể.
- Không khẳng định garbage collector đã “xóa sạch RAM” khi một object hết tham chiếu.
- Với nhu cầu bảo vệ mạnh, cân nhắc KMS/HSM hoặc vùng thực thi có kiểm soát thay vì chuyển raw key giữa nhiều module.

## 15. TTL và retention: đặt chính sách theo lớp dữ liệu

Một bảng retention hữu ích cần ghi **vì sao giữ và ai chịu trách nhiệm**, không chỉ “dọn sau X ngày”.

| Lớp | Owner | Điều kiện không còn dùng | Cleanup target | Chế độ giữ khác cần xét |
| --- | --- | --- | --- | --- |
| Upload bị từ chối | Upload service | Validation/scan thất bại, không còn cần kiểm tra | Dọn sớm sau xử lý lỗi | Metadata tối thiểu nếu cần điều tra |
| Render scratch | Conversion worker | Consumer không còn dùng | Dọn ngay sau job; janitor nếu crash | Quota và orphan handling |
| Failed-job diagnostics | Job operator | Hết thời gian chẩn đoán được duyệt | Theo hạn ngắn có kiểm soát | Không giữ full sensitive input khi không cần |
| Export artifact | Document service | Hết thời hạn tải/retention sản phẩm | Thu hồi quyền rồi cleanup | Bản sao người nhận đã tải |
| Share capability | Grant service | Hết hạn hoặc bị thu hồi | Chặn sử dụng theo hợp đồng; dọn record sau | Audit event/consent history |
| Authz cache | Policy/cache service | Đổi quyền/state hoặc hết TTL | Invalidate theo hiệu lực | Cache snapshot/AOF |
| DLQ chứa payload | Messaging service | Hoàn tất xử lý retry/điều tra | Purge theo chính sách | Bản sao event/log |
| Backup | Data/operations owner | Hết retention của bản lưu | Lifecycle/rotation có thẩm quyền | Legal hold/khả năng restore |

Các mốc ở bảng là **điều kiện**, không phải một yêu cầu số giờ chung. Cần đặt SLO/retention cụ thể theo phân loại dữ liệu, nghiệp vụ và nghĩa vụ lưu giữ áp dụng, rồi kiểm tra hạ tầng có khả năng đáp ứng hay không.

### Đừng sửa retention bằng cách xóa quá tay

Nếu một sự cố đòi giữ bằng chứng hợp lệ hoặc hệ thống có hồ sơ phải lưu, cleanup không được tùy tiện xóa chúng để đạt chỉ số “0 file tạm”. Thay vào đó, **chuyển đúng đối tượng sang kho lưu có quyền và retention phù hợp**, tách khỏi workspace xử lý không còn cần.

## 16. Các mẫu lỗi bảo mật cần nhận diện

| Tình huống | Lỗi thiết kế | Hậu quả | Hướng khắc phục |
| --- | --- | --- | --- |
| Chỉ xóa sau success | Nhánh lỗi không có cleanup | File nhạy cảm tồn tại vô hạn | Context/finally + reconciler |
| Xóa theo tên chung `output.pdf` | Không có owner/generation | Job A xóa đầu ra job B | ID riêng và điều kiện version |
| Janitor xóa mọi thứ quá 60 phút | Không kiểm tra active writer/lease | Mất dữ liệu đang xử lý | Job state + fencing |
| Xóa dựa trên path từ client | Confused deputy/xóa tùy ý | Xóa file ngoài phạm vi | ID server cấp, storage scope |
| Dùng shared `/tmp` với mode rộng | Cross-user read/write | Đọc/đổi tệp tenant khác | Workspace riêng + ACL/UID |
| API trả link vào staging | Công bố dữ liệu trước guard | Truy cập file chưa scan | Private staging, publish có điều kiện |
| Object storage bật versioning | Xóa current key nhưng còn version | Bản cũ vẫn tồn tại | Version-aware lifecycle/kiểm thử |
| Cleanup error bị nuốt | Không có trạng thái retry/monitor | Leak kéo dài | Retry, deadline và cảnh báo |
| TTL hết nhưng authz cache vẫn được tin | Validity khác physical cleanup | Quyền bị thu hồi vẫn dùng | Invalidation/re-evaluation |
| Upload multipart bỏ dở | Không abort incomplete parts | Tốn lưu trữ và giữ bytes | Abort policy + reconcile |
| Token/signed URL ghi vào log | Cleanup file không đụng log | Bearer capability bị lộ | Redaction, log retention |
| Lưu backup của scratch | Sao lưu dữ liệu không cần thiết | Bản sao sống lâu | Exclude staging khi thích hợp, backup policy |
| Xóa thư mục khi job còn retry | Dọn quá sớm | Mất input duy nhất, retry lỗi | Tách input durable và scratch |
| Các worker cùng dùng quyền admin | Cleanup identity quá rộng | Một lỗi xóa nhiều tenant | IAM delete scope hẹp |

### Sai lầm về chỉ số

“Janitor đã xóa 10.000 file” không nói lên bao nhiêu file được xóa **đúng**. Có thể nó vừa xóa cả artifact đang dùng. Các chỉ số phải phản ánh **số tài nguyên quá hạn, tỷ lệ cleanup lỗi, độ trễ dọn, xóa nhầm/rollback và sự kiện cross-tenant**.

## 17. Threat modeling cho bài toán xóa dữ liệu tạm

Xét một nền tảng chuyển đổi tài liệu đa tenant. Tài sản gồm file gốc, bản giải nén, thumbnail, báo cáo, token tải và metadata. Chủ thể gồm user A, user B, API, worker, janitor, operator, backup service và attacker có thể điều khiển filename hoặc nội dung upload.

### Bảng đe dọa

| Kịch bản | Điểm tin cậy bị vượt | Hậu quả | Biện pháp |
| --- | --- | --- | --- |
| Worker A crash, file A còn trong shared volume | Job → filesystem | B hoặc workload khác đọc file A | Workspace riêng, ACL, orphan cleanup |
| User A yêu cầu xóa `../../tenant-B/...` | Client → cleanup API | Xóa dữ liệu B | Không nhận path, server-owned ID, validation + IAM |
| Symlink bị thay khi janitor xóa đệ quy | Workspace không tin → cleanup quyền cao | Xóa ngoài root | Không theo symlink/descriptor-safe theo OS, giảm quyền |
| Lease hết hạn nhưng worker còn sống | Reconciler → writer | Mất file đang dùng | Fencing, trạng thái terminal và kiểm tra hoạt động |
| Kết quả ZIP còn trong output temp | Worker → download | Lộ dữ liệu đã xuất | Publish private, cleanup scratch và artifact retention riêng |
| Versioned object không được dọn | Object storage | Dữ liệu cũ tồn tại | Lifecycle theo version và bản sao |
| Incomplete multipart upload | Client/API → storage | Bytes bị giữ vô thời hạn | Abort multipart theo policy |
| Admin debug tải workspace để điều tra | Operations → data | Sao chép dữ liệu ra laptop/log | Quy trình support có scope và retention |
| Cache preview không bị invalidated | API → cache | Còn trả data sau thu hồi | TTL/permission-aware invalidation |
| Janitor dùng admin quyền toàn bộ bucket | Cleanup service → storage | Blast radius lớn khi bị chiếm | Scope riêng theo staging/resource |
| Cleanup lỗi nhưng đánh dấu DELETED | State store → monitoring | Mất khả năng phát hiện orphan | Evidence, retry, reconcile |
| Một tenant làm đầy `/tmp` | Shared resource | Denial of service tenant khác | Quota, disk alerts, job isolation |

### Liên hệ nguyên tắc thiết kế an toàn

- **Minimized sharing:** giảm thời gian các file/bytes và credential cleanup có thể bị tiếp cận.
- **Least privilege:** worker và janitor chỉ được đọc/xóa resource cần thiết; không dùng tài khoản admin toàn hệ thống.
- **Secure defaults:** staging mặc định private, file chưa duyệt không có download URL.
- **Fail secure:** cleanup hoặc policy lỗi không đồng nghĩa file được công bố; trạng thái lỗi không tạo quyền.
- **Defense in depth:** app guard + OS/ACL/IAM + private storage + monitor + cleanup.
- **Complete mediation:** preview, download, export, worker và direct storage không bỏ qua quyền chỉ vì file đang nằm ở vùng tạm.
- **Least common mechanism:** không trộn workspace không cần thiết giữa nhiều tenant/job.
- **Economy of mechanism:** dùng API lifecycle rõ ràng và janitor thống nhất, không tạo nhiều script xóa tùy tiện không có owner.

## 18. Ma trận kiểm thử: xóa đúng lúc và không xóa nhầm

Dùng **dữ liệu giả** của ít nhất hai tenant, hai job chạy song song, một job retry, một process crash mô phỏng và một backend object storage có tính năng tương ứng môi trường.

| ID | Thử nghiệm | Kết quả an toàn mong đợi | Bằng chứng |
| --- | --- | --- | --- |
| D01 | Job thành công | Scratch được dọn sau khi artifact riêng tư đã sẵn sàng | Job DB + workspace + artifact |
| D02 | Conversion throw exception | Workspace được dọn hoặc đăng ký cleanup pending | Filesystem + registry |
| D03 | Process bị kill trước `finally` | Reconciler nhận diện và xử lý orphan | Registry + storage |
| D04 | Job A và B cùng tên file input | Không ghi đè/đọc chéo | Hash input/output theo job |
| D05 | User A yêu cầu cleanup resource B | Không xóa resource B | IAM + DB/storage state |
| D06 | Client gửi path traversal làm ID xóa | Không thể xóa ngoài scope | API + file state |
| D07 | Janitor gặp symlink độc hại | Không xóa tài sản ngoài workspace | File state trong sandbox thử |
| D08 | Lease timeout trong lúc writer còn chạy | Không xóa dữ liệu job đang hoạt động | Job state + fencing |
| D09 | Cleanup retry chạy sau khi ID đã tái sử dụng | Không xóa generation mới | Object version + registry |
| D10 | Storage delete trả lỗi tạm thời | Retry và cảnh báo, không đánh dấu hoàn tất giả | Registry + metrics |
| D11 | Published artifact được tạo rồi scratch xóa | Artifact vẫn tải đúng quyền | Download E2E |
| D12 | Validation thất bại | Không có bản staging công khai | API/storage policy |
| D13 | Xóa key ở bucket versioned | Các version được xử lý đúng policy | List versions/lifecycle |
| D14 | Multipart upload không hoàn tất | Có cleanup theo lifecycle | Multipart state |
| D15 | Cache quyền bị thu hồi trước TTL | Không trả ALLOW trái hiệu lực | Policy + cache + API |
| D16 | Người xem log truy cập | Không thấy raw token/URL bearer hoặc bytes | Redacted logs |
| D17 | Worker bị giới hạn vào job A | Không đọc/xóa staging B | IAM/ACL test |
| D18 | Tenant tạo nhiều file tạm | Quota giới hạn ảnh hưởng sang tenant khác | Disk/queue metrics |
| D19 | Pod/container restart | Hành vi dữ liệu phù hợp vòng đời đã định | Node/pod volume |
| D20 | Backup/replica chứa bản sao | Phạm vi giữ/xóa được ghi rõ, không báo xóa toàn bộ sai | Backup policy + evidence |

### Given–When–Then: ba tình huống tiêu biểu

```text
Given: Job J1 đã tạo workspace riêng và output chưa publish.
When: Worker lỗi khi xử lý tệp.
Then: API không trả output và cleanup được thực hiện hoặc đăng ký retry.
And: Không còn đường công khai tới bản staging.

Given: Job J2 đang xử lý và heartbeat/lease bị trễ.
When: Janitor quét thấy workspace cũ.
Then: Không xóa J2 chỉ vì tuổi file vượt ngưỡng.
And: Xóa chỉ được thực hiện sau khi job được xác minh đủ điều kiện.

Given: User A thuộc tenant A và biết ID tệp tạm của tenant B.
When: A gửi request cancel/cleanup hoặc payload chứa đường dẫn B.
Then: Hệ thống không xóa hoặc đọc resource B.
And: Log chỉ ghi metadata từ chối, không lộ bytes.
```

### Pseudocode kiểm thử tích hợp

```python
# Pseudocode: cần thay helper bằng implementation test của hệ thống.
def test_success_deletes_only_scratch(
    runner, job_a, staging, artifacts
):
    runner.complete(job_a)
    assert artifacts.is_private_and_available(job_a.output_id)
    assert not staging.exists_for_job(job_a.id)
    assert artifacts.owner(job_a.output_id) == job_a.tenant_id


def test_crash_then_reconcile_orphan(
    runner, janitor, job_a, staging, registry
):
    runner.crash_after_staging_write(job_a)
    assert staging.exists_for_job(job_a.id)

    registry.mark_verified_orphan_for_test(job_a.id)
    janitor.reconcile_once()

    assert not staging.exists_for_job(job_a.id)
    assert registry.cleanup_status(job_a.id) == "DELETED"


def test_cleanup_cannot_delete_other_tenant(
    cleanup_api, actor_a, temp_resource_b, staging
):
    response = cleanup_api.request_delete(
        actor=actor_a,
        resource_id=temp_resource_b.id,
    )
    assert response.is_denied()
    assert staging.exists(temp_resource_b.storage_ref)


def test_active_job_not_removed_by_age_only(
    janitor, active_job, staging, test_clock
):
    test_clock.advance_far_beyond_nominal_ttl()
    janitor.reconcile_once()

    assert staging.exists_for_job(active_job.id)
```

Các helper chỉ mang tính **minh họa**. Bộ test thực phải dùng lifecycle, lease và version thật, không tự gọi `mark_verified_orphan_for_test` trong production. Bằng chứng quan trọng là janitor **không xóa nhầm**, không chỉ số file đã được dọn.

## 19. Đo lường và giám sát cleanup

Không thể cải thiện vòng đời tạm nếu không biết tài nguyên nào còn tồn tại. Một hệ thống cần chỉ số không làm lộ nội dung:

- **Số workspace tạm đang active, cleanup pending và quá hạn** theo loại job/tenant (ở mức được phép quan sát).
- **Dung lượng scratch** và tốc độ tăng theo thời gian.
- **Cleanup latency:** thời gian từ khi đủ điều kiện dọn tới lúc xác minh hoàn tất.
- **Số lần cleanup retry**, nguyên nhân lỗi và thời gian chờ backoff.
- **Số orphan đã được xác minh**, tỉ lệ lỗi khi đối soát.
- **Số multipart upload chưa hoàn tất** và object version ngoài thời hạn mục tiêu.
- **Số job bị xóa nhầm/gián đoạn bởi cleanup** — một sự cố cần điều tra, không phải metric thành tích.
- **Sự kiện denied cross-tenant** trên cleanup API hoặc storage.
- **Retention exceptions** có owner, phạm vi, lý do và thời hạn rà soát.

### Đặt alert theo mức rủi ro

Ví dụ một file conversion scratch private có thể cần cảnh báo khi tồn tại quá lâu so với nhu cầu; một export artifact có retention dài hơn theo sản phẩm thì không thể dùng cùng threshold. Cảnh báo nên dựa trên **data class và lifecycle state**. Không tự động xóa mọi tài sản vượt threshold chỉ để dập alert khi chưa xác minh có đủ điều kiện.

### Evidence của một lần dọn

```yaml
# Event minh họa, không chứa dữ liệu tạm.
event_type: temporary-resource-cleanup
resource_id: tmp-opaque-id
job_id: job-opaque-id
tenant_ref: tenant-pseudonymous
generation: 7
trigger: terminal-job-reconciliation
started_at: "2026-12-03T03:00:00Z"
outcome: logical-deletion-verified
backend_scope: staging-only
storage_versions_considered: "per-policy"
cleanup_claim_id: claim-opaque-id
bytes_content_logged: false
```

Những trường này là **mẫu dữ liệu quan sát**, không phải bằng chứng xóa vật lý toàn bộ. Nếu kết quả chỉ là unlink hoặc xóa current key, tên outcome phải nói đúng điều đó. Tránh ghi path đầy đủ, signed URL hoặc nội dung file vào log trừ khi có nhu cầu được duyệt và kiểm soát.

## 20. Bài thực hành: pipeline PDF đa tenant

**Bối cảnh:** Hệ thống cho tenant A và B tải lên PDF. API lưu trực tiếp tại `/mnt/shared/{filename}`. Worker dùng tên file do client gửi, trích xuất ảnh ra `/mnt/shared/export/output.zip` rồi phát link tải. Khi job thành công, API gọi `delete(source)`. Nếu chuyển đổi lỗi, file không được dọn. Cronjob mỗi đêm xóa đệ quy mọi folder có modification time quá một giờ. Các worker cùng UID và cùng service account được quyền xóa toàn bucket. Object storage staging bật versioning; đôi lúc có multipart upload bỏ dở. Nhóm vận hành tuyên bố: “Đã xóa file sau success nên dữ liệu tạm không còn rủi ro.”

### Yêu cầu

1. **Liệt kê ít nhất mười vấn đề**, gồm arbitrary filename, shared UID/mount, phân quyền storage, file tạm sau failure, backup, artifact ZIP, cron quá rộng, writer còn active, versioning, multipart upload, thiếu quota và log.
2. **Vẽ vòng đời** cho input, scratch và artifact được công bố; xác định thời điểm **đủ điều kiện xóa** của mỗi loại.
3. **Thiết kế lại storage namespace:** mỗi job có ID server cấp, workspace riêng và owner/tenant; tên client chỉ là metadata.
4. **Thiết kế cleanup hai tuyến:** inline cleanup và janitor có registry, lease/fencing, retry và evidence; không nhận path xóa từ client.
5. **Giải thích vì sao không được dùng duy nhất “mtime quá một giờ”** làm điều kiện xóa khi có retry, job dài hoặc process bị đứt heartbeat.
6. **Đề xuất IAM/ACL theo least privilege:** worker chỉ thao tác trong scope xử lý; janitor chỉ xóa vùng staging; published artifacts không bị janitor xóa.
7. **Xây chính sách cho object version, incomplete multipart và backup**, phân biệt xóa logic với xóa không thể khôi phục.
8. **Viết ít nhất tám test âm**, gồm cleanup chéo tenant, path traversal, symlink, crash, retry trễ, writer đang chạy, storage delete lỗi, export chứa file B.
9. **Viết kế hoạch khôi phục an toàn** khi janitor xóa nhầm file: cô lập quyền/đường lỗi, ngừng xóa tự động liên quan, xác định phạm vi, khôi phục từ bản có thẩm quyền nếu được phép, không bật allow-all.
10. **Nêu rủi ro còn lại**: snapshots, ký ức RAM, quyền operator, credential bị chiếm hoặc đường preview khác chưa kiểm tra.

### Gợi ý hướng giải

- API không dùng filename client làm đường vật lý; đăng ký record theo `job_id` và tạo workspace riêng với quyền hạn chế.
- Phân biệt bản tạm và bản chính: artifact ZIP chưa được phép tải cho đến khi đã qua kiểm tra quyền, trạng thái và gắn owner.
- Inline cleanup rút ngắn tuổi tệp sau success/failure; janitor chỉ dọn orphan đã được xác minh và không có writer hợp lệ.
- Janitor dùng **ID/generation** để tránh xóa nhầm lần chạy mới; mỗi lệnh xóa chỉ tác động vùng staging mà IAM cho phép.
- Object versioning và multipart uploads cần chính sách riêng; `delete key` chưa chứng minh mọi version biến mất.
- Trên đường âm, test phải kiểm tra **bytes, file/objects, job state, IAM, registry và log**, không chỉ response.
- Việc xóa “đúng lúc” phải đi cùng giới hạn người được tiếp cận dữ liệu **trong suốt thời gian tồn tại**.

## 21. Những hiểu lầm thường gặp

**“Tạm nghĩa là không cần phân quyền.”** Sai. Dữ liệu nhạy cảm không tự mất độ nhạy khi đặt trong `/tmp`, `emptyDir` hay staging bucket.

**“Đã gọi `unlink` thành công tức là byte biến mất vĩnh viễn.”** Sai. File descriptor còn mở, hardlink, snapshot, backup và lớp lưu trữ vật lý có thể tồn tại theo những semantics khác.

**“Chỉ cần `finally` là đủ.”** Sai khi process bị kill hoặc mất nguồn; phải có reconcile/orphan handling cho dữ liệu có thể còn sau crash.

**“TTL luôn xóa ngay đúng giây hết hạn.”** Không nhất thiết. TTL thường điều khiển hiệu lực hoặc đủ điều kiện dọn; thời gian và mức đảm bảo xóa phụ thuộc backend.

**“Janitor xóa càng mạnh càng an toàn.”** Sai nếu nó có quyền quá rộng hoặc xóa nhầm tài sản còn hợp lệ. Cleanup cũng là hoạt động cần phân quyền, giao dịch và kiểm thử.

**“Đã xóa file nguồn thì dữ liệu không còn bản sao.”** Sai khi có thumbnail, ZIP, queue, cache, log, backup hoặc output đã công bố.

**“Dùng memory volume thì không cần suy nghĩ về dữ liệu sót.”** Không đủ. Cần xem swap, dump, vòng đời pod, quyền truy cập và bản sao do ứng dụng tạo.

**“Xóa ngay sau job thất bại luôn đúng.”** Có thể sai nếu retry cần input chưa có nguồn bền vững; hãy định nghĩa input durable và scratch tách nhau, giới hạn thời gian retry.

**“Mã hóa file rồi xóa file chính là crypto erasure.”** Không nhất thiết. Crypto erasure chỉ có ý nghĩa khi khóa và mọi bản sao liên quan được xử lý theo thiết kế có khả năng chứng minh.

## 22. Checklist xóa dữ liệu tạm đúng lúc

- [ ] Đã liệt kê tất cả loại dữ liệu tạm: upload staging, scratch, preview, cache, job payload, multipart parts, log, snapshot và backup.
- [ ] Tài sản nhạy cảm được phân loại, gắn owner, tenant, job, trạng thái, thời điểm và retention class có thẩm quyền.
- [ ] Có định nghĩa **đủ điều kiện xóa** theo nhu cầu sử dụng, không chỉ dựa vào tuổi tệp.
- [ ] Phân biệt scratch với published artifact, audit bắt buộc và bản lưu cần giữ.
- [ ] Dữ liệu staging mặc định private; không tạo link download khi chưa qua kiểm soát.
- [ ] Workspace/namespace do server cấp, không ghép arbitrary filename/path từ client thành nơi lưu/xóa.
- [ ] UID/GID, ACL, mount, IAM và quyền cleanup được giới hạn đúng phạm vi job/staging.
- [ ] Không có worker, controller hoặc janitor vô cớ có quyền đọc/xóa mọi tenant.
- [ ] Có inline cleanup trên các nhánh hoàn thành, từ chối, lỗi có thể xử lý và hủy.
- [ ] Có reconciler cho process crash, lỗi network/storage và orphan đã xác minh.
- [ ] Janitor kiểm tra job terminal/lease/fencing và version; không chỉ xóa theo `mtime`.
- [ ] Việc xóa có tính idempotent hoặc có điều kiện bảo vệ resource generation, không xóa nhầm ID tái sử dụng.
- [ ] Xóa nhầm/bị từ chối có log, alert và quy trình xử lý; lỗi cleanup không bị nuốt im lặng.
- [ ] Resource cần retry được tách khỏi scratch không cần; có giới hạn thời gian giữ input phù hợp.
- [ ] Không truyền raw path xóa hoặc `approved=true` từ queue/client làm nguồn quyền.
- [ ] Với object storage, đã xem versioning, delete marker, multipart, replication, lifecycle và retention.
- [ ] Với filesystem, đã xem file handle, symlink, hardlink, ACL, snapshot và giới hạn `unlink`.
- [ ] Với container/Kubernetes, đã xác minh hành vi `emptyDir`, restart, pod deletion, volume mount và quota thực tế.
- [ ] Với cache, đã phân biệt TTL và invalidation khi quyền hoặc trạng thái thay đổi.
- [ ] Với secret/buffer, đã giảm bản sao trong memory/log, không hứa zeroization không có bằng chứng.
- [ ] Có chính sách riêng cho backup, audit, published artifact và bản sao người nhận đã tải.
- [ ] Chỉ số theo dõi phân biệt **logical deletion** với **complete purge/secure erasure**; không thổi phồng mức bảo đảm.
- [ ] Có test dương cho xử lý hợp lệ và test âm cho cross-tenant, crash, cleanup race, symlink, retry, versioning, policy lỗi.
- [ ] Test quan sát DB, registry, storage, IAM, artifact, cache và logs, không chỉ status HTTP.
- [ ] Có owner, thời hạn khắc phục, chính sách lưu giữ và điều kiện review lại khi đổi storage/job/container/cloud provider.

## Kết luận

**Xóa dữ liệu tạm đúng lúc** là bước thiết yếu của **minimized sharing**: thu hẹp **thời gian và số nơi** dữ liệu nhạy cảm có thể bị tiếp cận, đồng thời không làm mất dữ liệu mà quy trình hợp lệ vẫn cần. Một thiết kế tốt phân loại dữ liệu theo vòng đời, dùng workspace riêng và quyền hạn chế, dọn ngay khi đủ điều kiện, có janitor đối soát sau crash, giới hạn phạm vi xóa bằng owner/generation và kiểm thử tác dụng phụ ở storage thực. Không nhầm `unlink`, TTL hay xóa key với bảo đảm xóa không thể khôi phục; bản sao, version, cache, backup và memory có ngữ nghĩa riêng. Kết hợp **least privilege, secure defaults, fail secure, complete mediation, isolation và defense in depth** giúp việc cleanup giảm bề mặt tấn công thay vì trở thành một nguồn mất dữ liệu hoặc leo thang đặc quyền mới.
