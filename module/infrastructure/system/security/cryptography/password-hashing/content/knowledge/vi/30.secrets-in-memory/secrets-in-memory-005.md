# Core dump: bảo vệ mật khẩu và secret khi tiến trình gặp sự cố

Một dịch vụ xác thực có thể làm đúng mọi bước lưu mật khẩu: sinh **salt ngẫu nhiên riêng**, dùng **Argon2id** hoặc thuật toán password hashing phù hợp, lưu chuỗi verifier thay vì mật khẩu bản rõ và áp dụng chi phí tính toán chống dò đoán ngoại tuyến. Tuy nhiên, trong một thời điểm ngắn khi người dùng đăng nhập, máy chủ vẫn phải **nhận và xử lý mật khẩu ứng viên ở bộ nhớ** để kiểm tra nó có khớp với verifier đã lưu không.

Nếu tiến trình đột ngột dừng và hạ tầng tạo **core dump**, một phần đáng kể trạng thái bộ nhớ của tiến trình có thể được ghi xuống tệp. Tùy cấu hình và thời điểm xảy ra lỗi, bản ghi đó **có thể chứa mật khẩu vừa nhập, pepper, khóa API, reset token, session token hoặc dữ liệu xác thực khác**. Nó không còn chỉ là tệp chẩn đoán lỗi: đó có thể là **một bản sao dữ liệu bí mật** nằm ngoài cơ sở dữ liệu và cơ chế phân quyền dự kiến.

**Core dump** trong bài này là ảnh chụp trạng thái tiến trình, thường được hệ điều hành hoặc trình xử lý sự cố tạo khi tiến trình gặp lỗi nghiêm trọng. Không nhầm nó với bản sao password hash trong CSDL, file log thông thường, hoặc việc đối thủ thử đoán mật khẩu ngoại tuyến. Chủ đề nằm trong chương **Secret và bộ nhớ** của module password hashing: làm thế nào để mật khẩu và các bí mật khác không bị phát tán qua công cụ chẩn đoán và vòng đời bộ nhớ.

Mục tiêu là hiểu rủi ro, thiết kế lớp phòng vệ trên **ứng dụng, tiến trình, hệ điều hành, container và nền tảng quan sát**, kiểm tra cấu hình có hiệu lực và có quy trình xử lý khi dump bị tạo hoặc bị gửi ra ngoài. Không có một lệnh duy nhất bảo đảm rằng mọi bí mật sẽ không bao giờ rời bộ nhớ.

## 1. Core dump là gì?

Một **core dump** (trên Unix/Linux) thường là bản ghi dữ liệu giúp gỡ lỗi tiến trình tại thời điểm crash: vùng bộ nhớ được chọn, thông tin thread, thanh ghi CPU và metadata khác. Trình debug có thể sử dụng nó để điều tra lỗi truy cập bộ nhớ, deadlock hoặc lỗi thư viện native.

Một số đặc điểm quan trọng:

| Đặc điểm | Ý nghĩa bảo mật |
| --- | --- |
| Được tạo khi tiến trình gặp một số loại lỗi hoặc bởi công cụ chẩn đoán | Không nhất thiết người dùng chủ động lưu bí mật, nhưng dữ liệu vẫn có thể bị ghi ra disk |
| Có thể chứa dữ liệu của **heap, stack và các mapping** theo chính sách dump | Không giới hạn ở dòng code gây lỗi; mật khẩu từng được xử lý có thể còn trong vùng nhớ |
| Có thể chứa **các byte không còn được ứng dụng xem là đang sử dụng** | Giải phóng object không đồng nghĩa toàn bộ byte đã bị xóa |
| Dung lượng có thể lớn | Tăng rủi ro sao chép qua backup, artifact CI, hệ thống log hoặc volume lưu trữ |
| Định dạng và mức độ chi tiết phụ thuộc OS, handler và cấu hình | Tên “crash dump” không bảo đảm tệp chứa mọi bộ nhớ, cũng không bảo đảm nó vô hại |
| Có thể được thu thập tự động | Không thể chỉ kiểm tra thư mục ứng dụng rồi kết luận không có dump |

**Không phải mọi lần crash đều tạo core dump.** Hệ điều hành có thể không cho tạo, giới hạn kích thước, thay đổi định dạng, chuyển dữ liệu tới một handler hoặc thu thập một phần khác nhau. Ngược lại, một môi trường có thể tự tạo dump theo chính sách chẩn đoán ngay cả khi ứng dụng không chủ động mở tệp.

### Tại sao tệp phục vụ debug có thể trở thành dữ liệu nhạy cảm?

Tại một thời điểm xử lý đăng nhập, tiến trình có thể đồng thời nắm:

- Mật khẩu ứng viên vừa nhận qua TLS đã được giải mã trong ứng dụng.
- Bản sao chuỗi sau decode JSON, chuẩn hóa Unicode hoặc chuyển sang UTF-8.
- Password verifier trong CSDL, gồm thuật toán, salt và tham số chi phí.
- **Pepper** hoặc khóa HMAC nếu dịch vụ có cơ chế bảo vệ bổ sung và đang sử dụng nó.
- Reset token, MFA challenge/secret, session token hoặc refresh token đang được tạo hoặc xác minh.
- Credentials kết nối CSDL, secret manager và dịch vụ nội bộ.
- Dữ liệu request, email, account ID, quyền truy cập, thông tin cấu hình và kết quả tra cứu.

Mức độ xuất hiện của từng dữ liệu phụ thuộc kiến trúc. **Không thể khẳng định một dump cụ thể chắc chắn chứa mật khẩu bản rõ** khi chưa điều tra; nhưng về threat model phải coi dump từ tiến trình xử lý xác thực là **có khả năng chứa secret**.

## 2. Core dump khác log, stack trace và heap dump thế nào?

Cần phân biệt các loại artifact để chọn chính sách bảo vệ đúng:

| Artifact | Thường chứa gì? | Nguy cơ |
| --- | --- | --- |
| **Core dump** | Trạng thái bộ nhớ/CPU của tiến trình theo chính sách OS | Có thể chứa byte của mật khẩu, pepper, token trong heap/stack |
| **Minidump / crash dump** | Tập con hoặc toàn bộ dữ liệu tiến trình tùy công cụ | Tùy loại dump có thể chứa vùng nhớ, biến hoặc chuỗi nhạy cảm |
| **Heap dump** | Đối tượng và nội dung heap ở một runtime quản lý bộ nhớ | Chuỗi mật khẩu/token có thể còn trong các object hoặc buffer |
| **Stack trace** | Đường gọi hàm, file/line và đôi khi giá trị tham số | Tài liệu chẩn đoán có thể lộ request body hoặc local variables nếu cấu hình thu thập |
| **Application log** | Dữ liệu do code hoặc middleware ghi | Log request body/exception nhạy cảm có thể gây lộ secret dù không có dump |
| **Memory snapshot / debugger capture** | Bộ nhớ được chụp bằng công cụ giám sát hoặc debug | Có thể tương đương hoặc rộng hơn core dump về dữ liệu bị lấy |
| **Swap / hibernation image** | Trang bộ nhớ được hệ điều hành ghi vào vùng lưu trữ | Kênh lưu tạm bí mật khác với core dump, cần biện pháp bổ sung |

