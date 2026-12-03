# Tái hiện lỗi và xác định điều kiện môi trường liên quan

## Mục tiêu học tập

Trong chương **Gỡ lỗi** thuộc **RUNTIME_FUNDAMENTALS — Tìm hiểu runtime độc lập với ngôn ngữ lập trình**, bài này giúp bạn:

1. Phân biệt quan sát thấy lỗi, tái hiện được lỗi và xác định được nguyên nhân.
2. Xác định các điều kiện môi trường có thể làm thay đổi hành vi của chương trình.
3. Thu thập bằng chứng đủ để một người khác có thể lặp lại tình huống lỗi.
4. Thiết kế phép thử có kiểm soát để phân biệt biến số liên quan với yếu tố trùng hợp.
5. Tạo môi trường tái hiện gần với môi trường xảy ra lỗi mà vẫn an toàn và có thể lặp lại.
6. Xử lý lỗi không ổn định, lỗi phụ thuộc thời gian, tải, concurrency và trạng thái tích lũy.
7. Thu nhỏ tình huống lỗi thành một reproducer đơn giản mà vẫn giữ điều kiện kích hoạt.
8. Ghi lại kết quả, artifact, cấu hình và giới hạn của kết luận điều tra.

> **Phạm vi:** Runtime trong module này là môi trường thực thi của **chương trình và phần mềm nói chung**, không thuộc riêng một ngôn ngữ lập trình. Môi trường liên quan có thể gồm executable, runtime, hệ điều hành, phần cứng, cấu hình, quyền, dữ liệu, filesystem, mạng, thời gian, tải và các dependency. Những nguyên tắc dưới đây áp dụng cho chương trình desktop, CLI, service, worker, job tự động, ứng dụng nhúng và phần mềm triển khai trên nhiều nền tảng.

## 1. Quan sát thấy lỗi chưa có nghĩa là đã tái hiện được lỗi

Khi người dùng báo “chương trình bị lỗi”, thông tin ban đầu thường chỉ mô tả một kết quả:

- Ứng dụng thoát bất thường.
- Một request trả về lỗi.
- Kết quả tính toán không đúng.
- Service bị treo hoặc mất kết nối.
- Job chạy lâu hơn bình thường.
- Lỗi chỉ xuất hiện trên một máy hoặc một phiên bản.

Đây là **triệu chứng (symptom)**. Triệu chứng giúp xác định điều gì cần điều tra, nhưng chưa mô tả đầy đủ điều kiện đã tạo ra nó.

Cần phân biệt ba mức:

| Mức | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Quan sát (observation)** | Có bằng chứng lỗi đã xảy ra | Log ghi nhận request timeout |
| **Tái hiện (reproduction)** | Có thể tạo lại lỗi bằng một chuỗi bước và điều kiện đã mô tả | Cùng artifact, input và cấu hình làm request timeout lặp lại |
| **Giải thích nguyên nhân (root-cause explanation)** | Xác định cơ chế khiến điều kiện đó tạo ra lỗi | Connection pool cạn vì một nhánh lỗi không release connection |

Một lỗi có thể tái hiện được mà nguyên nhân vẫn chưa rõ. Ngược lại, một giả thuyết nguyên nhân có thể hợp lý nhưng chưa được xác nhận bằng phép thử.

Mục tiêu ban đầu của debugging là chuyển một báo cáo mơ hồ thành một tình huống có thể quan sát, lặp lại và kiểm soát.

## 2. Reproducer cần mô tả những gì?

Một báo cáo có khả năng tái hiện nên trả lời:

1. Chương trình hoặc thành phần nào gặp lỗi?
2. Binary/package/version nào đã chạy?
3. Chạy trên hệ điều hành, kiến trúc và runtime nào?
4. Cấu hình và feature flag nào có hiệu lực?
5. Process chạy dưới identity và quyền nào?
6. Working directory, filesystem và dữ liệu đầu vào ra sao?
7. Dependency bên ngoài ở phiên bản và trạng thái nào?
8. Các bước hoặc trigger chính xác nào dẫn tới lỗi?
9. Lỗi xuất hiện ở bước nào và được nhận biết bằng dấu hiệu nào?
10. Tần suất tái hiện là bao nhiêu lần trên tổng số lần thử?
11. Có log, trace, dump, request ID hoặc artifact nào liên quan?
12. Điều kiện nào đã thay đổi giữa lần chạy thành công và thất bại?

Không phải lúc nào cũng có đủ câu trả lời ngay từ đầu. Hãy ghi rõ điều đã biết, điều chưa biết và cách thu thập phần còn thiếu; đừng tự điền giá trị bằng suy đoán.

## 3. Môi trường thực thi gồm nhiều lớp

Một chương trình không chạy trong khoảng trống. Kết quả có thể phụ thuộc nhiều lớp:

~~~mermaid
flowchart TD
    A["Chương trình / artifact"] --> B["Runtime và thư viện"]
    B --> C["Hệ điều hành và kernel"]
    C --> D["Phần cứng / thiết bị / hypervisor"]
    A --> E["Cấu hình và feature flags"]
    A --> F["Identity và permissions"]
    A --> G["Dữ liệu và trạng thái"]
    A --> H["Filesystem và working directory"]
    A --> I["Network và dependency bên ngoài"]
    A --> J["Thời gian, locale và timezone"]
    A --> K["Tải, concurrency và lịch thực thi"]
~~~

Các lớp này tương tác với nhau. Ví dụ, lỗi chỉ xuất hiện dưới tải cao có thể do một giới hạn file handle của hệ điều hành, nhưng trigger trực tiếp lại là cấu hình worker count quá lớn. Không nên chỉ nhìn một lớp rồi kết luận ngay.

## 4. Artifact và phiên bản chương trình

Trước tiên cần biết chính xác thứ gì đã chạy:

- Tên executable hoặc package.
- Phiên bản hiển thị và release channel.
- Commit/source revision nếu có.
- Build ID, UUID hoặc định danh tương ứng.
- Checksum của binary hoặc package.
- Kiến trúc mục tiêu và ABI.
- Phiên bản runtime và thư viện đi kèm.
- Cấu hình build như optimization, LTO, PGO hoặc feature flags.

Hai máy cùng báo phiên bản 3.2.0 vẫn có thể chạy artifact khác nhau nếu package, hotfix hoặc thành phần phụ thuộc đã thay đổi.

Khi có crash hoặc lỗi chỉ xuất hiện trên production, cần giữ đúng artifact thực tế đã chạy. Build lại từ cùng source không tự bảo đảm binary giống hệt.

### Phân biệt lỗi code với lỗi triển khai artifact

Nếu chỉ một máy gặp lỗi, hãy xác minh:

- Binary trên máy đó có đúng release không?
- Shared library/plugin có cùng phiên bản với phần còn lại không?
- Có file cũ trong thư mục triển khai hoặc cache không?
- Có bước post-processing, patch hoặc cấu hình khác không?
- Process có thực sự nạp module mà nhóm điều tra nghĩ nó đã nạp không?

Đừng kết luận “máy này có vấn đề” trước khi đối chiếu artifact.

## 5. Hệ điều hành, kernel, kiến trúc và runtime

Các điều kiện nền tảng có thể ảnh hưởng tới:

- System call và error code.
- Scheduler, thread và timer.
- Filesystem semantics.
- Socket, DNS, TLS và network stack.
- Memory mapping, page size và memory limit.
- Signal, exception và process lifecycle.
- ABI, alignment, instruction set và atomic operation.
- Driver, thiết bị và firmware.

Khi ghi nhận môi trường, nên lưu:

| Thành phần | Thông tin nên ghi |
| --- | --- |
| Hệ điều hành | Tên, phiên bản, edition hoặc distribution |
| Kernel | Phiên bản và cấu hình liên quan nếu cần |
| Kiến trúc | x86-64, ARM64 hoặc target cụ thể |
| Runtime | Tên và phiên bản runtime/VM |
| CPU | Model, số core và feature liên quan |
| Memory | RAM, memory limit hoặc container limit |
| Filesystem | Loại filesystem, mount option và dung lượng còn lại |
| Thiết bị | Model, driver và firmware nếu có liên quan |
| Virtualization | VM/container/hypervisor và giới hạn được áp dụng |

Chỉ thu thập chi tiết có liên quan tới giả thuyết đang kiểm tra. Một báo cáo không cần liệt kê toàn bộ phần cứng nếu lỗi rõ ràng chỉ phụ thuộc input parser.

## 6. Cấu hình, environment variable và feature flag

Cấu hình là một trong những nguyên nhân phổ biến khiến cùng chương trình hoạt động khác nhau.

Các giá trị có thể ảnh hưởng:

- Timeout.
- Số worker và concurrency limit.
- Kích thước buffer hoặc batch.
- Cache size và eviction policy.
- Endpoint, proxy và TLS options.
- Retry count và backoff.
- Chế độ tương thích.
- Feature flag.
- Đường dẫn file và thư mục dữ liệu.
- Log level và instrumentation.

Hãy ghi **giá trị hiệu lực sau khi resolve cấu hình**, không chỉ liệt kê tên file config. Giá trị cuối cùng có thể bị ghi đè bởi environment variable, command-line argument, remote configuration hoặc feature flag.

### Ghi cấu hình mà không lộ secret

Có thể ghi tên setting, trạng thái bật/tắt, miền giá trị và nguồn cấu hình. Với password, token, private key hoặc dữ liệu nhạy cảm:

- Không ghi giá trị thô vào log hoặc bug report.
- Có thể ghi rằng secret đã được cấp và loại credential/provider.
- Nếu cần đối chiếu, dùng identifier hoặc fingerprint được chính sách cho phép.
- Giới hạn người được xem cấu hình và artifact điều tra.

Không gửi nguyên file cấu hình production nếu file chứa credential hoặc dữ liệu cá nhân.

## 7. Identity, quyền và session

Một chương trình có thể chạy khác nhau tùy identity:

- Người dùng tương tác.
- Service account.
- Container/workload identity.
- Job runner identity.
- Tài khoản quản trị.

Identity ảnh hưởng quyền đọc/ghi file, truy cập network, mở port, đọc secret, dùng thiết bị và gọi system API.

Một lỗi “permission denied” có thể không tái hiện khi chạy bằng tài khoản quản trị vì môi trường kiểm tra đã bỏ qua điều kiện quyền thực tế.

Hãy tái hiện dưới identity gần với process gặp lỗi và ghi:

- User/service account hoặc loại workload identity.
- Nhóm/quyền liên quan.
- Quyền file và thư mục.
- Quyền network/device cần thiết.
- Session hoặc credential có tồn tại không.
- Token có hết hạn hoặc refresh thất bại không.