**Tắt core dump không tự tắt heap dump, APM chụp biến cục bộ, crash reporting của runtime, debugger do quản trị viên chạy hoặc swap.** Phải kiểm kê từng đường tạo artifact trong kiến trúc thực tế.

Một stack trace không bao gồm toàn bộ RAM vẫn có thể nguy hiểm nếu logger tự chèn `password`, `Authorization` hoặc nội dung request. Ngược lại, một core dump có thể chứa nhiều dữ liệu hơn phần log thể hiện. Không nên xử lý các loại artifact này như tệp công khai chỉ vì chúng dùng để debug.

## 3. Mô hình đe dọa: ai có thể đọc dump?

Không phải chỉ kẻ tấn công bên ngoài mới là mối quan tâm. Một người hoặc dịch vụ được cấp quyền đọc artifact debug có thể vô tình có **quyền xem dữ liệu vượt quá mục đích công việc**.

| Đối tượng/kênh | Kịch bản rủi ro | Lớp bảo vệ phù hợp |
| --- | --- | --- |
| Người truy cập host/volume không đúng quyền | Đọc tệp core ở thư mục chia sẻ hoặc volume lưu lâu | Quyền filesystem, phân tách tài khoản, bảo vệ host |
| Hệ thống crash reporting SaaS | Tự upload dump có mật khẩu hoặc khóa | Cấu hình thu thập, lọc dữ liệu, thỏa thuận xử lý dữ liệu và giới hạn retention |
| CI/CD và artifact pipeline | Tải dump lên artifact lưu lâu hoặc đính kèm ticket | Loại khỏi artifact mặc định, kiểm soát upload và truy cập |
| Backup và snapshot disk | Sao chép tệp dump chưa được xử lý | Chính sách backup/retention và mã hóa phù hợp |
| Nhân viên hỗ trợ hoặc nhà thầu | Nhận tệp dump để điều tra bug | Tối thiểu quyền, phê duyệt, kiểm kê và kênh chia sẻ an toàn |
| Container/orchestrator | Dump nằm trên host hoặc trong volume ngoài dự kiến | Hiểu cấu hình host, pod, runtime và đường ghi |
| Đối thủ có quyền truy cập host cao | Thu thập dump hoặc chụp RAM trực tiếp | Harden host, phân quyền, giám sát; chấp nhận giới hạn khi OS đã bị chiếm |

Nếu **host hoặc kernel có đặc quyền cao đã bị chiếm**, cấu hình tắt core dump không thể bảo đảm đối thủ không đọc được RAM bằng những con đường khác. Core dump hardening là **defense in depth**, không thay thế bảo mật host, quản lý đặc quyền hoặc tách secret ở nơi được thiết kế.

## 4. Vì sao password hashing không giải quyết nguy cơ này?

Password hashing là biện pháp bảo vệ **bản ghi lưu lâu dài**. Khi người dùng đăng nhập, ứng dụng vẫn cần xử lý mật khẩu ứng viên:

```mermaid
flowchart TD
    A[Người dùng gửi mật khẩu qua TLS] --> B[Request parser giữ password trong RAM]
    B --> C[Chính sách encoding và giới hạn đầu vào]
    C --> D[Thư viện Argon2id / bcrypt / scrypt / PBKDF2]
    E[(DB lưu verifier: salt + cost + hash)] --> D
    F[Secret manager nếu có pepper] --> D
    D --> G[Khớp hoặc không khớp]
    H[Tiến trình crash hoặc bị chụp bộ nhớ] -. Có thể xảy ra .-> B
    H -. Có thể xảy ra .-> D
    H --> I[(Core/crash dump ngoài kho dữ liệu tài khoản)]
    I --> J[Phải bảo vệ quyền, lưu giữ và phân phối]
```

**Lưu ý:** Argon2id có tham số memory cost, ví dụ `m=65536` KiB ≈ **64 MiB** vùng làm việc theo cấu hình, nhưng không có nghĩa 64 MiB đó là mật khẩu bản rõ. Rủi ro thực tế đến từ **mọi vùng nhớ mà ứng dụng hoặc thư viện đang/đã sử dụng**. Không suy ra rằng tăng memory cost khiến password luôn xuất hiện rõ hơn trong core dump; cũng không dựa vào password hashing để xóa mọi bản sao mật khẩu ứng viên khỏi RAM.

### Phân biệt từng bí mật

| Dữ liệu trong RAM | Có cần giữ bí mật không? | Nếu dump bị lộ thì sao? |
| --- | --- | --- |
| Mật khẩu người dùng vừa nhập | **Có** | Có thể dùng để truy cập tài khoản, đặc biệt nếu đang được tái sử dụng |
| Salt của password hash | **Không cần bí mật** | Salt lộ không phá vỡ giả định bảo mật của password hashing |
| Password verifier Argon2id/bcrypt/scrypt/PBKDF2 | Nhạy cảm, dù không phải plaintext | Có thể bị đối thủ thử đoán ngoại tuyến nếu lấy được |
| Pepper/khóa HMAC bí mật | **Rất nhạy cảm**, thường dùng chung nhiều tài khoản | Có thể làm mất lớp bảo vệ bổ sung, khó luân chuyển nếu thiết kế chưa có kế hoạch |
| Reset token còn hạn | **Có**, thường dùng một lần | Có thể giúp chiếm tài khoản nếu token chưa bị tiêu thụ/thu hồi |
| Session/refresh token | **Có** | Có thể cho phép tiếp tục truy cập mà không biết mật khẩu |
| Mã OTP/MFA seed | **Có** hoặc nhạy cảm theo vòng đời | Có thể ảnh hưởng yếu tố xác thực bổ sung |
| Tham số `m/t/p`, cost, phiên bản thuật toán | Thường không phải secret | Cần lưu để verify; không xem việc giấu thông số là lớp bảo vệ |

Từ góc độ ứng phó sự cố, **dump chứa chỉ verifier** và **dump có khả năng chứa plaintext password hoặc pepper** có mức độ rủi ro và hành động khắc phục khác nhau. Đừng tự kết luận “đã dùng Argon2id nên dump là an toàn”.

## 5. Khi nào core dump được tạo và đi về đâu?

Trên Linux, các cơ chế tạo dump có thể liên quan đến:

- Giới hạn tài nguyên của tiến trình, như `RLIMIT_CORE`.
- Cấu hình kernel/handler được chọn cho core dump, ví dụ `kernel.core_pattern`.
- Dịch vụ xử lý dump của hệ điều hành, chẳng hạn **systemd-coredump** trên những hệ thống sử dụng systemd và bật tính năng đó.
- Thuộc tính *dumpable* và chính sách bảo mật liên quan tới tiến trình.
- Quyền truy cập filesystem, nơi lưu trữ, dung lượng và cơ chế dọn dẹp.
- Những công cụ tự phát hành dump khác với đường crash thông thường.