Không giải quyết lỗi bằng cách luôn chạy với quyền cao hơn. Trước tiên cần xác định thao tác nào bị từ chối và quyền tối thiểu nào cần có.

## 8. Working directory, filesystem và dữ liệu

Đường dẫn tương đối được diễn giải theo current working directory của process trong nhiều môi trường. CWD có thể khác giữa terminal, service manager, container và scheduler.

Ngoài CWD, cần xem:

- File có tồn tại và đúng phiên bản không?
- Quyền đọc/ghi có giống nhau không?
- Symlink có trỏ tới nơi khác không?
- Volume có được mount đúng không?
- Disk có đầy hoặc inode cạn không?
- File có bị lock bởi process khác không?
- Case sensitivity và path separator có khác nhau không?
- Dữ liệu có được tạo bởi phiên bản chương trình khác không?

### Dữ liệu đầu vào phải được kiểm soát

Nếu lỗi phụ thuộc dữ liệu, hãy giữ một mẫu tối thiểu có thể tái hiện và ghi:

- Kích thước và định dạng.
- Encoding.
- Số lượng record/phần tử.
- Giá trị biên hoặc cấu trúc bất thường.
- Phiên bản schema.
- Nguồn tạo dữ liệu và bước biến đổi.

Không dùng dữ liệu production nhạy cảm trong môi trường chia sẻ nếu chưa được phép. Có thể tạo dữ liệu tổng hợp giữ nguyên đặc điểm gây lỗi như kích thước, encoding hoặc quan hệ giữa các record.

## 9. Network và dependency bên ngoài

Một chương trình có thể phụ thuộc vào database, API, DNS, proxy, queue, object storage, identity provider hoặc dịch vụ khác.

Ghi nhận:

- Endpoint và môi trường (test/staging/production).
- DNS result hoặc service discovery result khi liên quan.
- Proxy và route.
- TLS/certificate chain và thời hạn.
- Timeout, retry và connection pool settings.
- Phiên bản protocol/API.
- Latency, error rate và trạng thái dependency tại thời điểm lỗi.
- Rate limit, quota và circuit breaker state.

### “Dependency đang hoạt động” chưa đủ

Một endpoint có thể trả lời ping nhưng API cần dùng vẫn lỗi. Database có thể reachable nhưng connection pool đã cạn. DNS có thể phân giải được nhưng một địa chỉ trong tập trả về bị lỗi.

Kiểm tra đúng thao tác mà chương trình thực hiện: mở kết nối, xác thực, truy vấn, gửi payload hoặc nhận response.

Không thử nghiệm bằng cách gây tải hoặc làm gián đoạn dependency production. Dùng môi trường kiểm thử hoặc phép đo read-only được cho phép.

## 10. Thời gian, timezone và locale

Một số lỗi chỉ xuất hiện tại một thời điểm hoặc với một định dạng địa phương:

- Job chạy đúng ranh giới ngày/tháng.
- Token hoặc certificate hết hạn.
- Daylight saving time làm giờ địa phương nhảy hoặc lặp.
- Lịch chạy bị trễ.
- Locale dùng dấu phẩy thay dấu chấm trong số thập phân.
- Collation hoặc quy tắc chữ hoa/thường khác.
- Encoding hoặc Unicode normalization khác.
- Đồng hồ hệ thống lệch giữa các máy.

Ghi lại:

- Timestamp có timezone hoặc UTC offset.
- System clock và tình trạng đồng bộ thời gian nếu liên quan.
- Timezone của process/container.
- Locale và encoding.
- Scheduled time so với actual start time.
- Deadline, timeout và thời gian còn lại.

### Phân biệt wall clock và monotonic clock

Wall clock biểu diễn thời gian lịch. Nó có thể được điều chỉnh bởi đồng bộ thời gian hoặc thay đổi cấu hình. Monotonic clock dùng để đo khoảng thời gian trôi qua và không nên bị hiểu như timestamp lịch.

Nếu lỗi liên quan timeout hoặc duration, cần biết chương trình dùng loại clock nào. Nếu liên quan ngày tháng hoặc lịch, cần ghi timezone và quy tắc lịch.

## 11. Tải, concurrency và trạng thái tích lũy

Một lỗi có thể chỉ xuất hiện khi:

- Nhiều request đồng thời.
- Queue đạt một kích thước nhất định.
- Một thread giữ lock quá lâu.
- Worker pool hết chỗ.
- Memory hoặc file handle gần quota.
- Cache đạt ngưỡng eviction.
- Một tác vụ kéo dài chạy đồng thời với shutdown.
- Nhiều job overlap.

Không chỉ ghi “lỗi xảy ra khi tải cao”. Hãy ghi tải có thể đo:

- Request/second.
- Số concurrent request.
- Queue depth.
- Worker active/idle.
- CPU và memory utilization.
- Connection pool in-use/idle.
- Lock wait hoặc operation latency.
- Số lần retry và timeout.

### Lỗi phụ thuộc trạng thái tích lũy

Một lỗi có thể không xuất hiện ở lần chạy đầu mà chỉ sau hàng nghìn chu kỳ do:

- Resource leak.
- Counter overflow.
- Cache tăng không giới hạn.
- State machine bị kẹt.
- Timer hoặc subscription bị đăng ký lặp.
- Queue tích tụ công việc cũ.

Với loại lỗi này, reproducer cần mô tả số vòng lặp, thứ tự thao tác và trạng thái ban đầu, không chỉ một input đơn lẻ.

## 12. Thu thập bằng chứng trước khi thay đổi môi trường

Khi lỗi vừa xảy ra, hãy thu thập thông tin trước khi restart, deploy lại hoặc xóa dữ liệu chẩn đoán nếu việc đó an toàn và được phép.

Evidence có thể gồm:

- Timestamp và timezone.
- Release/artifact identity.
- Process ID, thread ID và host/container identity.
- Log có correlation/request/job ID.
- Stack trace, exception hoặc error code.
- Crash dump/core dump/minidump.
- Module list và build IDs.
- Runtime/OS/config metadata.
- Resource metrics và dependency health.
- Input tối thiểu hoặc hash/identifier của input.
- Bước thao tác dẫn tới lỗi.

Một số bằng chứng chỉ tồn tại trong thời gian ngắn. Crash dump có thể bị rotation; log có thể bị ghi đè; container ephemeral có thể bị xóa sau khi job kết thúc.

### Không làm thay đổi hiện trường một cách vô tình

Restart process có thể xóa memory state và worker state. Xóa cache có thể làm biến mất lỗi. Thêm logging dày có thể thay đổi timing và che race condition.

Nếu cần restart để khôi phục dịch vụ, hãy thu thập evidence khả thi trước và ghi lại thời điểm cũng như thao tác đã thực hiện. Ưu tiên khôi phục an toàn khi dịch vụ đang ảnh hưởng người dùng.

## 13. Xác định tỷ lệ tái hiện

Không phải lỗi nào cũng xuất hiện mỗi lần. Ghi số lần thử thành công và thất bại:

~~~text
Attempts: 20
Failures: 7
Observed reproduction rate: 7/20 = 35%
~~~

Tỷ lệ này chỉ mô tả các lần thử trong điều kiện đã ghi. Nó không phải xác suất phổ quát của lỗi.

Ghi thêm:

- Thời gian mỗi lần thử.
- Khoảng nghỉ giữa các lần.
- Số process/host tham gia.
- Input và seed.
- Tải nền.
- Trạng thái cache/pool.
- Thứ tự chạy.

Nếu lỗi chỉ xuất hiện một lần trong 100 lần, cần nhiều lần thử hơn hoặc thiết kế điều kiện kích hoạt rõ hơn trước khi kết luận một thay đổi đã sửa lỗi.

## 14. Thay đổi một biến số có kiểm soát

Khi có nhiều khác biệt giữa máy lỗi và máy không lỗi, không thay tất cả cùng lúc. Chọn một giả thuyết và thay đổi biến số liên quan trong khi giữ các yếu tố khác cố định.

Ví dụ, nếu nghi ngờ CWD:

1. Dùng cùng binary, identity, config và input.
2. Chạy với CWD như môi trường đang hoạt động.
3. Chạy lại với CWD đã biết là hoạt động.
4. So sánh đường dẫn được resolve và kết quả.

Nếu kết quả thay đổi ổn định, CWD là yếu tố liên quan. Vẫn cần xác định cơ chế cụ thể, chẳng hạn file nào được tìm thấy hoặc bị bỏ sót.

### Bảng giả thuyết

| Giả thuyết | Biến số cần kiểm tra | Bằng chứng ủng hộ | Bằng chứng bác bỏ |
| --- | --- | --- | --- |
| CWD sai | Working directory | Đường dẫn resolve khác | Cùng đường dẫn và kết quả ở cả hai CWD |
| Thiếu quyền | Identity/permissions | Operation nhận permission error | Cùng identity/quyền nhưng lỗi vẫn như cũ |
| Timeout quá thấp | Timeout/latency | Lỗi tương quan với duration vượt ngưỡng | Tăng timeout không thay đổi kết quả |
| Resource leak | Outstanding handles | Count tăng qua từng chu kỳ | Count ổn định và cleanup cân bằng |
| Race condition | Concurrency/timing | Lỗi tăng khi chạy đồng thời | Lỗi tái hiện giống nhau trong chạy đơn luồng |

Không phải lúc nào chỉ thay một biến số là đủ. Các biến có thể tương tác; khi đó cần thiết kế ma trận thử nghiệm nhỏ hoặc phép thử factorial có chủ đích.

## 15. So sánh môi trường bằng ma trận

Khi lỗi chỉ xuất hiện ở một môi trường, hãy lập ma trận để nhìn thấy khác biệt:

| Điều kiện | Máy phát triển | Staging | Production |
| --- | --- | --- | --- |
| Artifact identity | Ghi cụ thể | Ghi cụ thể | Ghi cụ thể |
| OS/runtime | Version | Version | Version |
| Identity | User | Service account | Service account |
| CWD | Workspace | Deploy directory | Deploy directory |
| Config | Dev config | Staging config | Production config |
| Dependency | Test endpoint | Staging endpoint | Production endpoint |
| Data | Synthetic | Representative | Actual workload |
| Concurrency | Low | Controlled | Observed |
| Resource limits | Local | Staging quota | Production quota |

Không cần điền tất cả nếu không liên quan. Mục đích là xác định khác biệt nào có thể ảnh hưởng tới lỗi và ưu tiên kiểm tra.

### Tránh kết luận từ một cặp máy

Nếu máy A lỗi và máy B không lỗi, nhưng hai máy khác nhau ở 15 điều kiện, chưa thể biết điều kiện nào gây lỗi. Tái tạo một môi trường đối chứng hoặc thay đổi từng biến số có kiểm soát sẽ cung cấp bằng chứng tốt hơn.