**Một lệnh trong shell không định nghĩa toàn bộ chính sách host.** Tệp dump có thể được ghi trong thư mục chạy ứng dụng, nơi lưu của hệ điều hành hoặc dịch vụ tiếp nhận tùy cấu hình. Với container, kernel và handler của **host** có thể quyết định cách xử lý, thay vì chỉ thư mục bên trong container.

### Các câu hỏi vận hành cần trả lời

1. Khi tiến trình xác thực crash theo cách kích hoạt core, hệ điều hành có tạo artifact không?
2. Nếu có, **file/stream đi đâu**, ai đọc được và có tự động upload không?
3. Artifact có được mã hóa khi lưu/truyền, giới hạn quyền và đặt thời hạn giữ không?
4. Tệp có vào snapshot backup, ticket hỗ trợ, pipeline CI hay hệ thống dữ liệu phân tích không?
5. Với các host/pod khác nhau, có chính sách giống nhau không?
6. Khi cần điều tra sự cố nghiêm trọng, ai phê duyệt việc tạo dump đầy đủ và cách hủy artifact?

Chỉ trả lời “chúng tôi không thấy tệp `core` trong thư mục dự án” **không đủ** để chứng minh dump đã bị tắt.

## 6. Linux: nhiều lớp kiểm soát core dump

Ở dịch vụ xác thực production, một chính sách thường hợp lý là **không tạo hoặc không lưu core dump chứa toàn bộ bộ nhớ theo mặc định**, trừ khi có nhu cầu chẩn đoán đặc biệt đã được kiểm soát. Cần xác minh với hệ điều hành và phiên bản thật.

### Lớp 1 — Giới hạn `RLIMIT_CORE` của tiến trình

Một shell có thể đặt giới hạn core cho tiến trình con:

```bash
# Ví dụ shell Unix: áp dụng cho shell hiện tại và tiến trình con.
ulimit -c 0
exec ./authentication-service
```

Với service do **systemd** quản lý, có thể cấu hình resource limit ở unit:

```ini
[Service]
LimitCORE=0
```

**Lưu ý quan trọng:** `RLIMIT_CORE=0` và `ulimit -c 0` **không phải cam kết tuyệt đối**. Trên Linux, khi `core_pattern` chuyển dump qua một **pipe tới chương trình xử lý**, giới hạn `RLIMIT_CORE` có thể không giới hạn đường xử lý dump đó. Vì thế, phải kiểm tra cả chính sách handler và đường lưu trữ ở cấp host.

Ngoài ra, một cấu hình `ulimit` trong terminal của kỹ sư **không nhất thiết áp dụng cho service đã chạy**, các worker do một supervisor khác tạo hoặc pod được khởi động bởi orchestrator.

### Lớp 2 — Cấu hình handler và chính sách lưu trữ

Trên một số máy Linux dùng `systemd-coredump`, admin có thể cấu hình chính sách trong `coredump.conf`:

```ini
# Ví dụ cấu hình cấp hệ thống, cần kiểm tra theo OS/systemd đang dùng.
[Coredump]
Storage=none
ProcessSizeMax=0
```

Trong các phiên bản systemd hỗ trợ các tùy chọn này, việc chỉ chọn `Storage=none` **không nhất thiết ngăn hoàn toàn quá trình xử lý tạm thời**. Kết hợp `ProcessSizeMax=0` thường được dùng để vô hiệu hóa xử lý payload của coredump, nhưng vẫn có thể còn metadata/log sự kiện. Cần xác minh cấu hình thực có hiệu lực, phiên bản phần mềm, quy trình reload/restart và sự khác biệt giữa các host.

**Đây là ví dụ chính sách, không phải lệnh yêu cầu áp dụng ngay trên máy thật.** Tắt xử lý dump toàn host có thể ảnh hưởng các dịch vụ khác và khả năng gỡ lỗi sự cố. Thay đổi phải do đội quản trị phê duyệt, kiểm thử rồi triển khai theo phạm vi phù hợp.

### Lớp 3 — Thuộc tính dumpable của tiến trình

Trên Linux, ứng dụng native có thể sử dụng `prctl(PR_SET_DUMPABLE, 0)` để đặt tiến trình không dumpable theo chính sách kernel. Đây có thể là một lớp kiểm soát bổ sung, đồng thời tác động đến một số đường truy cập kiểu debug/`ptrace`.

Không áp dụng nó tùy tiện như một “công tắc vạn năng”: nó có **giới hạn phụ thuộc kernel/privilege**, có thể ảnh hưởng profiler/debugger và không ngăn được mọi cách một thành phần có đặc quyền cao thu thập bộ nhớ. Cần kiểm thử trên đúng kernel, runtime và chính sách vận hành.

### Lớp 4 — Quyền truy cập và thời hạn lưu

Ngay cả khi dump được cho phép trong một môi trường hạn chế:

- Chỉ danh tính điều tra được phê duyệt có quyền đọc.
- Không dùng thư mục public, volume nhiều tenant hoặc artifact CI mặc định.
- Mã hóa khi lưu/truyền theo chính sách, bảo vệ khóa truy cập và ghi audit.
- Có cơ chế đánh dấu **artifact nhạy cảm**, hết hạn, dọn dẹp và kiểm tra bản backup.
- Không đồng bộ tự động dump chứa secret tới dịch vụ của bên thứ ba chỉ vì “để tiện debug”.

## 7. Python: đặt giới hạn ở đầu vòng đời tiến trình

Trong Python trên các hệ Unix hỗ trợ module `resource`, có thể đặt `RLIMIT_CORE` ngay khi service khởi tạo, **trước khi nhận request hoặc nạp bí mật**:

```python
def restrict_core_dumps_for_process() -> None:
    """Lớp kiểm soát bổ sung trên các hệ Unix có resource."""
    try:
        import resource
    except ImportError as exc:
        raise RuntimeError("No Unix resource module on this platform") from exc

    if not hasattr(resource, "RLIMIT_CORE"):
        raise RuntimeError("RLIMIT_CORE is unavailable")

    # Giảm cả soft và hard limit cho tiến trình hiện tại.
    # Không thay thế chính sách handler/host, đặc biệt với pipe.
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))

    soft, hard = resource.getrlimit(resource.RLIMIT_CORE)
    if soft != 0 or hard != 0:
        raise RuntimeError("Core-dump limit was not applied")


if __name__ == "__main__":
    # Gọi trong phần khởi tạo, trước khi service nhận mật khẩu,
    # nạp pepper hoặc khởi động workers nếu phù hợp kiến trúc.
    restrict_core_dumps_for_process()
    # start_authentication_service()  # Tích hợp bởi sản phẩm thực
```

Đây là **mã minh họa riêng cho Unix**, không chạy như thế trên Windows. Nó cũng không đồng nghĩa toàn bộ nền tảng đã tắt dump: handler qua pipe, agent giám sát, công cụ debug, heap dump runtime và crash reporting riêng có thể có đường thu thập khác.

Trong production, lựa chọn cần là **cấu hình phù hợp ở launcher/service manager và kiểm tra có hiệu lực**, không chỉ thêm một hàm vào mã. Nếu nhiều worker được khởi tạo theo các đường khác nhau, hãy kiểm tra giới hạn và chính sách trong từng loại tiến trình.