## 16. Tạo môi trường tái hiện an toàn

Có thể dùng VM, container, test environment hoặc thiết bị lab để tái hiện một phần môi trường production.

Các thành phần nên cố định:

- Artifact chính xác hoặc artifact tương đương đã xác minh.
- Runtime và dependency versions.
- Config không chứa secret production.
- Identity với quyền phù hợp nhưng giới hạn.
- Dataset đã khử nhạy cảm hoặc dữ liệu tổng hợp.
- Network mock/staging.
- Resource limit gần với môi trường đích.
- Timezone/locale và clock behavior cần kiểm tra.

### Container không tái tạo toàn bộ hệ thống

Container có thể cố định user space, package và cấu hình process, nhưng vẫn chia sẻ kernel với host. Driver, CPU, filesystem mount, network policy và resource limit có thể khác.

Nếu lỗi phụ thuộc kernel, driver, hardware hoặc scheduler, container đơn thuần có thể không tái hiện được. Khi đó cần VM, thiết bị hoặc môi trường kiểm thử gần với nền tảng thực tế hơn.

### Không sao chép production một cách thiếu kiểm soát

Không đưa nguyên secret, dữ liệu cá nhân hoặc dữ liệu nhạy cảm vào môi trường chia sẻ. Hãy tạo dữ liệu tổng hợp hoặc khử định danh, giới hạn quyền truy cập và xóa artifact tạm theo policy.

## 17. Minimal reproducer

**Minimal reproducer** là ví dụ nhỏ nhất vẫn tái hiện được lỗi và giữ lại những điều kiện cần thiết.

Quy trình thu nhỏ:

1. Bắt đầu từ chuỗi bước đầy đủ đã gây lỗi.
2. Loại bỏ một bước hoặc thành phần không nghi ngờ.
3. Chạy lại đủ số lần cần thiết.
4. Nếu lỗi vẫn xuất hiện, giữ thay đổi và tiếp tục thu nhỏ.
5. Nếu lỗi biến mất, khôi phục bước vừa loại và ghi nhận dependency.
6. Thay input lớn bằng input nhỏ hơn nhưng vẫn giữ đặc điểm kích hoạt.
7. Giảm concurrency hoặc thời gian nếu vẫn giữ được lỗi.
8. Lặp lại với artifact và môi trường đã cố định.

### Không thu nhỏ mất điều kiện kích hoạt

Một lỗi race có thể biến mất nếu thêm log hoặc chạy debugger. Một lỗi memory có thể biến mất khi layout thay đổi. Một lỗi timeout có thể biến mất nếu giảm tải.

Khi thu nhỏ, hãy giữ lại:

- Thứ tự thao tác.
- Mức concurrency tối thiểu gây lỗi.
- Timing hoặc deadline liên quan.
- Trạng thái ban đầu.
- Artifact và config cần thiết.

Nếu không thể tạo reproducer ổn định, hãy lưu một bộ replay gồm input, event timeline, log và environment snapshot để điều tra tiếp.

## 18. Lỗi không ổn định (intermittent failures)

Intermittent failure là lỗi không xuất hiện ở mọi lần chạy dù các bước có vẻ giống nhau.

Nguyên nhân có thể gồm:

- Race condition.
- Scheduling hoặc timing.
- Network jitter.
- Resource exhaustion tạm thời.
- Dependency không ổn định.
- Dữ liệu hoặc trạng thái nền thay đổi.
- Retry và overlap.
- Clock drift hoặc expiration.

Với loại lỗi này:

- Ghi tỷ lệ lỗi và số lần thử.
- Thu thập timestamp và correlation ID.
- Theo dõi concurrency, queue, lock và resource metrics.
- Dùng deterministic seed nếu randomness có tham gia.
- Ghi event timeline thay vì chỉ log một thông báo cuối.
- Thử tải có kiểm soát và thay đổi timing có chủ đích.

Không kết luận “đã sửa” chỉ vì lỗi không xuất hiện trong vài lần chạy sau thay đổi.

## 19. Lỗi phụ thuộc race và timing

Race condition có thể phụ thuộc thứ tự thực thi giữa thread hoặc process. Thêm logging, breakpoint hoặc chạy chậm có thể làm thay đổi lịch chạy và khiến lỗi biến mất.

Các cách điều tra:

- Ghi timestamp/sequence number cho sự kiện quan trọng.
- Ghi thread ID và operation ID.
- Theo dõi lock wait, queue depth và active operation count.
- Dùng concurrency sanitizer hoặc race detector khi phù hợp.
- Tạo test có barrier để ép một thứ tự cụ thể.
- Lặp với nhiều mức concurrency.
- Thu thập dump khi trạng thái bị kẹt.

### Không dùng sleep như một bằng chứng sửa race

Thêm một khoảng sleep có thể làm lỗi ít xuất hiện hơn nhưng không bảo đảm quan hệ đồng bộ đúng. Cần xác định invariant và primitive synchronization thực sự cần thiết.

## 20. Lỗi phụ thuộc tải và giới hạn

Một chương trình có thể chạy tốt với 10 request nhưng lỗi ở 1.000 request do:

- Queue đầy.
- Pool cạn.
- File descriptor đạt quota.
- Memory tăng liên tục.
- CPU saturation làm timeout.
- Rate limit từ dependency.
- Lock contention hoặc thread starvation.

Hãy tăng tải theo từng mức và ghi:

- Offered load và completed throughput.
- Latency distribution.
- Error/timeout rate.
- Resource utilization.
- Queue/pool state.
- Retry count.
- Thời gian phục hồi sau khi giảm tải.

Nếu lỗi chỉ xuất hiện sau thời gian dài, kiểm tra leak và trạng thái tích lũy, không chỉ peak utilization tại một thời điểm.

## 21. Dùng logging, tracing và metrics đúng cách

### Logging

Log nên ghi sự kiện đủ cụ thể để biết chương trình đã làm gì:

- Startup/config resolved.
- Dependency connection.
- Resource acquire/release.
- Request/job start và finish.
- Retry/cancellation.
- State transition.
- Error code và context.
- Shutdown phase.

Không ghi secret hoặc payload nhạy cảm. Dùng correlation ID để nối log của nhiều thành phần.

### Distributed tracing

Trace giúp theo dõi một request/job qua nhiều process hoặc service. Span có thể ghi dependency, duration, status và retry. Điều này hữu ích khi lỗi xuất hiện do latency hoặc tương tác giữa nhiều thành phần.

### Metrics

Metrics giúp nhận biết xu hướng và điều kiện kích hoạt:

- CPU/memory.
- Request rate và error rate.
- Queue depth.
- Connection pool utilization.
- Active worker.
- Retry/timeout count.
- Resource count.

Log cho biết sự kiện cụ thể; trace nối đường đi; metric cho biết xu hướng. Kết hợp cả ba giúp tái dựng bối cảnh tốt hơn.

## 22. Debugger và instrumentation có thể thay đổi lỗi

Debugger, profiler, sanitizer và logging có thể thay đổi:

- Timing và thread scheduling.
- Memory layout.
- Register allocation.
- Optimization decisions.
- I/O buffering.
- Process lifetime.

Đây là hiện tượng thường được gọi là **Heisenbug**: lỗi thay đổi hoặc biến mất khi quan sát bằng công cụ.

Nếu lỗi chỉ xuất hiện ở production:

- Giữ release artifact và symbol tương ứng.
- Dùng sampling hoặc telemetry có overhead thấp khi phù hợp.
- Thu thập dump sau sự cố thay vì luôn attach debugger.
- Dùng instrumentation có kiểm soát ở staging.
- So sánh hành vi trước và sau khi bật công cụ.

Không loại bỏ debugger hoặc sanitizer khỏi mọi phép thử; chỉ cần ghi rõ công cụ có thể làm thay đổi điều kiện và dùng nhiều cách quan sát bổ sung.

## 23. Dùng seed, clock và dependency giả lập

Một số lỗi dễ tái hiện hơn nếu kiểm soát nguồn biến thiên:

- Random seed.
- Clock/time provider.
- Network response.
- Retry delay.
- Scheduler/event ordering.
- Input generator.

Trong test, có thể inject clock hoặc random generator để tạo cùng chuỗi sự kiện. Có thể dùng mock server hoặc fake dependency để tái tạo response cụ thể.

Tuy nhiên, mock không luôn tái hiện latency, failure mode hoặc semantics của dependency thật. Sau khi xác nhận logic với mock, vẫn cần kiểm tra trên staging hoặc môi trường tương đương nếu lỗi phụ thuộc network/protocol.

## 24. Phân biệt tương quan và nguyên nhân

Hai điều kiện cùng xuất hiện không chứng minh một điều kiện gây ra điều kiện kia.

Ví dụ:

- Lỗi chỉ xuất hiện trên host có memory thấp.
- Host đó đồng thời dùng runtime cũ hơn và tải cao hơn.

Chưa thể kết luận memory thấp là nguyên nhân. Có thể runtime cũ gây tăng memory, hoặc tải cao tạo ra cả hai triệu chứng.

Một giả thuyết tốt cần:

1. Nêu cơ chế có thể giải thích triệu chứng.
2. Chỉ ra biến số có thể quan sát.
3. Dự đoán kết quả nếu giả thuyết đúng.
4. Nêu phép thử có thể bác bỏ giả thuyết.
5. Được kiểm tra trong điều kiện kiểm soát.

### Thử nghiệm đối chứng

Nếu nghi ngờ một biến cấu hình:

- Giữ artifact, input và môi trường cố định.
- Thử giá trị hiện tại.
- Thử một giá trị thay thế có lý do.
- Lặp lại nhiều lần.
- Đo kết quả định lượng.
- Kiểm tra không có biến số khác thay đổi cùng lúc.

Nếu nhiều biến có tương tác, hãy ghi ma trận thử nghiệm và phân tích kết quả thay vì diễn giải một lần chạy đơn lẻ.

## 25. Quy trình điều tra từ báo cáo tới reproducer

~~~mermaid
flowchart TD
    A["Nhận báo cáo lỗi"] --> B["Ghi triệu chứng và tác động"]
    B --> C["Thu thập artifact và environment"]
    C --> D["Thu thập log / dump / input / timeline"]
    D --> E["Tạo lần chạy đối chứng"]
    E --> F{"Tái hiện được?"}
    F -->|Chưa| G["Bổ sung biến số và tăng quan sát"]
    G --> E
    F -->|Rồi| H["Lập giả thuyết nguyên nhân"]
    H --> I["Thử nghiệm có kiểm soát"]
    I --> J{"Bằng chứng ủng hộ?"}
    J -->|Không| H
    J -->|Có| K["Thu nhỏ reproducer"]
    K --> L["Lưu bằng chứng và điều kiện tái hiện"]