**Không thử crash một tiến trình production để xem dump có xuất hiện không.** Việc mô phỏng lỗi có thể làm mất phiên, ngắt dịch vụ và tạo chính artifact nhạy cảm đang muốn tránh. Chỉ kiểm thử crash trên staging hoặc tiến trình giả không nạp secret với sự cho phép phù hợp.

## 8. Windows, macOS và môi trường không dùng Linux

Không nên lấy lệnh `ulimit` làm chính sách chung cho mọi nền tảng.

| Nền tảng | Cơ chế cần kiểm kê | Hành động quản lý |
| --- | --- | --- |
| **Windows** | Windows Error Reporting (WER), LocalDumps, debugger và loại minidump/full dump | Kiểm tra chính sách WER/crash collection, đường lưu, ACL, retention và cấu hình công cụ hỗ trợ |
| **macOS** | Báo cáo crash/diagnostic, công cụ debug và core dump nếu được bật theo cấu hình | Phân biệt crash report chứa metadata/stack với full memory dump; kiểm tra quyền và đường thu thập |
| **Linux truyền thống** | `RLIMIT_CORE`, `core_pattern`, thuộc tính dumpable, dump filter và filesystem | Kiểm tra cả tiến trình và host |
| **Linux có systemd-coredump** | Handler, `Storage`, `ProcessSizeMax`, journal/metadata và retention | Đánh giá payload và metadata, không chỉ tệp tại thư mục ứng dụng |
| **Runtime quản lý bộ nhớ** | Heap dump, profiler, diagnostic endpoint, APM snapshot | Hạn chế capture và xuất dữ liệu nhạy cảm ở tầng runtime |

Một **Windows minidump** có thể được cấu hình để giữ ít dữ liệu hơn full dump, nhưng tên “mini” **không chứng minh nó không chứa secret**. Trên macOS, nhiều báo cáo crash tiêu chuẩn tập trung vào stack/metadata hơn là ảnh chụp toàn RAM; không nên gọi mọi file `.crash`/`.ips` là full core dump. Cần xem cơ chế tạo artifact thực tế.

Trong mọi trường hợp, mặc định nên **thu thập chẩn đoán tối thiểu đủ sửa lỗi**. Khi cần bản dump đầy đủ, hãy sử dụng quy trình ngoại lệ có phê duyệt, phạm vi thu thập hẹp và hết hạn sớm.

## 9. Container, Kubernetes và serverless: host vẫn quan trọng

Một ứng dụng có thể chạy trong container, nhưng hành vi dump thường chịu ảnh hưởng của **kernel/handler trên host** và cấu hình runtime.

### Những giả định dễ sai

- “Container không có quyền ghi vào thư mục hiện tại nên không thể có core dump.” Dump vẫn có thể được xử lý ở **host** hoặc bởi agent có quyền phù hợp.
- “Mỗi pod có `ulimit -c 0` nên mọi crash collector đã tắt.” Cần kiểm tra handler qua pipe và công cụ chẩn đoán khác.
- “Chỉ xóa file trong container là đã xóa bản dump.” Có thể còn bản sao trong volume, node, backup hoặc hệ thống giám sát.
- “Kubernetes có một trường `securityContext` chuẩn để bật/tắt `ulimit` cho mọi runtime.” Không nên giả định có một field phổ quát như vậy; cần hiểu runtime/container launcher, OS và cách pod được tạo.
- “Serverless tự bảo vệ mọi secret trong RAM.” Nhà cung cấp quản lý nhiều lớp hạ tầng, nhưng ứng dụng vẫn chịu trách nhiệm về request logging, lỗi SDK và secret lifecycle.

### Checklist khi triển khai nhiều node

1. Xác định loại service: container đơn, Docker/Kubernetes, VM, serverless hay một kết hợp.
2. Kiểm tra process limit, quyền chạy, kernel policy và **core handler của host**.
3. Kiểm kê quyền ghi/đọc của container, host path, volume và scratch storage.
4. Kiểm tra agent thu thập crash/APM, quyền upload và nơi lưu artifact.
5. Kiểm tra trường hợp pod restart, node reboot, autoscale và rollout mới.
6. Đánh giá chính sách các node pool khác nhau; không suy một pod cho toàn cụm.
7. Giữ log và metric không chứa password/pepper/token, kể cả khi không có dump.

Nếu cần debug một lỗi native chỉ xuất hiện trên production, cân nhắc **môi trường tái hiện dùng dữ liệu giả**, sampling chẩn đoán tối thiểu và debug được phê duyệt thay vì bật full dump rộng rãi cho mọi request.

## 10. Vòng đời mật khẩu trong RAM: các bản sao xuất hiện ở đâu?

Một password có thể đi qua nhiều lớp trước khi Argon2id bắt đầu tính toán:

```mermaid
flowchart TD
    A[HTTP/TLS stack] --> B[Request body / buffer]
    B --> C[Parser JSON/form]
    C --> D[Chuỗi mật khẩu trong runtime]
    D --> E[Unicode/UTF-8 conversion nếu có]
    E --> F[FFI/native KDF library]
    F --> G[Verify và trả kết quả]
    B -. Có thể còn byte cũ .-> H[Crash/heap dump]
    C -. Có thể còn bản sao .-> H
    D -. Có thể còn bản sao .-> H
    E -. Có thể còn buffer .-> H
    F -. Có thể còn vùng nhớ .-> H
    G --> I[Không log password hay buffer]
```

Không phải tất cả các bản sao đều chắc chắn tồn tại trong mọi framework. Mục đích của sơ đồ là chỉ ra **đường có thể tạo hoặc giữ bản sao không chủ ý**, ngay cả khi code nghiệp vụ chỉ dùng một biến tên `password`.

### Những nguồn nhân bản thường bị bỏ sót

| Hành vi | Vấn đề |
| --- | --- |
| Parse JSON body thành object mới | Dữ liệu ban đầu và chuỗi đã parse có thể cùng tồn tại |
| Normalize Unicode hoặc encode UTF-8 | Có thể tạo một chuỗi/byte buffer mới |
| Chuyển dữ liệu từ ngôn ngữ quản lý bộ nhớ sang thư viện native | FFI có thể sao chép hoặc pin buffer tùy binding |
| Log request body khi HTTP 401/500 | Secret đi từ RAM sang log thường còn lâu hơn |
| Gắn request context vào exception | Error reporter có thể thu thập local variables và headers |
| Đưa job verify vào queue có lưu bền | Mật khẩu có thể thành dữ liệu ở broker/disk |
| Cache toàn response hoặc trace span | Thông tin nhạy cảm có thể bị sao chép sang hệ thống khác |

**Đổi biến `password = None` không đủ để khẳng định mọi byte đã bị xóa**. Với ngôn ngữ sử dụng chuỗi immutable và garbage collector như Python/Java/JavaScript, có thể còn bản sao trong object, buffer, stack native hoặc vùng nhớ chưa được tái sử dụng.

## 11. Giảm thời gian tồn tại của secret trong ứng dụng

Biện pháp ứng dụng thường có hiệu quả nhất khi **ngăn tạo thêm bản sao** và **rút ngắn phạm vi giữ bí mật**.