~~~

Trình tự thực tế có thể lặp lại giữa thu thập evidence, tái hiện và thử giả thuyết. Không cần đợi biết mọi chi tiết mới bắt đầu một phép thử an toàn, nhưng phải ghi lại điều kiện của mỗi lần chạy.

## 26. Mẫu ghi nhận lỗi

Một mẫu báo cáo có thể dùng:

~~~text
Summary:
  Mô tả ngắn triệu chứng.

Impact:
  Thành phần/người dùng bị ảnh hưởng.

Artifact:
  Version, build ID, checksum, architecture.

Environment:
  OS, kernel, runtime, host/container.

Identity and permissions:
  User/service account, quyền liên quan.

Configuration:
  Giá trị hiệu lực, feature flags, timeout, limits.
  Secret được lược bỏ hoặc tham chiếu an toàn.

Dependencies:
  Endpoint/service version, trạng thái và latency.

Input and initial state:
  Dataset/seed/record ID, trạng thái ban đầu.

Steps to reproduce:
  1. ...
  2. ...
  3. ...

Expected result:
  Hành vi mong đợi.

Actual result:
  Hành vi quan sát được, error code và timestamp.

Reproduction rate:
  Số lần lỗi / tổng số lần thử.

Evidence:
  Log, trace, dump, metrics, module identities.

Known differences:
  Khác biệt giữa môi trường lỗi và môi trường đối chứng.

Hypotheses and experiments:
  Giả thuyết, biến số, kết quả và điều chưa xác định.
~~~

Không phải mọi lỗi cần mọi trường. Hãy giữ các trường liên quan và đánh dấu rõ trường chưa biết.

## 27. Khi chưa thể tái hiện

Không phải lỗi production nào cũng tái hiện được ngay. Có thể thiếu:

- Input gốc.
- Trạng thái hệ thống tại thời điểm lỗi.
- Dependency đã thay đổi.
- Timing hoặc concurrency chính xác.
- Artifact cũ.
- Quyền truy cập vào host hoặc dump.
- Điều kiện phần cứng/driver cụ thể.

Trong trường hợp này:

1. Ghi lại điều đã quan sát và mức độ tin cậy.
2. Lưu artifact, log và metadata còn có.
3. Thêm telemetry có mục tiêu cho lần xảy ra tiếp theo.
4. Xác định dữ liệu nào có thể thu thập an toàn.
5. Tạo staging test cho các giả thuyết chính.
6. Không tuyên bố đã tìm ra nguyên nhân nếu chỉ có tương quan.

Một lỗi chưa tái hiện được vẫn có thể được điều tra có hệ thống. Kết quả đúng lúc này là nêu rõ giới hạn bằng chứng và cải thiện khả năng quan sát.

## 28. Ví dụ thực tế

### Ví dụ A — Service không tìm thấy file cấu hình

Trên terminal, chương trình chạy từ thư mục dự án nên tìm thấy config/app.conf. Khi service manager khởi chạy, CWD là thư mục hệ thống khác nên đường dẫn tương đối không còn trỏ tới file đó.

Reproducer: giữ nguyên binary, identity và config, chỉ thay CWD. Ghi lại resolved path và kết quả mở file. Hướng sửa là dùng đường dẫn cấu hình tường minh hoặc xác định base directory rõ.

### Ví dụ B — Lỗi chỉ xuất hiện dưới tải cao

Một service chạy bình thường ở tải thấp nhưng timeout khi có nhiều request đồng thời. Metrics cho thấy connection pool luôn đầy và thời gian acquire tăng. Log cho thấy một nhánh xử lý lỗi không release connection.

Reproducer: tạo tải có kiểm soát, theo dõi pool utilization và lặp chu kỳ request gây lỗi. Khi số outstanding connection tăng theo số lỗi, giả thuyết resource leak có bằng chứng mạnh hơn.

### Ví dụ C — Job tự động chạy trùng

Một job được retry sau khi runner timeout. Lần đầu đã ghi dữ liệu vào hệ thống đích nhưng chưa ghi nhận completion. Lần thứ hai tạo bản ghi trùng.

Reproducer: mô phỏng mất xác nhận sau side effect rồi để scheduler retry. Kiểm tra operation ID và deduplication. Điều kiện cần giữ là thời điểm mất kết nối và trạng thái của hệ thống đích.

### Ví dụ D — Lỗi chỉ xuất hiện ở một timezone

Một báo cáo được tạo theo ngày địa phương. Job chạy gần nửa đêm và dùng timezone khác giữa host. Một số record bị đưa vào ngày trước hoặc ngày sau.

Reproducer: cố định dataset, timezone, timestamp và clock provider; so sánh UTC với timezone triển khai. Ghi rõ scheduled time và actual start time.

### Ví dụ E — Race biến mất khi bật debugger

Hai thread cập nhật state dùng chung. Khi attach debugger, thread chạy chậm hơn và lỗi không xuất hiện. Log sequence cho thấy một thread có thể giải phóng object trước khi thread kia đọc.

Reproducer: dùng barrier trong test để ép thứ tự, thêm sequence number và chạy race detector khi phù hợp. Sleep tùy tiện không chứng minh đã sửa race.

### Ví dụ F — Lỗi không tái hiện trong container