1. Chỉ đọc mật khẩu ở endpoint và bước xử lý thực sự cần. Không đưa vào context dùng chung của cả request nếu không cần.
2. Kiểm tra kích thước byte/encoding trước khi chạy KDF; không lưu bản sao mật khẩu đã chuẩn hóa để tái sử dụng về sau.
3. Gọi hàm `verify` của thư viện password hashing uy tín, không tự triển khai Argon2id/bcrypt/scrypt/PBKDF2.
4. Không truyền raw password qua queue, event bus hoặc worker job được lưu bền. Nếu phải chạy KDF ở executor, dùng cơ chế thực thi trong cùng ranh giới tin cậy với thời gian sống tối thiểu.
5. Không giữ mật khẩu để “rehash bất đồng bộ” sau khi request đã kết thúc. Chỉ rehash khi có mật khẩu ứng viên trong một lần xác minh hợp lệ hoặc yêu cầu đặt lại mật khẩu.
6. Pepper nên được quản lý bởi secret manager/HSM và có **quy trình phân quyền/luân chuyển**; không tự ghi vào log hoặc biến môi trường nếu có giải pháp quản lý phù hợp hơn.
7. Với token reset, tạo entropy cao, chỉ lưu digest theo thiết kế, giới hạn TTL và một lần sử dụng; không in token đầy đủ vào trace.
8. Khi xảy ra exception, trả lỗi dịch vụ phù hợp mà không đính kèm secret hoặc nội dung request.

**Không thể xóa hoàn toàn mọi dữ liệu nhạy cảm chỉ bằng quy tắc coding style.** Dịch vụ thực còn cần cấu hình OS, crash reporter, quyền truy cập và retention.

### Mật khẩu ứng viên và pepper có mức độ khác nhau

Password user nhập thường cần tồn tại rất ngắn; pepper có thể được giữ trong bộ nhớ lâu hơn để tránh gọi secret manager cho mỗi lượt xác minh. Nhưng cache pepper kéo dài làm tăng phạm vi ảnh hưởng của dump. Cần chọn **thời hạn cache, phạm vi tiến trình, quyền truy cập và kế hoạch xoay khóa** theo mô hình đe dọa, SLO và khả năng phục hồi.

**Không tự bỏ pepper khi secret manager không sẵn sàng** để giữ đăng nhập hoạt động. Một lỗi secret manager là tình huống xác minh không thể hoàn tất, không phải bằng chứng mật khẩu sai.

## 12. Xóa bộ nhớ và vùng không đưa vào dump: có lợi nhưng có giới hạn

Ở mã native, một ứng dụng có thể kiểm soát vùng nhớ của mình tốt hơn các chuỗi immutable trong runtime quản lý bộ nhớ. Các cơ chế thường được nhắc đến:

| Cơ chế | Có ích cho | Không bảo đảm |
| --- | --- | --- |
| **Ghi đè an toàn**, ví dụ `explicit_bzero` khi có hỗ trợ | Giảm tồn lưu secret trong buffer do ứng dụng thực sự sở hữu | Xóa các bản sao ở nơi khác hoặc vùng nhớ đã bị sao chép |
| **`mlock` / khóa trang bộ nhớ** | Giảm khả năng trang bị swap ra disk theo chính sách OS | **Không ngăn core dump** hoặc debugger có đặc quyền đọc RAM |
| **`madvise(MADV_DONTDUMP)` trên Linux** | Đề nghị kernel không đưa mapping được đánh dấu vào core dump thông thường | Không ngăn memory inspection khác hoặc các bản sao ngoài mapping |
| **`prctl(PR_SET_DUMPABLE, 0)` trên Linux** | Giảm một số đường tạo dump/ptrace theo chính sách kernel | Không thay cho bảo vệ host hoặc đặc quyền cao |
| **Cấu hình core handler/retention** | Ngăn hoặc hạn chế lưu artifact dump tự động | Không giải quyết log, heap dump riêng hoặc copy RAM qua công cụ khác |
| **HSM/secret manager tách biệt** | Giảm số nơi secret dài hạn xuất hiện, kiểm soát quyền khóa | Không bảo đảm mọi dữ liệu trung gian đều ở ngoài tiến trình nếu ứng dụng tự lấy secret về |

### Vì sao không nên viết một “hàm xóa mọi chuỗi Python”?

Python `str` là immutable, runtime có thể tạo nhiều bản sao và có garbage collector. Đổi biến, gọi `del` hoặc tự chuyển chuỗi sang `bytearray` sau khi secret đã đi qua nhiều object **không chứng minh** các bản sao trước đó đã biến mất.

Với buffer mutable **do ứng dụng thật sự sở hữu từ đầu đến cuối**, việc ghi đè có thể giảm tồn lưu trong buffer đó. Nhưng cần phân biệt “đã ghi đè một buffer” với “đã bảo vệ toàn bộ đường đi của secret”. Tránh đưa ví dụ xóa bytearray như một bảo đảm an ninh tuyệt đối cho toàn runtime.

**`mlock` chủ yếu liên quan tới swap, không phải cơ chế tắt core dump.** Kết hợp `mlock` với `MADV_DONTDUMP` có thể hữu ích trong một số ứng dụng native đã đánh giá kỹ, nhưng không nên áp dụng bừa bãi lên toàn heap hoặc giả định tất cả thư viện dùng đúng mapping mình tạo.

## 13. Python: xác minh mật khẩu mà không ghi bí mật vào log

Ví dụ dưới đây minh họa **đường xác minh và phân loại lỗi**, sử dụng `argon2-cffi` và ID yêu cầu nội bộ. Cấu hình **không bật thu thập local variables hoặc request body** qua crash reporter/APM là trách nhiệm riêng của hạ tầng.

```python
import logging
from enum import Enum

from argon2 import PasswordHasher, Type
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)


logger = logging.getLogger("auth")
hasher = PasswordHasher(
    type=Type.ID,
    memory_cost=65536,  # KiB: ví dụ 64 MiB, cần benchmark
    time_cost=3,
    parallelism=1,
)


class PasswordStep(Enum):
    MATCH = "match"
    MISMATCH = "mismatch"
    UNAVAILABLE = "unavailable"


MAX_PASSWORD_BYTES = 1024


def verify_password_step(
    candidate: str, stored_hash: str, request_id: str
) -> PasswordStep:
    # request_id do hệ thống tạo, không nhúng password/email/token.
    # Không print/repr candidate hoặc toàn bộ stored_hash.
    if not isinstance(candidate, str):
        return PasswordStep.MISMATCH
    if len(candidate.encode("utf-8")) > MAX_PASSWORD_BYTES:
        return PasswordStep.MISMATCH

    try:
        if hasher.verify(stored_hash, candidate):
            return PasswordStep.MATCH
    except VerifyMismatchError:
        return PasswordStep.MISMATCH
    except (InvalidHashError, VerificationError):
        # Không gửi nội dung exception có khả năng chứa metadata
        # hoặc local variables vào log/trace chưa kiểm soát.
        logger.error(
            "password_verify_unavailable request_id=%s", request_id
        )
        return PasswordStep.UNAVAILABLE

    return PasswordStep.UNAVAILABLE


# Tài khoản thử nghiệm dùng dữ liệu tổng hợp.
test_hash = hasher.hash("Passphrase thử nghiệm có dấu")
assert verify_password_step(
    "Passphrase thử nghiệm có dấu", test_hash, "req_demo_1"
) is PasswordStep.MATCH
assert verify_password_step(
    "Sai mật khẩu", test_hash, "req_demo_2"
) is PasswordStep.MISMATCH
```