Ứng dụng crash trên máy có driver thiết bị cụ thể nhưng chạy bình thường trong container trên máy phát triển. Container dùng kernel và driver của host khác nên không tái tạo điều kiện thiết bị.

Reproducer cần VM hoặc thiết bị lab có cùng driver/firmware, hoặc mock ở ranh giới thiết bị nếu đang kiểm tra phần logic không phụ thuộc hardware.

## 29. Nguyên tắc thực hành

1. **Tách triệu chứng khỏi nguyên nhân:** ghi điều quan sát được trước khi giải thích.
2. **Ghi artifact identity:** version hiển thị chưa đủ; lưu build ID/checksum và module versions.
3. **Ghi môi trường có liên quan:** OS, runtime, identity, CWD, config, dependency, time và load.
4. **Thu thập evidence sớm:** log, trace, dump, module list và input trước khi state bị mất nếu an toàn.
5. **Giữ bí mật:** khử secret và dữ liệu nhạy cảm khỏi bug report/reproducer.
6. **Đo tỷ lệ tái hiện:** ghi số lần thử, thời gian và điều kiện nền.
7. **Thử một biến số có kiểm soát:** nêu giả thuyết và dự đoán trước khi chạy.
8. **Dùng ma trận môi trường:** phân biệt khác biệt thực sự thay vì đoán theo tên máy.
9. **Tạo môi trường gần đích:** chọn container, VM hoặc thiết bị theo lớp phụ thuộc.
10. **Thu nhỏ nhưng giữ trigger:** không loại bỏ timing, concurrency hoặc trạng thái tích lũy cần thiết.
11. **Dùng observability phù hợp:** log cho sự kiện, trace cho đường đi, metrics cho xu hướng.
12. **Nhận biết Heisenbug:** instrumentation có thể thay đổi timing và layout.
13. **Kiểm tra giả thuyết có thể bị bác bỏ:** tương quan đơn thuần chưa chứng minh nguyên nhân.
14. **Ghi rõ phần chưa biết:** không tuyên bố chắc chắn khi bằng chứng còn thiếu.
15. **Lưu reproducer và artifact bất biến:** để người khác có thể kiểm tra lại kết quả.

## 30. Bài tập tự kiểm tra

**Câu 1.** Quan sát lỗi khác tái hiện lỗi như thế nào?

**Gợi ý trả lời:** Quan sát chỉ xác nhận triệu chứng đã xảy ra; tái hiện cần một chuỗi bước và điều kiện có thể lặp lại để tạo cùng triệu chứng.

**Câu 2.** Vì sao cùng version hiển thị chưa đủ để kết luận hai máy chạy cùng artifact?

**Gợi ý trả lời:** Binary, plugin, dependency, hotfix hoặc bước post-processing có thể khác; cần build identity hoặc checksum.

**Câu 3.** Vì sao cần ghi current working directory?

**Gợi ý trả lời:** Đường dẫn tương đối thường được resolve theo CWD; terminal, service và scheduler có thể khởi chạy process từ thư mục khác.

**Câu 4.** Vì sao không nên ghi nguyên secret vào bug report?

**Gợi ý trả lời:** Bug report và artifact điều tra có thể được chia sẻ rộng; secret có thể bị lộ hoặc lưu lâu hơn vòng đời credential.

**Câu 5.** Khi lỗi chỉ xuất hiện dưới tải cao, nên đo những gì?

**Gợi ý trả lời:** Request rate, concurrency, queue depth, pool utilization, CPU/memory, latency, retry và resource count.

**Câu 6.** Vì sao thêm sleep không phải bằng chứng sửa race condition?

**Gợi ý trả lời:** Sleep chỉ thay đổi timing và có thể làm race ít xuất hiện; nó không bảo đảm invariant hoặc đồng bộ đúng.

**Câu 7.** Container có tái tạo mọi điều kiện của máy production không?

**Gợi ý trả lời:** Không. Container thường chia sẻ kernel host và phụ thuộc driver, filesystem mount, network policy và hardware.

**Câu 8.** Minimal reproducer cần giữ điều gì?

**Gợi ý trả lời:** Artifact, input, trạng thái ban đầu, thứ tự thao tác và điều kiện timing/concurrency cần thiết để lỗi còn xuất hiện.

**Câu 9.** Nếu chưa thể tái hiện lỗi, kết quả điều tra nên ghi gì?

**Gợi ý trả lời:** Triệu chứng, evidence còn có, điều kiện chưa biết, giới hạn kết luận và telemetry cần bổ sung cho lần tiếp theo.

## 31. Ghi nhớ

Muốn gỡ lỗi có hệ thống, hãy chuyển báo cáo triệu chứng thành một tình huống có thể lặp lại. Tình huống đó cần xác định **artifact, runtime, hệ điều hành, cấu hình, identity, dữ liệu, dependency, thời gian, tải và thứ tự thao tác** ở mức đủ để giải thích hành vi.

Thu thập log, trace, dump và metadata trước khi thay đổi hiện trường nếu an toàn; sau đó lập giả thuyết có thể kiểm tra, thay đổi biến số có kiểm soát và thu nhỏ thành minimal reproducer. Lỗi không ổn định cần được đo bằng tỷ lệ tái hiện và event timeline; lỗi chưa tái hiện được cần ghi rõ giới hạn bằng chứng. **Không đồng nhất tương quan với nguyên nhân và không tuyên bố đã sửa chỉ vì lỗi tạm thời biến mất.**