### Giới hạn bảo mật của ví dụ

- Python vẫn giữ `candidate` trong bộ nhớ; code này **không chống được memory dump** nếu OS/collector cho phép tạo dump.
- `PasswordHasher` thực hiện xác minh và đọc salt/tham số từ verifier. Giá trị 64 MiB/3 lượt ở đây **không phải tham số tối ưu phổ quát**.
- `MISMATCH` chỉ là kết quả bước password. API thực cần phân biệt **input không hợp lệ** với sai mật khẩu theo hợp đồng công khai và tránh account enumeration.
- `MATCH` chưa được phép cấp phiên đầy đủ nếu còn MFA, trạng thái tài khoản hoặc bước rủi ro chưa hoàn tất.
- Tránh logging tự động chứa `candidate`/`stored_hash`, kể cả khi response là 401 hoặc 500. Một APM có thể tự thu thập local variables nếu bật tính năng tương ứng.
- Nếu thư viện KDF lỗi hoặc không lấy được pepper, **không bỏ verify, không fail-open** và không xem đó là password mismatch hợp lệ.

## 14. Crash reporting, APM và điều tra lỗi: chọn dữ liệu tối thiểu

Crash reporting có ích cho chất lượng phần mềm, nhưng dịch vụ xác thực cần giới hạn những gì được thu thập.

### Checklist cấu hình thu thập

- **Không gửi full memory dump mặc định** từ tiến trình xử lý mật khẩu production.
- Loại request body, `Authorization` header, cookie, token, chuỗi hash đầy đủ, pepper và biến môi trường bí mật khỏi event.
- Không bật chức năng “capture all locals”, “attach heap snapshot” hoặc “send request data” nếu chưa được đánh giá và kiểm soát.
- Kiểm tra SDK/agent có tạo artifact tạm ở disk trước khi upload không.
- Chặn việc dump được đính kèm ticket, chat nội bộ hoặc artifact build không có quy trình phê duyệt.
- Giới hạn người xem, thời hạn giữ, audit và khả năng xóa của nhà cung cấp nếu dữ liệu cần được xử lý.
- Test trên staging bằng **giá trị giả dễ nhận biết**, kiểm tra đường thu thập có vô tình ghi giá trị giả hay không.

**Đừng chỉ dựa vào cơ chế redact bằng regex sau khi secret đã được gửi.** Một phần dữ liệu có thể đã được sao chép lên disk hoặc truyền qua nhiều hệ thống trước khi bộ lọc chạy. Ưu tiên **không thu thập từ đầu** và áp dụng kiểm soát nhiều lớp.

### Debug sự cố mà không cần full dump

Nhiều vấn đề có thể điều tra bằng:

- Mã lỗi đã phân loại (`KDF_ERROR`, `DB_TIMEOUT`, `SECRET_MANAGER_UNAVAILABLE`) không chứa bí mật.
- Phiên bản build, phiên bản thư viện, hệ điều hành và cấu hình tính toán không nhạy cảm.
- Trace tổng hợp về latency, queue wait, memory pressure, CPU throttling và số tác vụ KDF.
- Stack trace chỉ có file/line, không có local variables, request body hay secret.
- Tái hiện lỗi trong staging với tài khoản và mật khẩu **tổng hợp**, không dùng dữ liệu của người dùng thật.

Nếu buộc phải bật dump để khắc phục lỗi phức tạp, nên dùng cơ chế **break-glass**: phê duyệt rõ mục tiêu, thời gian ngắn, phạm vi tiến trình/hạ tầng hạn chế, quyền xem tạm thời, kênh chuyển an toàn và kiểm kê/xóa artifact sau điều tra.

## 15. Khi core dump đã bị tạo: xử lý như sự kiện dữ liệu nhạy cảm

Một dump từ dịch vụ xác thực phải được **đánh giá với giả định có thể chứa secret**. Không tự giảm mức độ chỉ vì người tạo dump là nhân viên kỹ thuật hoặc tệp đang nằm trên disk nội bộ.

### Quy trình xử lý ban đầu

1. **Hạn chế lan truyền:** ngăn upload/sao chép tự động, hạn chế quyền đọc và giữ nguyên bằng chứng cần điều tra theo chính sách.
2. **Xác định phạm vi:** tiến trình nào, thời điểm nào, OS/handler nào, dump loại gì, có thể chứa dữ liệu nào và bao nhiêu bản sao.
3. **Kiểm kê nơi đã đến:** host filesystem, volume, log/journal metadata, hệ thống crash reporting, backup, ticket, CI artifact và các bản xuất thủ công.
4. **Phân loại mức độ phơi lộ:** có bằng chứng dump bị đọc hoặc chuyển ngoài ranh giới tin cậy không? Secret nào có thể còn hiệu lực?
5. **Hành động với credentials liên quan:** thu hồi token phiên/reset còn hiệu lực, xoay khóa API hoặc pepper khi có căn cứ và kế hoạch an toàn; đánh giá nhu cầu đặt lại mật khẩu các tài khoản bị ảnh hưởng.
6. **Phục hồi dịch vụ:** sửa nguyên nhân tạo dump, cập nhật chính sách core/crash reporting và kiểm tra cấu hình ở mọi replica.
7. **Xử lý retention và thông báo:** làm theo yêu cầu an ninh, pháp lý và quy trình sự cố của tổ chức; có bằng chứng về phạm vi và hành động.

### Không kiểm tra dump tùy tiện trên máy cá nhân

Đừng gửi core dump qua chat, email, ticket hoặc công cụ AI bên ngoài chỉ để hỏi “có mật khẩu trong đó không?”. Việc phân tích nên thực hiện trong **môi trường điều tra cô lập, có quyền tối thiểu và audit**, tránh tạo thêm bản sao hoặc chụp màn hình chứa secret.

**Không chạy tìm kiếm plaintext hàng loạt bằng các công cụ ngẫu nhiên trên artifact production** nếu chưa có quy trình điều tra và kiểm soát đầu ra. Ngay cả danh sách những chuỗi “được tìm thấy” cũng có thể trở thành một bản sao secret mới.

### Phân biệt hành động với từng loại secret

| Secret có thể bị phơi lộ | Hành động cần cân nhắc |
| --- | --- |
| Session/refresh token còn hiệu lực | Thu hồi, tăng session version hoặc chặn token theo kiến trúc |
| Reset token còn hạn | Thu hồi/đánh dấu không hợp lệ, giám sát hoạt động bất thường |
| Khóa API hoặc credentials hạ tầng | Xoay khóa, cập nhật quyền truy cập, điều tra phạm vi sử dụng |
| Pepper | Đánh giá ảnh hưởng tới nhiều verifier, kế hoạch version/rotation và reset khi cần |
| Mật khẩu bản rõ của người dùng | Xác định tập account có khả năng ảnh hưởng, thay mật khẩu theo quy trình sự cố và kiểm soát reuse |
| Chỉ verifier/salt | Đánh giá rủi ro đoán offline, work factor, độ mạnh mật khẩu và phản ứng theo chính sách |

**Xoay pepper có tính đặc thù:** nếu pepper cũ tham gia tạo/xác minh các verifier hiện hành, không thể đơn giản bỏ pepper cũ mà vẫn xác minh toàn bộ hash. Cần chiến lược chuyển phiên bản, rehash sau xác minh hợp lệ hoặc yêu cầu đặt lại mật khẩu theo thiết kế; không tự “mã hóa lại” chuỗi hash cũ như một thay thế chắc chắn.

Xóa một file dump **không bảo đảm đã xóa mọi bản sao** trên SSD, snapshot, object storage hoặc backup. Cần xử lý theo lifecycle/retention của nền tảng, giới hạn truy cập và luân chuyển secret; khi cần áp dụng giải pháp xóa theo cơ chế phù hợp đã được phê duyệt.

## 16. Kế hoạch kiểm thử mà không làm lộ secret thật

Các bài kiểm thử nên dùng **dữ liệu tổng hợp** và một ứng dụng nhỏ không nạp credentials production.

| Ca kiểm thử | Kết quả cần đạt |
| --- | --- |
| Process thử nghiệm gặp lỗi trên staging | Biết chính xác có/không có dump, đường lưu và quyền đọc |
| `RLIMIT_CORE=0` được đặt trước khi chạy service | Giới hạn đúng cho process tree theo cách khởi tạo |
| Host dùng `core_pattern` dạng pipe | Không nhầm `ulimit -c 0` là đủ để tắt mọi xử lý |
| Có systemd-coredump | Chính sách `Storage`/`ProcessSizeMax` được xác minh theo phiên bản |
| Container/pod restart | Không có dump tự upload/ghi vào volume ngoài chính sách |
| Debug agent/APM bật | Không tự chụp local variables, request body hoặc secret |
| Crash reporter có khả năng attach file | Không gửi full memory artifact ngoài ranh giới được duyệt |
| Token/candidate giả xuất hiện trong RAM ở staging | Kiểm tra cơ chế thu thập không phát tán chúng ngoài ý muốn |
| Xác minh mật khẩu Argon2id thành công và thất bại | Trả đúng kết quả, không log candidate/verifier đầy đủ |
| Pepper/secret manager lỗi | Không bỏ pepper, không trả thành công, ghi lỗi kỹ thuật an toàn |
| Đăng ký/đặt lại mật khẩu | Không lưu plaintext hoặc token lâu dài trong queue/log |
| Hệ thống có nhiều worker/replica | Chính sách tương đương trên tất cả process/node |
| Thay đổi cấu hình debug trong canary | Có thể rollback, audit và giới hạn thời gian bật |
| Dump thử nghiệm được tạo trong quy trình cho phép | Quyền truy cập, retention, dọn dẹp và backup được kiểm chứng |

**Không dùng mật khẩu thật, token thật hoặc pepper production để “thử xem nó có nằm trong dump không”.** Việc thử bằng bí mật thật có thể chính là nguyên nhân tạo sự cố mới.

## 17. Những lỗi thiết kế thường gặp

| Sai lầm | Tại sao nguy hiểm? | Cách khắc phục |
| --- | --- | --- |
| “Chúng tôi dùng Argon2id nên core dump không có secret.” | Hash bảo vệ CSDL; plaintext ứng viên và pepper vẫn có thể ở RAM | Xử lý dump như artifact nhạy cảm và bảo vệ toàn đường nhớ |
| Chỉ đặt `ulimit -c 0` trong terminal cá nhân | Có thể không áp dụng cho service, pipe handler hoặc worker khác | Kiểm tra chính sách ở host, launcher, process và collector |
| Chỉ xóa file `core` trong thư mục dự án | Dump có thể ở host, volume, handler hoặc backup | Kiểm kê đường lưu/thu thập thực tế |
| Bật full dump toàn bộ production để bắt bug hiếm | Thu thập nhiều secret của người dùng | Tái hiện staging, sampling tối thiểu, break-glass có kiểm soát |
| Đính kèm dump vào ticket hỗ trợ công khai | Tăng số người và nơi có quyền truy cập dữ liệu nhạy cảm | Dùng môi trường điều tra hạn chế và cơ chế chia sẻ bảo mật |
| Coi minidump chắc chắn không chứa secret | Tùy cấu hình, vẫn có vùng nhớ và local data | Kiểm tra loại dump và nội dung được thu thập |
| Log nguyên request đăng nhập khi lỗi 500 | Đưa password/token vào log ngay cả khi core đã tắt | Redact từ nguồn, không ghi request body |
| Tự `del password` rồi khẳng định đã xóa RAM | Chuỗi có thể immutable, có nhiều bản sao | Giảm bản sao, sống ngắn, kiểm soát OS và runtime |
| Dùng `mlock` rồi tuyên bố đã chặn core dump | `mlock` xử lý swap, không phải coredump | Phân biệt cơ chế; cân nhắc `MADV_DONTDUMP` và policy OS khi phù hợp |
| Không bảo vệ pepper cache | Một dump có thể lộ khóa dùng chung nhiều account | Thu hẹp vòng đời và quyền, có kế hoạch rotation |
| Hash lại mật khẩu bị lộ rồi coi là đã an toàn | Bí mật gốc vẫn có thể đã bị đối thủ biết | Yêu cầu mật khẩu mới và ứng phó phiên/tài khoản phù hợp |
| Chỉ khóa quyền truy cập dump nhưng giữ vô hạn | Bản sao lâu dài tăng xác suất phơi lộ | Retention, kiểm kê backup, audit và dọn dẹp |
| Container không có dump trong filesystem nên coi đã tắt | Host handler vẫn có thể xử lý dump | Kiểm tra host runtime, volume và agent |
| Giảm memory cost Argon2id chỉ để dump nhỏ hơn | Suy yếu chống thử đoán ngoại tuyến mà không ngăn rò rỉ | Kiểm soát dump riêng, benchmark KDF theo threat model |
| Lỗi secret manager thì bỏ pepper hoặc cho login | Biến lỗi hạ tầng thành lỗ hổng xác thực | Fail-closed, ghi nhận lỗi và phục hồi an toàn |

## 18. Bài tập tình huống

### Tình huống A — Core dump chứa mật khẩu sau một lỗi native

Một service đăng nhập dùng Argon2id nhưng crash ngay sau khi người dùng gửi request. Đội vận hành phát hiện một tệp core được tự động đồng bộ tới hệ thống lưu trữ debug.

**Câu hỏi:** Có thể kết luận chỉ có hash đã lưu trong dump không?

**Gợi ý trả lời:** Không. Tại thời điểm xử lý, ứng dụng có thể giữ plaintext ứng viên, buffer JSON/UTF-8, pepper hoặc token. Cần hạn chế quyền, xác định đường sao chép và xử lý như sự kiện dữ liệu nhạy cảm cho đến khi điều tra phù hợp.

### Tình huống B — Đã đặt `ulimit -c 0` mà vẫn có artifact

Kỹ sư cấu hình `ulimit -c 0` trong shell nhưng vẫn thấy hệ thống báo coredump được thu thập sau crash.

**Câu hỏi:** Cần kiểm tra gì?

**Gợi ý trả lời:** Giới hạn có áp dụng đúng tiến trình hay không, service có được chạy bởi manager khác không, `core_pattern` có pipe tới handler hay không và systemd-coredump/crash agent đang làm gì. Không coi `ulimit` đơn lẻ là bảo đảm tuyệt đối.

### Tình huống C — Heap dump từ runtime không phải core dump

Một nhóm đã tắt core dump của OS nhưng APM vẫn định kỳ chụp heap của dịch vụ xác thực và gửi sang SaaS ngoài.

**Câu hỏi:** Chính sách đã bảo vệ secret đầy đủ chưa?

**Gợi ý trả lời:** Chưa. Heap dump/APM là đường thu thập độc lập, có thể chứa chuỗi mật khẩu/token. Cần kiểm kê, giới hạn capture, lọc dữ liệu và kiểm soát bên nhận/retention.

### Tình huống D — Xóa biến password trong Python

Sau verify, code chạy `password = None` rồi nhóm phát triển tuyên bố mọi byte mật khẩu đã được xóa khỏi RAM.

**Câu hỏi:** Vì sao chưa đủ?

**Gợi ý trả lời:** Python `str` immutable, parser, conversion và native library có thể giữ bản sao. Việc đổi biến chỉ làm thay đổi một tham chiếu; cần giảm bản sao, không log và bảo vệ hạ tầng dump.

### Tình huống E — Dùng `mlock` thay cho chặn core

Ứng dụng native khóa trang bộ nhớ bằng `mlock` rồi cho phép full core dump ở production.

**Câu hỏi:** `mlock` đã giải quyết đúng vấn đề chưa?

**Gợi ý trả lời:** Chưa. `mlock` chủ yếu hạn chế việc swap các trang; không ngăn core dump bình thường. Có thể cần vùng `MADV_DONTDUMP` khi phù hợp, kiểm soát dumpability và chính sách handler/retention.

### Tình huống F — Pepper trong dump

Một dump có khả năng chứa pepper dùng chung nhiều tài khoản. Nhóm muốn xóa pepper ngay khỏi secret manager mà không chuẩn bị migration.

**Câu hỏi:** Có an toàn về vận hành không?

**Gợi ý trả lời:** Cần ứng phó khẩn cấp nhưng phải tính tác động lên verifier đang phụ thuộc pepper cũ. Thiết kế key version, dual verification trong giai đoạn kiểm soát hoặc reset khi cần; không xóa mù quáng khiến mọi người dùng mất khả năng đăng nhập.

### Tình huống G — Full dump được chia sẻ để hỗ trợ

Đội phát triển gửi core dump production qua email tới nhiều nhóm để hỏi cách đọc một stack trace.

**Câu hỏi:** Vấn đề chính và hành động thay thế?

**Gợi ý trả lời:** Dump có thể chứa password, pepper, token và dữ liệu cá nhân, nên đang bị phát tán ngoài ranh giới. Chỉ chia sẻ stack/metadata đã được lọc hoặc dùng môi trường điều tra cô lập có phê duyệt và audit.

### Tình huống H — Chỉ còn password hash trong dump

Sau điều tra phù hợp, phạm vi dữ liệu bị lộ được xác định là verifier Argon2id với salt và cost, không có bằng chứng plaintext.

**Câu hỏi:** Có thể bỏ qua hoàn toàn sự cố?

**Gợi ý trả lời:** Không. Password verifier là dữ liệu xác thực nhạy cảm; nếu bị lấy, đối thủ có thể thử đoán offline. Đánh giá work factor, độ khó đoán mật khẩu, quy trình ứng phó, MFA và phạm vi dữ liệu; không tự khẳng định mọi tài khoản đã bị chiếm.

## 19. Checklist cho code review, hạ tầng và vận hành

1. **Xác định loại artifact:** core dump, minidump, heap dump, stack trace, APM snapshot hay log; không coi chúng tương đương.
2. **Đặt mô hình đe dọa:** giả định process xử lý plaintext password, pepper/token và credentials trong RAM ở những thời điểm thích hợp.
3. **Kiểm tra chính sách OS:** `RLIMIT_CORE`, handler, dumpable, quyền filesystem và đường lưu có hiệu lực.
4. **Đánh giá systemd/Windows/macOS:** không dùng một công tắc Unix làm bảo đảm đa nền tảng.
5. **Hiểu container và host:** kernel handler, runtime, volume, node pool và collector đều được kiểm kê.
6. **Giảm full dump production:** ưu tiên chẩn đoán tối thiểu, dùng break-glass khi cần bản dump chứa RAM.
7. **Không thu thập secret qua APM/log:** lọc body, headers, locals, token, verifier, pepper và biến môi trường nhạy cảm.
8. **Rút ngắn vòng đời mật khẩu:** không queue lưu bền, không giữ để rehash sau request, không tự tạo nhiều bản sao.
9. **Chọn thư viện bảo mật đúng:** Argon2id/scrypt/bcrypt/PBKDF2 với salt và cost được benchmark; không hạ bảo mật để che dấu lỗi dump.
10. **Hiểu giới hạn xóa RAM:** immutable strings/GC có thể giữ bản sao; `mlock` không phải tắt core.
11. **Quản lý pepper riêng:** secret manager/HSM, quyền truy cập, cache có kiểm soát, phiên bản hóa và rotation.
12. **Bảo vệ reset/session tokens:** TTL, quyền hạn hẹp, một lần dùng khi thích hợp, khả năng thu hồi.
13. **Kiểm soát artifact debug:** mã hóa phù hợp, ACL, audit, retention, cleanup và backup.
14. **Thử trên staging:** chỉ dùng dữ liệu giả, xác minh đường tạo/lưu/upload dump và từng loại worker.
15. **Phân loại sự cố:** dump có thể chứa plaintext, pepper và token; quyết định thu hồi/rotation/reset theo phạm vi điều tra.
16. **Rà soát sau thay đổi:** nâng phiên bản OS/runtime, bật APM mới, đổi orchestrator hoặc tăng memory cost đều cần kiểm tra lại.

**Core dump là một đường rò rỉ tiềm năng của bí mật trong RAM, ngay cả khi cơ sở dữ liệu chỉ lưu password hash an toàn.** Muốn bảo vệ hệ thống xác thực, cần kết hợp hạn chế tạo dump mặc định, kiểm soát crash collector và quyền truy cập, giảm bản sao và thời gian sống của mật khẩu/pepper/token, đồng thời chuẩn bị quy trình điều tra khi artifact bị phát tán. **Argon2id và các password KDF chuyên dụng vẫn cần thiết để chống dò đoán ngoại tuyến**, nhưng chúng không thay thế được kiểm soát dữ liệu bộ nhớ và chẩn đoán của dịch vụ.
