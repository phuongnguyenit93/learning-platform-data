# Kiểm thử trên nhiều thiết bị và các tình huống gián đoạn media

Một ứng dụng có thể quay video và phát âm thanh ổn định trên máy phát triển nhưng lại lỗi ở một điện thoại không có camera góc rộng, trên thiết bị chỉ hỗ trợ codec khác, hoặc khi cuộc gọi đến đúng lúc đang ghi. Các tình huống như **người dùng khóa màn hình, chuyển app, rút tai nghe, từ chối quyền camera, hết bộ nhớ, thiết bị quá nóng, hệ thống kết thúc tiến trình hoặc mất mạng khi upload** thường khó thấy trong happy path. Nếu không có chiến lược kiểm thử, kết quả có thể là video chỉ lưu một phần, file hỏng được báo đã lưu, âm thanh tự phát qua loa ngoài hoặc bản ghi được tải lên hai lần.

Bài thuộc chương **Camera và đa phương tiện** của mô-đun **MOBILE_APPLICATION_DEVELOPMENT**, về thiết kế, kiểm thử và phát hành ứng dụng native Android/iOS với SDK gốc, vòng đời, quyền truy cập, lưu trữ ngoại tuyến và tác vụ nền; đồng thời biết đánh giá thời điểm chọn giải pháp đa nền tảng. Chủ đề trực tiếp là **kiểm thử trên nhiều thiết bị và xử lý gián đoạn media có thể khôi phục**, không chỉ học cách gọi nút Record/Play.

**Nguyên tắc:** một phiên capture/playback thành công phải có **bằng chứng trạng thái, file hợp lệ, quyền truy cập, metadata, trải nghiệm người dùng và tài nguyên được giải phóng**. Một callback “recording stopped” hoặc một HTTP 200 đơn lẻ chưa đủ để kết luận media được lưu/truyền an toàn.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Lập ma trận thiết bị theo **OS, SDK/target, phần cứng, camera lens, microphone/audio route, codec/container, bộ nhớ, màn hình và khả năng nền**, thay vì chỉ phân nhóm Android/iOS.
2. Phân biệt camera capture, video recording, audio capture, video playback, media import, export và upload: mỗi hoạt động có **vòng đời, quyền, đầu ra và lỗi khác nhau**.
3. Thiết kế state machine cho **Recording/Pausing/Finalizing/Ready/Interrupted/Failed**, không coi mọi gián đoạn là lý do tự bắt đầu lại ghi hình.
4. Kiểm thử **cuộc gọi, audio focus, tai nghe/Bluetooth, xoay máy, background/foreground, quyền bị thu hồi, camera bị ứng dụng khác dùng, nhiệt độ, low storage, process death** bằng phương án đúng mức độ.
5. Dùng CameraX/Media3/MediaStore/Activity Result trên Android và AVFoundation/AVAudioSession/AVPlayer/PhotosPicker trên iOS theo các **hợp đồng runtime và lifecycle**, xử lý callback không đồng bộ an toàn.
6. Xác minh **file đầu ra thực sự có thể mở, track audio/video mong đợi, duration/resolution/orientation/codec hợp lệ**, không chỉ kiểm tra file tồn tại và kích thước lớn hơn 0.
7. Kiểm chứng **atomic finalize, xử lý file tạm, sự kiện hoàn thành một lần, retry upload có idempotency và giữ nháp offline** khi lỗi.
8. Định nghĩa test tự động, test thủ công trên thiết bị thật và báo cáo bằng chứng đủ tái hiện mà không thu thập media riêng tư.

## 2. Tình huống xuyên suốt: báo cáo hiện trường có ảnh, video và lời ghi chú

Ứng dụng **Nhật ký hiện trường** có thể tạo báo cáo `CV-057`. Các trường cốt lõi là tiêu đề, mô tả và trạng thái; **ảnh, video tối đa 30 giây và lời ghi âm tối đa 60 giây là tùy chọn**. Người dùng có thể lưu bản nháp bằng chữ nếu camera/mic không khả dụng. Để tránh nhầm lẫn, bài phân biệt rõ:

| Luồng | Hành động | Kết quả hợp lệ |
|---|---|---|
| Ảnh hiện trường | Chụp bằng camera trong app hoặc chọn qua system picker | Một ảnh đã import an toàn, có thể decode và thuộc đúng báo cáo |
| Video hiện trường | Nhấn Quay, có thể dừng trước 30 giây | Một video **finalized** có track video và metadata phù hợp; có audio chỉ nếu đã được bật hợp lệ |
| Ghi âm chú thích | Nhấn Ghi âm, dừng trong tối đa 60 giây | File audio đã finalized, đọc/phát được |
| Xem lại | Người dùng nhấn Play/Pause/Seek | Phát đúng thời điểm, tạm dừng hoặc thông báo lỗi rõ ràng |
| Đính kèm từ thư viện | Người dùng chọn item từ Photo Picker/PhotosPicker/Files | Chỉ item được chọn; không đòi quyền đọc toàn thư viện không cần thiết |
| Lưu nháp | Có thể không đính kèm bất cứ media nào | Ghi chú và outbox local được lưu theo đúng account |
| Đồng bộ | Đẩy các attachment đã finalized và metadata khi có mạng | Chỉ báo server-synced sau ACK đúng operation/attachment |

### 2.1. Fixture dùng chung cho bài thực hành

- `accountScope=test-A`, `noteId=CV-057`, `sessionId=media-s57-01`.
- Người dùng muốn ghi video **30 giây**, độ phân giải mục tiêu **1920×1080**, tốc độ khung hình mục tiêu **30 fps** nếu thiết bị hỗ trợ.
- Phương án ưu tiên là video AVC/H.264 trong container MP4 **nếu platform/codec và workflow hỗ trợ**; không giả định mọi máy đều tạo đúng codec/profile/container này bằng cùng code.
- Bật âm thanh video **chỉ khi có quyền microphone và người dùng chọn ghi âm**; nếu không, đường hợp lệ có thể là **video không tiếng**.
- Ở giây thứ **12**, cuộc gọi/gián đoạn âm thanh xảy ra. Mục tiêu là **không đánh mất bản nháp và không công bố file chưa hoàn tất**. Có cho resume cùng video hay không phải theo policy và khả năng API thực tế, không tự ghép hai đoạn mà không kiểm chứng.
- Trong một ca **độc lập**, thiết bị chỉ còn **15 MB dung lượng trống hữu dụng** trước khi quay; cần kiểm tra lỗi lưu file.
- Một ca **độc lập khác** mất mạng **sau khi file đã finalized nhưng trước server ACK**; phải giữ attachment local và retry đúng định danh.
- Nhiều test có thể dùng **đoạn media giả tổng hợp** không chứa mặt, tiếng nói hay vị trí thật; không quay tài liệu cá nhân.

**Không cộng các ca độc lập thành một lần chạy duy nhất.** Kiểm thử cuộc gọi ở giây 12, hết bộ nhớ, đổi audio route và mất ACK là những **fault injection riêng** trừ khi một ca kết hợp được nêu rõ.

### 2.2. Điều đúng ở mọi thời điểm

- Người dùng **luôn có thể quay về form** và lưu nội dung chữ nếu attachment tùy chọn bị lỗi.
- Chỉ một recording session chủ sở hữu mỗi recorder; không mở hai camera/microphone stream do nhấn Start nhanh.
- File tạm/chưa finalize **không xuất hiện như attachment sẵn dùng** và không được upload như bản hoàn chỉnh.
- Mọi callback phải khớp `sessionId, noteId, accountScope, generation` trước khi cập nhật UI/store.
- Khi user Stop/Hủy/đổi tài khoản, app phải đóng tài nguyên đúng policy và bỏ callback đến muộn.
- Upload metadata và file là các tác vụ có trạng thái độc lập; mất mạng không khiến recorder tự mở lại.

## 3. Các lớp kiểm thử media không thể thay thế cho nhau

| Lớp | Cần xác minh | Ví dụ |
|---|---|---|
| **Capability discovery** | Thiết bị hỗ trợ lens, mic, format, độ phân giải, decoder hay không | Thiếu camera trước; video 4K không khả dụng |
| **Permission/purpose** | Quyền hiện hành đủ cho API và người dùng chọn thao tác | Camera granted nhưng mic denied → silent video |
| **Capture lifecycle** | Start/Stop/Finalize, interruption, exception | Cuộc gọi khi quay, app vào nền |
| **Media integrity** | Mở/giải mã được, duration, tracks, bytes, orientation | File tồn tại nhưng thiếu track video |
| **Playback UX** | Audio route, focus, seek, caption, buffering, error | Rút tai nghe khi đang phát |
| **Storage/import/export** | App-private file, MediaStore/Photos, URI, atomic publish | Hết dung lượng giữa khi ghi |
| **Networking/offline** | Upload retry/idempotency/chunk/ACK | Server nhận file nhưng client mất ACK |
| **Security/privacy** | Owner, retention, EXIF, microphone indicator, logs | Không gửi video thuộc tài khoản A khi B login |
| **Energy/performance** | CPU, RAM, nhiệt, encode, bitrate, dropped frames | 1080p30 làm máy quá nóng |
| **Accessibility** | Trạng thái bằng chữ, controls, captions/transcripts | TalkBack/VoiceOver đọc trạng thái gián đoạn |

**Các tầng có thể cùng thất bại:** file MP4 giải mã được không có nghĩa audio route đúng; UI hiện 00:30 không chứng minh file có duration 30 giây; metadata EXIF rotation đúng không đảm bảo thumbnail và preview hiển thị đúng.

## 4. Ma trận thiết bị: chọn theo rủi ro chứ không theo độ phổ biến

### 4.1. Các trục cần bao phủ

| Trục | Các lớp nên có trong tập kiểm thử | Lý do |
|---|---|---|
| Hệ điều hành | Android các API level thực sự hỗ trợ; iOS các major version nằm trong deployment target | API/permission/lifecycle và media framework thay đổi |
| Nhà sản xuất/driver | Ít nhất hai Android OEM/sensor/codec implementations nếu có thể | Camera HAL, encoder, rotation, thermal khác |
| Phần cứng camera | Camera đơn; nhiều lens; thiếu camera trước; thiếu một feature phụ | Capability khác nhau, không hardcode camera ID |
| Chế độ video | 720p/1080p; 4K chỉ nếu hỗ trợ; 24/30/60 fps khi phù hợp | Bitrate, frame drop, encoder limits |
| Audio | Built-in mic/speaker, wired, USB-C/Lightning audio, Bluetooth khi áp dụng | Audio route/focus/latency/format |
| Media codec | H.264/AVC, HEVC/H.265, AAC; codec khác theo phạm vi sản phẩm | Decode fallback, hardware/software implementations |
| Input format | JPEG/HEIC/PNG, MP4/MOV, video VFR, file có/không audio | Import, thumbnail, orientation, metadata |
| Bộ nhớ | Thiết bị RAM thấp, storage gần đầy, nhiều attachment | OOM, I/O, publish partial, cleanup |
| Hiển thị | Portrait/landscape, nhiều tỷ lệ khung, tablet/foldable nếu hỗ trợ | Preview transform và layout |
| Lifecycle | Foreground, app background, screen lock, process death, app upgrade | Tài nguyên capture/playback tồn tại không |
| Mạng | Offline, chuyển Wi‑Fi/mobile, timeout, 413/429/503, mất ACK | Upload bền vững, retry |
| Chính sách thiết bị | Quyền bị thu hồi, quản trị thiết bị/MDM khi có thể | Không mặc định Settings sửa được |

**Không cần mua mọi thiết bị hiện có** để có chiến lược tốt. Ưu tiên **rủi ro phần cứng/OS/codec**, dữ liệu crashes/telemetry đã được phép, hỗ trợ khách hàng và ngân sách; kết hợp các lớp thử nghiệm tự động, simulator/emulator và máy thật.

### 4.2. Một tập máy tối thiểu minh họa

| Mã máy thử | Lớp thiết bị cần chọn | Tập trung kiểm tra |
|---|---|---|
| **DEV-A1** | Android phổ biến, API/target hỗ trợ thấp nhất | CameraX bind, permissions, MediaStore, legacy fallback |
| **DEV-A2** | Android đời mới, camera/encoder đa khả năng | Orientation, video 1080p, HEVC/AVC, thermal |
| **DEV-A3** | Android OEM khác, RAM/storage hạn chế | Memory pressure, codec quirks, 15 MB free |
| **DEV-I1** | iPhone chạy iOS thấp nhất còn được hỗ trợ | AVCaptureSession, audio interruption, PhotosPicker |
| **DEV-I2** | iPhone iOS mới, nhiều camera/HEIC/HEVC | Format compatibility, lens switching, permission changes |
| **DEV-I3** | iPad/thiết bị iOS khác nếu sản phẩm hỗ trợ | Rotation, multitasking, audio route, UI sizing |
| **SIM-A/SIM-I** | Emulator/Simulator | Unit/UI state, mock stream, permission flow; **không dùng để kết luận camera/codec/thermal thật** |

Các ID trên là **lớp máy cần chọn**, không phải tên sản phẩm thực tế hoặc kết quả đã đo. Khi lập test plan thật, điền model, chipset/codec capability, camera facing, OS/build, RAM, free space, nhiệt độ và app version. Nếu phạm vi chỉ có điện thoại, `DEV-I3` có thể N/A nhưng cần ghi lý do.

### 4.3. Test coverage không bằng số lượng máy

Ba máy cùng hãng/cùng SoC và Android version gần nhau có thể phát hiện ít lỗi hơn hai máy khác camera HAL/encoder. Mỗi lỗi/feature cần map sang **khả năng gây lỗi**; ghi rõ điều kiện N/A:

- Test 4K phải `N/A` nếu camera/encoder không hỗ trợ 4K.
- Test camera front/back chỉ chạy khi máy có camera tương ứng.
- Test Bluetooth route chỉ chạy trên máy/thiết bị ngoại vi có hỗ trợ và cấu hình được.
- Test iOS limited Photos cần điều kiện OS/phạm vi phù hợp; PhotosPicker không bắt buộc xin full PhotoKit permission.
- Test system kill khác với user force-quit; không thể giả lập cả hai bằng việc bấm Stop trong debugger.

## 5. Hợp đồng chức năng và dữ liệu đầu ra

Trước khi viết test, cần thống nhất expected output, nếu không mỗi tester sẽ tự suy nghĩa “đã ghi” khác nhau.

| Đối tượng | Điều kiện hợp lệ | Không được mặc định |
|---|---|---|
| Ảnh | File decode được, dimensions/orientation đúng, owner đúng, checksum sau import | File có đuôi .jpg nghĩa là dữ liệu JPEG hợp lệ |
| Video | Container parse được, có video track, duration hợp lý, rotation metadata được xử lý | Video có bytes lớn hơn 0 chắc chắn phát được |
| Audio | Track/format đúng, playback nghe được trên route mong đợi, duration hợp lý | Micro granted có nghĩa audio đã được ghi |
| Recording state | Start acknowledged, Stop/finalize completed, lỗi được phân loại | UI đổi chữ “Saved” ngay sau nút Stop |
| File publish | Từ temp sang ready chỉ sau validate/publish thành công | `MediaStore IS_PENDING=0` nghĩa mọi dữ liệu nghiệp vụ hợp lệ |
| Upload | Operation/attachment ID trùng khớp receipt, backend kiểm tra quyền | HTTP timeout là upload chắc chắn thất bại |
| Playback | Player ready/playing/paused/ended/error đúng intent và audio route | Playback callback end tương đương file đã download đủ |

### 5.1. Metadata tối thiểu của một attachment

```text
MediaAttachment {
  accountScope          // owner/tenant opaque
  noteId                // CV-057
  attachmentId          // UUID sinh ổn định trước upload
  captureSessionId      // mỗi lần chụp/ghi có ID riêng
  kind                  // PHOTO / VIDEO / AUDIO
  localFileRef          // đường dẫn app-private do app quản lý, không lưu raw provider path mù
  containerMime         // loại xác định từ parser/contract, không chỉ từ tên file
  byteLength            // sau finalize
  checksumSHA256        // trên bytes finalized nếu business cần
  durationMs?           // media time, không suy từ thời gian wall clock của UI
  width?, height?       // decoded/display dimensions theo contract
  orientation?          // rotation/crop transform, không bỏ qua
  hasAudioTrack?        // video có thể hợp lệ mà không tiếng
  captureStatus         // TEMP / FINALIZING / READY / INVALID / CANCELLED
  uploadStatus          // LOCAL / PENDING / SENDING / ACK_UNKNOWN / SYNCED
  serverRevision?
  createdAt             // nguồn thời gian được chỉ rõ
}
```

**Tách captureStatus và uploadStatus.** Một video có thể `READY + PENDING`: đã xem lại được trên máy nhưng chưa lên server. Một video `TEMP + LOCAL` chưa được dùng làm attachment hoàn chỉnh, dù màn hình có thumbnail tạm. Một `READY + SYNCED` chỉ hợp lệ khi có ACK đúng định danh.

### 5.2. Định nghĩa “30 giây” cần thực tế

Trong fixture, “quay tối đa 30 giây” là **giới hạn thời lượng media do nghiệp vụ yêu cầu**, không phải lời hứa encoder trả chính xác `duration=30.000 ms`. Quay có startup delay, timestamp/timebase và finalize; test nên đặt một khoảng dung sai **được định nghĩa trước** theo thiết bị/đầu ra, ví dụ bằng hàm policy:

```text
Expected:
  user requested targetDuration = 30 s
  actualDuration = measured from decoded media timeline
  maxAllowedDuration = configured business rule
  tolerance = documented test tolerance, not assumed exactly zero
  recording ended early due to interruption -> mark INTERRUPTED/PARTIAL
```

Không dùng một stopwatch UI làm nguồn duy nhất xác nhận codec media duration; có thể dùng công cụ probe track time và playback kiểm chứng. Nếu user dừng ở giây 12, không tuyên bố video 30 giây đã ghi đủ.

## 6. Nhận diện các loại gián đoạn và policy ứng dụng

Không phải gián đoạn nào cũng có cùng lựa chọn phục hồi. Một **audio focus loss** khi đang phát nhạc khác với một **AVCaptureSession interruption** khi đang quay và khác với việc **file output hết dung lượng**.

| Tác nhân | Điều có thể xảy ra | Phản ứng an toàn mặc định |
|---|---|---|
| Cuộc gọi/ứng dụng dùng mic | Capture audio tạm dừng/bị ngắt; playback đổi route/focus | Ghi trạng thái interrupted; không tự tiếp tục mic nếu policy không cho |
| App vào nền | Camera có thể bị hạn chế/đóng; UI ngừng hiển thị | Stop/finalize/cancel theo feature & OS capability, giữ nháp |
| Màn hình khóa | Foreground capture có thể dừng hoặc thay behavior | Không giả định quay tiếp; test và hiện trạng thái rõ |
| Xoay màn hình/fold/unfold | UI view recreation, preview transform thay | Không tạo recording thứ hai, preserve session owner |
| Thu hồi quyền camera/mic | API throw/stop/không mở được | Đóng resource; fallback; không retry prompt vô hạn |
| Camera đang bị app khác chiếm | Bind/open thất bại hoặc session interrupted | Báo camera bận; không mất draft |
| Rút tai nghe/Bluetooth disconnect | Audio route chuyển; playback có thể ra loa | Pause/safe route policy, tôn trọng lựa chọn user |
| Audio focus bị mất | Player nên pause/duck theo luật sản phẩm và focus type | Không tăng volume đột ngột |
| Sensor/thermal/encoder overload | Frame drop, recording error, chất lượng suy giảm | Dừng/finalize/đánh dấu quality; không ghi thành công giả |
| Storage full/permission URI hết hạn | Ghi file thất bại, import không đọc được | Không publish partial; giữ văn bản và báo lỗi |
| Network drop/timeout | Upload thất bại hoặc ACK unknown | Giữ media finalized và outbox; retry cùng operation |
| Process death/app crash | Callback cuối có thể không chạy | Recovery journal để dò file tạm; không mặc định thành công |
| User hủy/đổi account | Session không còn owner hợp lệ | Drop callbacks cũ, dọn file và auth theo scope |

**Nguyên tắc tự động resume:** sau gián đoạn, chỉ resume khi **API cho phép, quyền vẫn hợp lệ, người dùng vẫn muốn tiếp tục, session owner còn hiệu lực và container/recorder giữ được tính toàn vẹn**. Không tự resume micro/camera chỉ vì app trở lại foreground.

## 7. State machine kiểm thử được cho phiên ghi media

Một Boolean `isRecording` thường quá yếu: nó không phân biệt **đang chuẩn bị phần cứng**, **đang ghi**, **đang finalize file**, **bị OS ngắt**, **người dùng hủy** và **đã lưu an toàn**. Nếu UI chuyển từ Recording sang Saved ngay khi bấm Stop, một encoder có thể vẫn đang ghi index/container metadata.

### 7.1. Các trạng thái đề xuất

| State | Ý nghĩa | Những thao tác hợp lệ |
|---|---|---|
| `IDLE` | Không giữ thiết bị capture, chưa có session | Start, chọn media có sẵn |
| `PREPARING` | Kiểm tra quyền, hardware, output file, codec | Cancel, error; không Start lặp |
| `RECORDING` | API xác nhận đang ghi và có session owner | Stop, Pause nếu hỗ trợ, handle interruption |
| `PAUSED` | User chủ động pause và API hỗ trợ | Resume, Stop, Cancel |
| `INTERRUPTED` | OS/resource hoặc policy buộc ngừng | Finalize/Cancel/đề nghị quay clip mới |
| `FINALIZING` | Encoder/container và file còn đang đóng | Không upload/publish như READY; chờ result |
| `READY` | File pass validation, gắn đúng owner và lưu bền vững | Preview, confirm attachment, enqueue upload |
| `INVALID` | Finalize fail hoặc file không đạt policy | Giữ thông báo; cleanup/quarantine |
| `CANCELLED` | User hủy, session cũ không còn hợp lệ | Cleanup file tạm và return form |

**Một số API phát callback Record start/Stop/finalize khác nhau**, nên state machine nằm ở application coordinator, còn platform adapter chuyển sự kiện API sang domain events. Không lấy UI event “đã bấm Stop” làm camera API đã đóng resource.

### 7.2. Sơ đồ luồng

```mermaid
stateDiagram-v2
    [*] --> IDLE
    IDLE --> PREPARING: User Start
    PREPARING --> RECORDING: Platform started
    PREPARING --> INVALID: Permission/hardware/output fail
    PREPARING --> CANCELLED: User cancel
    RECORDING --> PAUSED: User pause + platform supports
    PAUSED --> RECORDING: User resume + validation
    RECORDING --> INTERRUPTED: OS interruption/resource loss
    PAUSED --> INTERRUPTED: OS interruption
    RECORDING --> FINALIZING: User Stop/deadline
    PAUSED --> FINALIZING: User Stop
    INTERRUPTED --> FINALIZING: Safe finalization possible
    INTERRUPTED --> CANCELLED: No usable output/user cancels
    FINALIZING --> READY: Finalize + integrity pass
    FINALIZING --> INVALID: Error/invalid output
    READY --> IDLE: Session closed/new action
    INVALID --> IDLE: Acknowledge + cleanup
    CANCELLED --> IDLE: Cleanup complete
```

**Không ép API phải có mọi nhánh**: có nền tảng/encoder không hỗ trợ resume/pausing cho kiểu output hiện tại. Khi đó nút Pause cần ẩn hoặc chuyển thành Stop có giải thích; không “tạm dừng” bằng cách ngừng nhận frame nhưng vẫn để audio và file timeline chạy mà không có contract.

### 7.3. Các bất biến cho state machine

| Mã | Bất biến | Cách kiểm chứng |
|---|---|---|
| **INV-01** | Cùng một recorder/session không có hai lệnh Start đồng thời | Nhấn Start rất nhanh 10 lần |
| **INV-02** | Callback chỉ xử lý nếu `sessionId + accountScope + generation` còn khớp | Logout/login, rotate, callback tới muộn |
| **INV-03** | Không `READY` trước khi `Finalize + IntegrityCheck` thành công | Drop encoder/giả lỗi file |
| **INV-04** | `Stop` idempotent; chỉ enqueue một finalize intent cho session | Bấm Stop hai lần, deadline cùng lúc |
| **INV-05** | `CANCELLED/INVALID` không được upload như file hoàn chỉnh | Kiểm tra outbox |
| **INV-06** | Mỗi output có attachmentId ổn định, retry upload không tạo attachment mới | Mất ACK |
| **INV-07** | Rời foreground dừng/release theo policy, không giữ camera vô chủ | App background/device trace |
| **INV-08** | Playback và recording không tự chiếm audio route ngoài chính sách | Incoming call/rút tai nghe |
| **INV-09** | Bản nháp chữ tồn tại độc lập với attachment | Camera/mic/encoder fail |
| **INV-10** | Không lưu content URI hoặc file chưa có quyền đọc bền vững như một attachment “ready” | Picker/cloud import/restart |
| **INV-11** | Metadata media có provenance và đơn vị rõ; không trust filename/MIME từ user | File giả .mp4 nhưng data sai |
| **INV-12** | File/summary của A không được xử lý bởi callback hoặc token của B | Account switch |

### 7.4. Pseudocode coordinator chống callback cũ

```text
onUserStart(noteId, accountScope):
  if session.state not IDLE: ignore duplicate
  session = new Session(id, noteId, accountScope, generation)
  persist session intent PREPARING if recovery policy requires
  platform.prepareAndStart(session)

onPlatformEvent(event):
  current = getCurrentSession()
  if event.sessionId != current.id: discard stale event
  if current.accountScope != activeAccount: discard and release
  if event.generation != current.generation: discard
  transition only if event allowed in state machine

onUserStop() or onDeadline():
  mark stopping once
  platform.stop(session)
  await platform finalize outcome
  if validated file:
      transaction: mark READY + attachment local metadata
  else:
      mark INVALID and cleanup/quarantine

onUserConfirmAttachment():
  if captureStatus != READY: reject
  transaction: attach to note + enqueue upload with stable operationId
```

Đây là **pseudocode thiết kế**, không phải đoạn code compile được; điểm quan trọng là **platform result** khác với **ý định user** và **quyết định publish**. Nếu thiết bị bị mất nguồn giữa Stop và Finalize, app có thể không nhận callback: cần recovery journal thay vì giả định một callback luôn đến.

## 8. Những gián đoạn cần định nghĩa chính sách cụ thể

### 8.1. Cuộc gọi đến khi quay video có tiếng

Trước cuộc gọi, app đang ghi video 1080p30 có audio. Một cuộc gọi có thể gây:

- Audio focus/microphone resource bị chiếm hoặc audio recording error.
- Camera session/recorder bị system interrupt hoặc hoạt động khác theo device/OS.
- Thời gian file video/audio bị ngắt quãng không tương đương elapsed wall time.
- UI nhận nhiều callback (pause, stop, error, finalize) theo thứ tự cần xử lý.

**Policy an toàn của bài:** khi có cuộc gọi/interrupt làm session không còn ghi hợp lệ, **dừng/finalize output hiện có nếu API cho phép**, sau đó validate. Nếu video ngắn 12 giây decode được, gắn nhãn **“Bản ghi bị gián đoạn, dài khoảng 12 giây”** và để user chọn giữ clip riêng hoặc quay lại; không tự nối thành “video 30 giây hoàn chỉnh”. Nếu file hỏng, đánh dấu INVALID và vẫn giữ ghi chú chữ. Khi cuộc gọi kết thúc **không tự bật lại micro/camera** khi user chưa chủ động.

### 8.2. Thay đổi route khi đang phát

Khi user nghe lời ghi âm qua tai nghe và rút dây hoặc Bluetooth disconnect, điện thoại có thể chuyển sang loa ngoài. Trong ứng dụng có âm thanh nhạy cảm, đó là một rủi ro **lộ nội dung**. Có thể thiết kế **pause khi output route chuyển sang loa ngoài** rồi hiển thị “Tai nghe đã ngắt kết nối — nhấn Tiếp tục để phát qua loa”. Trường hợp user cố ý chọn loa ngoài là intent khác.

Không áp quy tắc “pause mọi route change” máy móc nếu sản phẩm có chức năng accessibility/speakerphone hợp lệ; **ghi rõ policy theo loại audio và user choice**, rồi test.

### 8.3. Xoay máy trong khi ghi

Thay đổi orientation có thể:

- Làm Activity recreation/SwiftUI layout update.
- Cần cập nhật preview transform/crop và target rotation metadata.
- Thay đổi tỉ lệ hiển thị chứ không nhất thiết thay độ phân giải sensor.
- Không cho phép tạo lại recorder chỉ vì UI mới được compose/render.

Nên giữ **session/recorder owner độc lập khỏi view ngắn hạn** và bind preview theo lifecycle phù hợp. Test hai trường hợp: **xoay khi preview** và **xoay khi đang recording**. Nếu sản phẩm chọn “khóa hướng ghi trong clip”, cần xử lý rotation metadata để playback đúng; nếu hỗ trợ đổi hướng giữa clip, phải kiểm chứng actual output trên từng API.

### 8.4. Storage full, thermal và app bị kill

- **Storage full:** API có thể thất bại giữa quá trình ghi; file tồn tại nhưng container index chưa được đóng. Không publish như READY.
- **Thermal:** có thể làm encode drop frames/throttling; capture quality và energy cần đánh giá trên thiết bị thật, không suy từ emulator.
- **Process death:** không có guarantee callback finalize hoặc cleanup chạy. Khi app mở lại, quét **journal có phạm vi app**, không dò toàn bộ filesystem; đánh dấu session chưa có READY/receipt là INCOMPLETE, thử validate/quarantine theo policy.
- **User force-stop/force-quit:** khác system kill, có thể làm OS ngừng background work; chỉ nói có thể retry khi app có cơ hội phù hợp, không hứa tự phục hồi trong một số giây.

## 9. Android CameraX: lifecycle, capability và recording events

CameraX là một lựa chọn native Android để phát triển camera preview/photo/video. API và dependency có thể thay đổi theo phiên bản AndroidX; mã trong bài dùng **cấu trúc minh họa theo CameraX VideoCapture/Recorder**, không khẳng định có thể dán nguyên vào mọi phiên bản dự án và chạy mà không bổ sung lifecycle, executor, camera permission, dependency cùng xử lý lỗi.

### 9.1. Capability gate trước khi mở camera

1. Kiểm tra OS permission `CAMERA` (và `RECORD_AUDIO` nếu user muốn track audio).
2. Kiểm tra camera facing mong muốn có trên thiết bị.
3. Xác định use cases hỗ trợ: preview, image capture và video recording có thể giới hạn khi bind đồng thời.
4. Chọn quality/config được CameraX/Camera2/camera provider báo hỗ trợ thay vì hardcode 4K.
5. Bind vào `LifecycleOwner` còn hiệu lực; không giữ camera khi màn hình đã rời foreground.
6. Kiểm tra output file và chỗ trống, nhưng **preflight free space không thay được runtime I/O error handling**.

### 9.2. Ví dụ Kotlin dùng CameraX Recorder và sự kiện Finalize

```kotlin
import android.content.Context
import android.net.Uri
import androidx.camera.core.CameraSelector
import androidx.camera.lifecycle.ProcessCameraProvider
import androidx.camera.video.FileOutputOptions
import androidx.camera.video.PendingRecording
import androidx.camera.video.Recorder
import androidx.camera.video.VideoCapture
import androidx.camera.video.VideoRecordEvent
import androidx.camera.video.Quality
import androidx.core.content.ContextCompat
import androidx.lifecycle.LifecycleOwner
import java.io.File
import java.util.concurrent.Executor

data class RecordingOutcome(
    val sessionId: String,
    val file: File,
    val success: Boolean,
    val mediaUri: Uri?
)

fun prepareVideoUseCase(): VideoCapture<Recorder> {
    val recorder = Recorder.Builder()
        .setQualitySelector(
            androidx.camera.video.QualitySelector.from(Quality.HD)
        )
        .build()
    return VideoCapture.withOutput(recorder)
}

fun bindVideoPreviewAndCapture(
    provider: ProcessCameraProvider,
    lifecycleOwner: LifecycleOwner,
    preview: androidx.camera.core.Preview,
    capture: VideoCapture<Recorder>
) {
    provider.unbindAll()
    provider.bindToLifecycle(
        lifecycleOwner,
        CameraSelector.DEFAULT_BACK_CAMERA,
        preview,
        capture
    )
}

// Fragment illustrates a session; caller must own lifecycle/state.
fun startVideoWithCameraX(
    context: Context,
    capture: VideoCapture<Recorder>,
    sessionId: String,
    target: File,
    withAudio: Boolean,
    onOutcome: (RecordingOutcome) -> Unit
): androidx.camera.video.Recording {
    val options = FileOutputOptions.Builder(target).build()
    var pending: PendingRecording =
        capture.output.prepareRecording(context, options)
    if (withAudio) {
        // Call only when RECORD_AUDIO permission has been checked.
        pending = pending.withAudioEnabled()
    }
    val executor: Executor = ContextCompat.getMainExecutor(context)
    return pending.start(executor) { event ->
        if (event is VideoRecordEvent.Finalize) {
            val ok = !event.hasError()
            onOutcome(
                RecordingOutcome(
                    sessionId = sessionId,
                    file = target,
                    success = ok,
                    mediaUri = event.outputResults.outputUri
                )
            )
        }
    }
}
```

**Điểm cần hiểu và bổ sung trong app thực:**

- Kiểm tra `CAMERA` trước bind; với audio, kiểm tra `RECORD_AUDIO` đúng lúc và **không gọi `withAudioEnabled()` khi chưa được cấp**. Nếu mic denied mà feature cho silent video, hãy bắt đầu recording không audio và đánh dấu metadata rõ.
- `Quality.HD` ở ví dụ là **một quality selector minh họa**, không bảo đảm đúng 1080p; với 1080p khi hỗ trợ, dùng quality phù hợp và query capabilities. Không giả định UI “1080p” nếu recorder được fallback.
- `provider.unbindAll()` có thể làm ngắt recording đang chạy. Gọi nó khi chuẩn bị/bind đúng vòng đời, **không gọi mỗi lần recomposition/xoay máy** nếu session đang hoạt động.
- `FileOutputOptions` chỉ nên ghi vào **staging file app-private có owner**, không ghi đè file sẵn có. Cần đảm bảo đường dẫn/khả năng ghi và retention.
- `VideoRecordEvent.Finalize` có thể mang lỗi nhưng vẫn có file partial. `success=true` chỉ là **kết quả finalize API**, chưa thay thế bước mở/đọc kiểm tra track/duration và quyền sở hữu.
- Caller giữ instance `Recording`, gọi `stop()` khi user/timeout/lifecycle quyết định. Không bỏ reference làm không thể điều khiển recorder.
- Đoạn code không có state machine, stop timeout, pending-op journal, quality fallback, camera provider init hoặc permission request; **không phải ứng dụng hoàn chỉnh đã compile/test**.

### 9.3. Android: quản lý Stop và Finalize một lần

```kotlin
import androidx.camera.video.Recording
import java.util.concurrent.atomic.AtomicBoolean

class RecordingHandle(
    val sessionId: String,
    private val recording: Recording
) {
    private val stopRequested = AtomicBoolean(false)

    fun requestStop(): Boolean {
        if (!stopRequested.compareAndSet(false, true)) return false
        recording.stop()
        return true
    }

    fun isStopping(): Boolean = stopRequested.get()
}
```

Đây là ví dụ **chặn hai lệnh Stop đồng thời**, không kiểm soát mọi race START/PREPARING/FINALIZE. Nếu platform Finalize đến trước call Stop do error hoặc app bị kill, coordinator vẫn cần xử lý. Không xóa file staging ngay khi bấm Stop: encoder có thể còn đang finalize.

### 9.4. CameraX và Activity recreation

- Sở hữu session ở một component được thiết kế cho lifecycle, **không để `Composable body` tự mở camera** mỗi lần recomposition.
- Tách **preview surface** (gắn với view lifecycle) và **recording session owner** (theo chính sách ứng dụng). Trên một số API, unbind/rebind use cases làm ghi hình bị gián đoạn; đừng hứa giữ recording qua rotation nếu implementation không hỗ trợ/không được kiểm chứng.
- Khi Activity chuyển background, đánh giá chính sách Android về camera/background/foreground services và đối tượng người dùng; với phiên 30 giây của bài, lựa chọn dễ kiểm soát là **dừng có thông báo**.
- Sau thay đổi cấu hình, đọc lại state từ coordinator/repository, không lấy cờ UI cũ làm bằng chứng camera vẫn đang chạy.

### 9.5. Android: chọn ảnh qua hệ thống là đường độc lập

Nếu user muốn đính kèm ảnh mà không cần chụp camera:

```kotlin
import android.net.Uri
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.PickVisualMediaRequest
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable

@Composable
fun AddExistingPicture(onChosen: (Uri) -> Unit) {
    val picker = rememberLauncherForActivityResult(
        ActivityResultContracts.PickVisualMedia()
    ) { uri: Uri? ->
        if (uri != null) onChosen(uri)
        // Null is a cancel/no selection, not "camera permission denied".
    }
    Button(onClick = {
        picker.launch(
            PickVisualMediaRequest(
                ActivityResultContracts.PickVisualMedia.ImageOnly
            )
        )
    }) { Text("Chọn ảnh có sẵn") }
}
```

Photo Picker có thể dùng cơ chế được hỗ trợ/fallback tùy OS/AndroidX. URI có thể do content provider/cloud phục vụ, **không dùng `File(uri.path!!)`**. Import an toàn vào app-private storage khi còn quyền, kiểm chứng kích thước/định dạng, rồi gắn attachment ID. Người dùng hủy picker không phải lỗi camera và không được làm mất phần chữ của báo cáo.

## 10. Android: kiểm tra định dạng và tính toàn vẹn file trước khi publish

### 10.1. Kiểm chứng khác nhau giữa “tồn tại”, “parse được” và “phát được”

Với một video đã finalize:

1. File có tồn tại và đọc được bằng app owner?
2. Kích thước có lớn hơn một ngưỡng hợp lý và dưới giới hạn sản phẩm không?
3. Trình parser đọc container và track video/audio thành công?
4. MIME/codec/profile, width/height, rotation và duration có thuộc tập hỗ trợ?
5. Chọn một số frame/segment và **decode thực tế** được không?
6. Audio có tiếng khi user yêu cầu audio, hoặc chủ đích không có audio nếu mic denied?
7. Clip có bị truncated/corrupt sau lỗi I/O/finalize không?
8. Playback qua UI và các route được hỗ trợ có đúng không?

Mỗi lớp có mức bằng chứng khác nhau. `MediaMetadataRetriever` trả duration hợp lý **không đảm bảo mọi frame phát được**. Một bài test end-to-end cần decode/playback ít nhất những đoạn đại diện, đặc biệt các file sau interruption.

### 10.2. Android MediaExtractor: kiểm tra track video trong file app-private

```kotlin
import android.media.MediaExtractor
import android.media.MediaFormat
import java.io.File
import java.io.IOException

data class TrackInspection(
    val videoTrackCount: Int,
    val audioTrackCount: Int,
    val videoMimes: List<String>,
    val audioMimes: List<String>
)

fun inspectTracks(file: File): TrackInspection {
    require(file.isFile && file.length() > 0L)
    val extractor = MediaExtractor()
    return try {
        extractor.setDataSource(file.absolutePath)
        var video = 0
        var audio = 0
        val videoMimes = mutableListOf<String>()
        val audioMimes = mutableListOf<String>()
        for (index in 0 until extractor.trackCount) {
            val format = extractor.getTrackFormat(index)
            val mime = format.getString(MediaFormat.KEY_MIME) ?: continue
            when {
                mime.startsWith("video/") -> {
                    video++
                    videoMimes += mime
                }
                mime.startsWith("audio/") -> {
                    audio++
                    audioMimes += mime
                }
            }
        }
        TrackInspection(video, audio, videoMimes, audioMimes)
    } catch (e: RuntimeException) {
        throw IOException("Không phân tích được track media", e)
    } finally {
        extractor.release()
    }
}
```

**Giới hạn của code:** đây là **parse-level inspection**, không đọc/giải mã hết sample hoặc xác minh thời lượng. Với container hỗ trợ nhưng DRM, track lạ hoặc codec không decode được, parser vẫn có thể thấy track. `File.length()>0` không ngăn file bị hỏng. Hàm chỉ xử lý **file app-private mà app được quyền đọc**, không tự lấy `content://` URI của provider làm filesystem path. Nếu file từ SAF/Photo Picker, import an toàn hoặc dùng overload `FileDescriptor`/URI đúng contract.

### 10.3. Duration và orientation

Android có thể dùng `MediaMetadataRetriever` để đọc metadata của file/URI có quyền:

```kotlin
import android.media.MediaMetadataRetriever
import java.io.File

data class VideoMetadata(
    val durationMs: Long?,
    val rotationDegrees: Int?,
    val width: Int?,
    val height: Int?
)

fun readVideoMetadata(file: File): VideoMetadata {
    val retriever = MediaMetadataRetriever()
    return try {
        retriever.setDataSource(file.absolutePath)
        fun readInt(key: Int): Int? =
            retriever.extractMetadata(key)?.toIntOrNull()

        VideoMetadata(
            durationMs = retriever.extractMetadata(
                MediaMetadataRetriever.METADATA_KEY_DURATION
            )?.toLongOrNull(),
            rotationDegrees = readInt(
                MediaMetadataRetriever.METADATA_KEY_VIDEO_ROTATION
            ),
            width = readInt(
                MediaMetadataRetriever.METADATA_KEY_VIDEO_WIDTH
            ),
            height = readInt(
                MediaMetadataRetriever.METADATA_KEY_VIDEO_HEIGHT
            )
        )
    } finally {
        retriever.release()
    }
}
```

Nếu metadata thiếu/âm/bất thường, **không điền mặc định 30.000 ms, rotation=0 hay width=1920**. Hãy đánh dấu quality/unsupported và thử decode theo policy. File video quay portrait có thể có chiều pixel lưu theo một orientation khác với khung hình hiển thị; test phải kiểm tra **view hiển thị đúng** chứ không chỉ so width/height với con số mong đợi.

### 10.4. Atomic publish và MediaStore trên Android

Quy trình an toàn cho clip từ `FileOutputOptions`:

```text
CameraX writes staging file in app-private storage
    |
    v
VideoRecordEvent.Finalize (success/failure)
    |
    +-- failure --> mark INVALID + quarantine/cleanup
    |
    v
Validate tracks, container, duration, size, owner
    |
    +-- invalid --> keep note draft, no READY attachment
    |
    v
Persist READY metadata with stable attachmentId
    |
    +--> upload outbox if user has confirmed attach
    |
    +--> optional export/publish to MediaStore
```

Nếu cần đưa file thành mục công khai trong thư viện thiết bị trên Android 10/API 29+ (theo scoped-storage contract), một mẫu dùng `IS_PENDING`:

```kotlin
import android.content.ContentValues
import android.content.Context
import android.os.Build
import android.provider.MediaStore
import android.net.Uri
import java.io.File
import java.io.IOException

fun publishValidatedVideoToMediaStore(
    context: Context,
    source: File,
    displayName: String
): Uri {
    require(Build.VERSION.SDK_INT >= 29)
    require(source.isFile && source.length() > 0L)

    val resolver = context.contentResolver
    val values = ContentValues().apply {
        put(MediaStore.MediaColumns.DISPLAY_NAME, displayName)
        put(MediaStore.MediaColumns.MIME_TYPE, "video/mp4")
        put(MediaStore.MediaColumns.IS_PENDING, 1)
    }
    val uri = resolver.insert(
        MediaStore.Video.Media.EXTERNAL_CONTENT_URI, values
    ) ?: throw IOException("Không tạo được MediaStore item")

    try {
        resolver.openOutputStream(uri, "w")?.use { destination ->
            source.inputStream().use { input ->
                input.copyTo(destination)
            }
        } ?: throw IOException("Không mở được output stream")

        val publishValues = ContentValues().apply {
            put(MediaStore.MediaColumns.IS_PENDING, 0)
        }
        if (resolver.update(uri, publishValues, null, null) != 1) {
            throw IOException("Không publish được video")
        }
        return uri
    } catch (failure: Exception) {
        // Chỉ xóa URI vừa tạo của tác vụ này.
        runCatching { resolver.delete(uri, null, null) }
        throw failure
    }
}
```

Hàm giả định **source đã được validate** và thật sự là MP4; `MIME_TYPE="video/mp4"` không có khả năng biến dữ liệu hỏng thành MP4. Cần xử lý tên file đáng tin, hạn mức và I/O off-main-thread, policy lưu bản gốc, storage volume và các thiết bị/OS cũ hơn. Sau lỗi mở stream, code cố dọn đúng URI do mình tạo; trong trường hợp process chết trước cleanup, app cần reconciliation các pending items **thuộc app** theo chính sách/quyền, không xóa media người dùng khác.

**Không công bố file vào MediaStore nếu người dùng chỉ muốn lưu attachment riêng trong app.** Public gallery và app-private note attachment là hai mục đích khác nhau, với quyền riêng tư khác nhau.

## 11. Android: phát lại media và âm thanh bị gián đoạn

### 11.1. Media3/ExoPlayer không đồng nghĩa cuộc gọi sẽ không ảnh hưởng

Với Android Media3 ExoPlayer, một cấu hình playback có thể nhờ player quản lý **audio focus** và **becoming noisy** (ví dụ tai nghe bị ngắt), nhưng ứng dụng vẫn phải có state và chính sách rõ:

```kotlin
import android.content.Context
import androidx.media3.common.AudioAttributes
import androidx.media3.common.C
import androidx.media3.common.MediaItem
import androidx.media3.common.Player
import androidx.media3.exoplayer.ExoPlayer

fun createMemoPlayer(
    context: Context,
    mediaUri: android.net.Uri,
    listener: Player.Listener
): ExoPlayer {
    val player = ExoPlayer.Builder(context).build()
    val attributes = AudioAttributes.Builder()
        .setUsage(C.USAGE_MEDIA)
        .setContentType(C.AUDIO_CONTENT_TYPE_SPEECH)
        .build()
    player.setAudioAttributes(
        attributes,
        true // let ExoPlayer handle audio focus
    )
    player.setHandleAudioBecomingNoisy(true)
    player.addListener(listener)
    player.setMediaItem(MediaItem.fromUri(mediaUri))
    player.prepare()
    player.playWhenReady = false
    return player
}
```

**Code là setup mẫu**, chưa bao gồm lifecycle owner, foreground/background playback policy, player release và error state UI. Ví dụ audio memo dùng `USAGE_MEDIA` + speech; các loại nội dung như accessibility guidance, communication hoặc alarm có policy khác và không nên copy bừa audio attributes. Media3 version có thể thay API, cần đối chiếu dependency/SDK của dự án.

### 11.2. Những trạng thái cần kiểm tra bằng listener

```kotlin
import androidx.media3.common.PlaybackException
import androidx.media3.common.Player

class MemoPlayerEvents(
    private val onEnded: () -> Unit,
    private val onError: (String) -> Unit,
    private val onReady: () -> Unit
) : Player.Listener {
    override fun onPlaybackStateChanged(state: Int) {
        when (state) {
            Player.STATE_READY -> onReady()
            Player.STATE_ENDED -> onEnded()
        }
    }

    override fun onPlayerError(error: PlaybackException) {
        onError("Không thể phát nội dung này")
    }
}
```

Sự kiện `STATE_READY` có nghĩa player sẵn sàng theo trạng thái hiện tại, **không chứng minh toàn bộ file/URL đã tải xong**; một media stream có thể lỗi ở phút thứ hai. `STATE_ENDED` không phải lệnh xóa file hoặc ACK upload. Playback error phải giữ form/attachment reference để user thử lại hoặc chọn phương án khác.

### 11.3. Kiểm thử audio route

| Tình huống | Đầu vào | Điều cần quan sát |
|---|---|---|
| Built-in speaker | Không có tai nghe | Volume policy, không phát khi chưa được user chọn |
| Tai nghe có dây | Cắm trước Play | Audio đi đúng route, không gây tiếng chồng |
| Rút tai nghe khi đang Play | Audio becoming noisy | Player pause theo policy, không tự phát thông tin nhạy cảm ra loa |
| Bluetooth headset connected | Chọn thiết bị hợp lệ | Route đúng, latency/codec/phone call có thể khác |
| Bluetooth disconnect | Khi Play/Record | Pause/route migration, không crash và không mất note |
| Cuộc gọi đến | Khi phát memo | Audio focus/interruption theo policy; không auto phát lớn sau cuộc gọi |
| User trở lại app | Sau focus loss | Không tự play lại nội dung riêng tư nếu thiếu intent hợp lệ |

**Không coi một emulator/Simulator không gắn thiết bị audio thật là bằng chứng đủ** cho Bluetooth/USB/wired route. Thiết bị ngoại vi và OS settings là một phần của fixture test.

### 11.4. Camera và micro không thể dùng như nhau

Với **video silent** khi microphone permission denied, capture video vẫn có thể hợp lệ nếu sản phẩm định nghĩa có thể quay không tiếng. Nhưng với **voice memo thuần audio**, micro là tài nguyên bắt buộc cho hành động ghi âm; fallback phải là nhập chữ hoặc chọn một file được phép. Đừng tạo một file “audio rỗng” rồi báo thành công.

### 11.5. Android audio focus và capture interruption không phải cùng event

Audio focus thường liên quan đến **playback**, ví dụ mất focus tạm thời hoặc có thể duck; capture micro có thể bị hạn chế bởi microphone privacy controls, concurrent capture policy, permission và phần cứng riêng. **Không suy** rằng chỉ cần ExoPlayer xử lý focus thì CameraX recorder audio luôn tiếp tục chính xác qua cuộc gọi.

## 12. Android: kiểm thử content URI và import media từ nhiều nguồn

Media có thể được chọn từ:

- Android Photo Picker.
- `ACTION_OPEN_DOCUMENT`/Storage Access Framework.
- Camera capture của chính app.
- Một file được chia sẻ từ ứng dụng khác theo Intent/ContentProvider.
- Nguồn cloud với stream chậm hoặc offline.

Mỗi nguồn có **quyền truy cập URI và thời hạn khác nhau**. Một media được chọn nhưng không thể đọc ngay (cloud chưa tải, user hủy, revoked permission) phải có lỗi riêng, **không bị lẫn thành lỗi codec hoặc lỗi mất mạng upload backend**.

### 12.1. Các ca import bắt buộc

1. Provider trả URI hợp lệ với MIME hợp lý và file có thể decode.
2. URI không có path dùng được như file thường: dùng ContentResolver.
3. User hủy picker: giữ draft, không tạo attachment placeholder.
4. Provider trả content stream rỗng hoặc ngắt giữa chừng.
5. File bị gắn đuôi JPG/MP4 sai nội dung thật.
6. Media có kích thước cực lớn, pixel count cao hoặc ảnh bị nén bất thường: chống OOM.
7. Video có codec profile không decode được hoặc không có audio track.
8. Ảnh HEIC có orientation/metadata; JPEG có EXIF rotation/GPS.
9. App vào nền/đổi account trong lúc import.
10. Sau restart, file đã import vẫn tồn tại nếu app đã báo đã lưu.

**Không giữ permission URI vô thời hạn theo suy đoán.** Với `ACTION_OPEN_DOCUMENT`, có thể dùng persistable URI permission khi contract/flags cho phép; Photo Picker có semantics truy cập khác. Nếu attachment phải sống offline lâu, **import/copy an toàn vào app-private storage** khi có quyền, và quản lý file theo owner.

### 12.2. Kiểm tra memory pressure trong import

Ảnh độ phân giải lớn có thể tạo bitmap hàng chục MB sau decode dù file chỉ vài MB trên đĩa. Không gọi `BitmapFactory.decodeStream` toàn kích thước trên main thread cho mỗi ảnh trong danh sách. Thiết kế sample/downsample, limit dimensions và cache có giới hạn; theo dõi memory pressure/GC/OOM trên thiết bị RAM thấp.

**Import thành công** nghĩa đã kiểm tra/ghi file cần thiết và note attachment metadata bền vững theo contract, không chỉ đã nhận một `Uri` trong callback của picker.

## 13. iOS: AVFoundation và các tình huống camera bị ngắt

iOS AVFoundation tách nhiều thành phần: `AVCaptureSession` quản lý luồng capture, `AVCaptureDevice` truy cập camera/microphone, `AVCaptureMovieFileOutput`/video data outputs và các API writer khác để ghi file, `AVAsset` để mô tả media và `AVPlayer` để phát lại. Không dùng một Boolean `cameraGranted` làm tiêu chí duy nhất cho cả pipeline.

### 13.1. Chuẩn bị camera có điều kiện

Khi người dùng nhấn Quay:

1. Check `AVCaptureDevice.authorizationStatus(for: .video)`; với trường hợp `notDetermined`, xin quyền theo mục đích.
2. Nếu user muốn audio, check microphone authorization riêng theo iOS SDK đang hỗ trợ; nếu denied, cân nhắc **silent video** khi nghiệp vụ cho phép.
3. Kiểm tra `AVCaptureDevice.default(... )` hay device discovery đáp ứng camera facing/format mong muốn; không giả định có camera sau hoặc trước trên mọi thiết bị.
4. Chọn session preset/active format có hỗ trợ; không ép 1080p30/HEVC nếu phần cứng không có khả năng tương ứng.
5. Tạo input/output và cấu hình session ở một serial queue thích hợp; bắt lỗi add input/output hoặc startup.
6. Chỉ start recording sau khi session owner hợp lệ và user intent còn active.

**Không tự bật microphone** khi camera permission vừa được granted. Một video không audio và một video có audio phải có expected track khác nhau; test cần xác minh bằng AVAsset, không chỉ nhìn icon micro.

### 13.2. Monitor interruption và runtime error của AVCaptureSession

AVCaptureSession có các notification hỗ trợ phát hiện gián đoạn và lỗi runtime. Dùng observer có vòng đời rõ, không đăng ký nhiều bản trong `body` của SwiftUI:

```swift
import Foundation
import AVFoundation

final class CameraInterruptionObserver {
    private var tokens: [NSObjectProtocol] = []

    init(
        session: AVCaptureSession,
        onInterrupted: @escaping () -> Void,
        onEnded: @escaping () -> Void,
        onRuntimeError: @escaping () -> Void
    ) {
        let center = NotificationCenter.default
        tokens.append(center.addObserver(
            forName: .AVCaptureSessionWasInterrupted,
            object: session,
            queue: .main
        ) { _ in
            onInterrupted()
        })
        tokens.append(center.addObserver(
            forName: .AVCaptureSessionInterruptionEnded,
            object: session,
            queue: .main
        ) { _ in
            onEnded()
        })
        tokens.append(center.addObserver(
            forName: .AVCaptureSessionRuntimeError,
            object: session,
            queue: .main
        ) { _ in
            onRuntimeError()
        })
    }

    func stopObserving() {
        let center = NotificationCenter.default
        tokens.forEach { center.removeObserver($0) }
        tokens.removeAll()
    }

    deinit {
        stopObserving()
    }
}
```

**Giới hạn:** callback chỉ thông báo có sự kiện, **không tự chứng minh file quay bị hỏng hoặc đã được finalize**. Production cần đọc `AVCaptureSessionInterruptionReasonKey` và thông tin error theo từng OS/API, giữ đúng capture session ID/generation, điều phối AVFoundation trên queue và chuyển state UI trên main actor. Closure nên quản lý capture weak references khi tạo observer từ coordinator để tránh retain cycle. Với Swift strict concurrency, cần cấu hình actor isolation/Sendable theo SDK đang dùng; ví dụ không phải bản implementation Swift 6 strict-concurrency hoàn chỉnh.

### 13.3. Nguyên tắc khi nhận “Interruption Ended”

`InterruptionEnded` **không phải lệnh “bắt đầu ghi lại ngay”**. Khi notification đến:

- Kiểm tra user còn ở màn hình đang ghi hay đã quay về note.
- Kiểm tra sessionId/owner/permission/hardware và trạng thái capture pipeline.
- Nếu file trước đó đã finalize, đề nghị **Quay clip mới** hoặc xem lại bản bị ngắt.
- Nếu API hỗ trợ resume một recording session đang pause và policy cho phép, chỉ resume theo điều kiện rõ và kiểm chứng output.
- Nếu app đã logout, hủy callback và giải phóng camera; **không** gắn clip vào account mới.

### 13.4. File output delegate là ranh giới kết thúc

Với `AVCaptureMovieFileOutput`, callback delegate hoàn tất recording file là điểm quan trọng để kiểm tra output; **Stop button không đồng nghĩa callback này đã chạy**.

```swift
import AVFoundation
import Foundation

struct MovieFinalizeResult {
    let sessionId: String
    let outputURL: URL
    let delegateError: Error?
}

final class MovieFileCompletionDelegate:
    NSObject, AVCaptureFileOutputRecordingDelegate {

    let sessionId: String
    let onFinished: (MovieFinalizeResult) -> Void

    init(
        sessionId: String,
        onFinished: @escaping (MovieFinalizeResult) -> Void
    ) {
        self.sessionId = sessionId
        self.onFinished = onFinished
        super.init()
    }

    func fileOutput(
        _ output: AVCaptureFileOutput,
        didFinishRecordingTo outputFileURL: URL,
        from connections: [AVCaptureConnection],
        error: Error?
    ) {
        onFinished(
            MovieFinalizeResult(
                sessionId: sessionId,
                outputURL: outputFileURL,
                delegateError: error
            )
        )
    }
}
```

**Đây là một delegate tối giản** cần được coordinator giữ mạnh trong suốt phiên, cùng code tạo/configure session, audio input, output URL staging và timeout. Một số lỗi AVFoundation có thể cho **partial usable file** hoặc thông tin thành công đặc thù; không chỉ lấy `error == nil` hoặc file tồn tại để tuyên bố READY. Hãy đưa vào trạng thái FINALIZING/NEEDS_VALIDATION, phân tích asset và áp policy giữ partial hay discard.

### 13.5. Chọn camera/lens và định dạng không được hardcode

Trên iPhone/iPad, cấu hình camera có thể có wide, ultra-wide, telephoto, depth/truedepth ở các thiết bị khác nhau. Một việc như “capture 1080p” không thể suy rằng **mọi lens hỗ trợ 30 fps với cùng màu, stabilization, autofocus và audio config**. Khi switch lens trong khi quay:

- Test xem API/session hỗ trợ switch không gián đoạn hay không.
- Nếu không, tắt khả năng chuyển lens trong recording hoặc dừng tạo clip mới có thông báo.
- Không đổi camera input giữa recording một cách tùy tiện khi output còn ghi.
- Kiểm tra video cuối có định hướng/âm thanh/giải mã hợp lệ.

Với video từ camera trước, còn phải kiểm tra **mirroring** preview so với file saved. UI selfie “đúng” chưa chắc file upload sẽ có hướng người dùng mong muốn; test playback local/server sau upload.

## 14. iOS: AVAudioSession interruptions, route changes và player

### 14.1. Audio session category phải phù hợp tính năng

Một app vừa quay có audio vừa phát lại cần lựa chọn `AVAudioSession.Category` phù hợp từng hoạt động theo yêu cầu thực (ví dụ playback, record hoặc playAndRecord). Không tự đặt `playAndRecord` cho cả app từ lúc launch nếu chỉ có một nút nghe chú thích tùy chọn; session category ảnh hưởng route/speaker/Bluetooth/focus policy.

**Test phải có các đường:**

- Play voice memo bằng speaker rồi bằng headphone.
- Play đang chạy, incoming call tạo interruption.
- Route change khi headphone hoặc Bluetooth ngắt.
- Bắt đầu capture với mic granted/denied và các cấu hình cho phép.
- App background/return và user bấm Play lại.
- Playback nội dung riêng tư khi route chuyển sang loa.

### 14.2. Theo dõi AVAudioSession interruption

```swift
import Foundation
import AVFAudio

final class AudioInterruptionObserver {
    private var token: NSObjectProtocol?

    init(onBegan: @escaping () -> Void,
         onEnded: @escaping (Bool) -> Void) {
        token = NotificationCenter.default.addObserver(
            forName: AVAudioSession.interruptionNotification,
            object: AVAudioSession.sharedInstance(),
            queue: .main
        ) { notification in
            let raw = notification.userInfo?[
                AVAudioSessionInterruptionTypeKey
            ] as? UInt
            guard let raw,
                  let kind = AVAudioSession.InterruptionType(
                    rawValue: raw
                  ) else { return }

            if kind == .began {
                onBegan()
            } else if kind == .ended {
                let optionsRaw = notification.userInfo?[
                    AVAudioSessionInterruptionOptionKey
                ] as? UInt ?? 0
                let mayResume = AVAudioSession.InterruptionOptions(
                    rawValue: optionsRaw
                ).contains(.shouldResume)
                onEnded(mayResume)
            }
        }
    }

    deinit {
        if let token {
            NotificationCenter.default.removeObserver(token)
        }
    }
}
```

**Không dùng `mayResume=true` như một lệnh auto-play.** Nó là tín hiệu từ OS mà ứng dụng cần kết hợp với user intent, playback type, privacy và session state. Nếu user đã bấm Stop trong cuộc gọi, playback phải đứng yên. Nếu app cần phát cảnh báo bắt buộc, policy có thể khác và cần test/authorization phù hợp.

### 14.3. AVAudioSession route change: kiểm tra lý do

```swift
import AVFAudio

func routeChangeReason(
    from notification: Notification
) -> AVAudioSession.RouteChangeReason? {
    guard let raw = notification.userInfo?[
        AVAudioSessionRouteChangeReasonKey
    ] as? UInt else { return nil }
    return AVAudioSession.RouteChangeReason(rawValue: raw)
}
```

Lắng nghe `AVAudioSession.routeChangeNotification` rồi kiểm tra reason như old device unavailable, new device available, category/configuration change. Nếu **oldDeviceUnavailable** khi phát memo riêng tư, có thể pause theo policy. Không tự assume mọi route change là unplug; thay đổi category/app focus cũng gây route event.

### 14.4. iOS AVPlayer và trạng thái readiness

AVPlayer/AVPlayerItem có các state như playback stalled, readyToPlay, failed và notification item end. Cần đối xử khác nhau:

| Tín hiệu | Hàm ý | Không chứng minh |
|---|---|---|
| Player item readyToPlay | Media item sẵn sàng theo thời điểm | Toàn bộ remote asset đã tải |
| Playback stalled | Buffer/network/decoder không đáp ứng | Nội dung sai permission chắc chắn |
| Item didPlayToEnd | Đã tới cuối theo playback timeline | Backend đã upload xong |
| Item error | Có lỗi decoder/network/asset | User đã từ chối microphone |
| Audio interruption began | Audio session bị gián đoạn | Recorder video luôn tự finalize thành công |

Khi AVPlayer phát remote file, có thể gặp **network buffering**, nên một test playback không được dùng file trên Wi‑Fi tốt rồi kết luận offline playback sẽ hoạt động. Nếu app hứa “xem lại offline”, phải có **bản media đã cache đầy đủ và xác thực** theo quyền sở hữu cùng chính sách storage.

### 14.5. Khác biệt giữa audio capture và playback

AVAudioSession interruption khi đang ghi âm có thể buộc recorder dừng hoặc fail; việc user quay lại app không có nghĩa file đã hoàn chỉnh. Với voice memo:

1. Ghi session ID + app note ID trước khi capture.
2. Chờ callback hoàn tất theo API record đang dùng.
3. Validate audio asset/duration và owner.
4. Nếu interrupted, gắn nhãn clip ngắn hoặc invalid theo thực tế.
5. Chỉ khi user xác nhận mới attach/sync.
6. Không tự nối âm thanh sau cuộc gọi vào cùng một file nếu chưa có thiết kế timeline và API được kiểm chứng.

## 15. iOS: PhotosPicker, tài liệu từ Files và tài sản media

### 15.1. PhotosPicker cho chọn item theo ý định

SwiftUI PhotosPicker có thể cho user chọn ảnh/video cụ thể mà không cần quyền đọc toàn thư viện qua PhotoKit trong luồng picker. Khi chọn:

- User hủy không phải “permission denied”.
- `PhotosPickerItem` tải dữ liệu bất đồng bộ; item có thể nằm trên iCloud hoặc provider và lỗi tải.
- Khi user chọn item khác trước lúc load xong, cần bỏ kết quả cũ để tránh gắn nhầm.
- Với video lớn, ưu tiên **transferable file representation** hoặc import có giới hạn phù hợp, không tự tải toàn bộ movie vào `Data` rồi giữ RAM.
- File/provider URL tạm có vòng đời; nếu app hứa giữ media offline, **sao chép vào vùng app-private persistent** trước khi báo đã lưu.

### 15.2. Mã SwiftUI chọn ảnh có kiểm tra kết quả muộn

```swift
import SwiftUI
import PhotosUI

struct NotePhotoPicker: View {
    @State private var item: PhotosPickerItem?
    @State private var previewData: Data?
    @State private var feedback: String?

    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            PhotosPicker(
                selection: $item,
                matching: .images
            ) {
                Label("Chọn ảnh", systemImage: "photo")
            }
            if let previewData {
                Text("Đã tải bản xem trước: " +
                     String(previewData.count) + " byte")
            }
            if let feedback {
                Text(feedback)
            }
            Text("Không chọn ảnh vẫn lưu được báo cáo.")
        }
        .task(id: item) {
            guard let selected = item else { return }
            do {
                guard let data = try await selected
                    .loadTransferable(type: Data.self) else {
                    feedback = "Không đọc được ảnh này."
                    return
                }
                guard !Task.isCancelled else { return }
                previewData = data
                feedback = nil
            } catch {
                if !Task.isCancelled {
                    feedback = "Không thể tải ảnh. Có thể thử lại."
                }
            }
        }
    }
}
```

**Chỉ minh họa luồng UI ảnh nhỏ**, chưa copy persistent, chưa kiểm soát giới hạn bytes và có thể dùng nhiều RAM. Trong production, nên dùng representation/stream phù hợp, xác thực session/account và kiểm tra kết quả khi user chọn item khác; `task(id:)` hủy task cũ ở mức SwiftUI nhưng không phải bảo đảm mọi provider hoàn tất đúng lập tức. **Không dùng mã trên để tải video dài vào RAM**.

### 15.3. PhotoKit authorization và limited library

Nếu sản phẩm thật sự dùng PhotoKit (ví dụ asset editing ngoài picker), trạng thái `limited` cần được tôn trọng: chỉ có những asset được user cho phép, không ép full access chỉ để đính kèm một ảnh. Khi Settings thay đổi danh sách ảnh được phép, file đã chọn có thể mất truy cập; import workflow phải có lối chọn lại, giữ form chữ.

**Mục đích camera và Photos khác nhau**: camera permission denied không nhất thiết cấm dùng PhotosPicker; ngược lại việc user chọn ảnh không tự cấp quyền camera. Test hai đường độc lập.

### 15.4. Document picker và security-scoped URL

File từ Files app hoặc document provider có thể là **security-scoped URL**, cần quyền truy cập đúng trong thời gian import, dùng `startAccessingSecurityScopedResource()`/`stopAccessingSecurityScopedResource()` khi contract yêu cầu, và giữ bookmark khi thực sự cần bền vững theo policy. Đừng tự kết luận một URL file được phép đọc mãi mãi sau process restart hoặc thiết bị khác.

Khi file được chọn từ cloud provider nhưng offline:

- Không xóa bản nháp.
- Hiển thị import thất bại/chờ chọn lại, không giả “file đã attached”.
- Có thể cho user lưu report không attachment.
- Nếu file đã được import vào app-private storage thành công, việc network tới cloud provider không còn bắt buộc cho **xem lại local**, nhưng upload backend vẫn là một tác vụ khác.

## 16. iOS: kiểm tra AVAsset sau khi ghi hoặc import

### 16.1. Đọc track và duration bằng AVFoundation

Khi delegate báo kết thúc, bước tiếp theo là **kiểm tra asset**, không đơn giản gán thành READY. Một ví dụ dựa trên async AVAsset loading của iOS deployment phù hợp:

```swift
import Foundation
import AVFoundation

struct AssetInspection {
    let durationSeconds: Double
    let videoTrackCount: Int
    let audioTrackCount: Int
    let playable: Bool
}

enum MediaInspectionError: Error {
    case missingFile
    case invalidDuration
    case missingVideoTrack
}

func inspectLocalVideo(url: URL) async throws -> AssetInspection {
    guard url.isFileURL,
          FileManager.default.fileExists(atPath: url.path) else {
        throw MediaInspectionError.missingFile
    }

    let asset = AVURLAsset(url: url)
    let duration = try await asset.load(.duration)
    let playable = try await asset.load(.isPlayable)
    let video = try await asset.loadTracks(withMediaType: .video)
    let audio = try await asset.loadTracks(withMediaType: .audio)

    let seconds = CMTimeGetSeconds(duration)
    guard seconds.isFinite, seconds > 0 else {
        throw MediaInspectionError.invalidDuration
    }
    guard !video.isEmpty else {
        throw MediaInspectionError.missingVideoTrack
    }

    return AssetInspection(
        durationSeconds: seconds,
        videoTrackCount: video.count,
        audioTrackCount: audio.count,
        playable: playable
    )
}
```

**Giới hạn:** async load APIs yêu cầu iOS SDK/deployment phù hợp (chẳng hạn các API async AVAsset từ iOS 15 trở lên). Một `AVURLAsset` có track video/playable metadata **chưa chứng minh** decode toàn bộ timeline. Production phải kiểm tra playback/decoding sample, rotation/transform, resolution, frame drops, file checksum và privacy policy theo use case. Với clip audio-only, không dùng hàm này vì nó **chủ ý yêu cầu video track**.

### 16.2. AVAsset track và hướng hiển thị

Một clip portrait có thể lưu track pixels theo một orientation và dùng `preferredTransform` để xác định hướng hiển thị; nếu chỉ xét `naturalSize.width/height`, thumbnail có thể bị xoay sai. Khi xuất hoặc transcode:

- Định nghĩa output orientation rõ.
- Dùng transform/crop có kiểm tra trên file sau export.
- Kiểm tra camera trước/sau, preview mirroring và saved file.
- Kiểm tra HEIC/HEVC và HDR/color metadata ở thiết bị hỗ trợ.
- Nếu ảnh được resize/recompress, tránh giữ cả file raw/private metadata vô hạn.

**Màu sắc cũng là tương thích:** video HDR hoặc ảnh wide color có thể trông khác khi hiển thị trên thiết bị SDR. Một file “mở được” nhưng sai màu đến mức không đọc được nhãn kỹ thuật là lỗi sản phẩm cần ghi nhận.

### 16.3. Hợp đồng partial media sau interruption

Khi cuộc gọi đến ở giây 12:

| Kết quả AVFoundation thực | Cách biểu diễn | Hành động |
|---|---|---|
| File được finalize và asset inspection/decode đạt | `READY_PARTIAL` hoặc `READY + interruptedFlag` | User có thể giữ đoạn ~12 giây khi sản phẩm cho phép; không nói 30 giây |
| File tồn tại nhưng không parse/decode được | `INVALID` | Không upload; cleanup/quarantine, giữ note |
| Không có output URL hợp lệ | `FAILED`/`CANCELLED` theo nguyên nhân | Không tạo attachment |
| App bị kill, không có delegate completion | `INCOMPLETE/UNKNOWN` trong recovery journal | Kiểm tra file nếu có khi mở lại; không tự ACK |
| User muốn quay tiếp | **Session mới** nếu recorder không hỗ trợ resume | Có clip ID mới; không giả là một recording liền mạch |

**Không dùng user-facing timeout 12 giây để kết luận file duration chính xác 12.000 ms.** File timeline có thể ngắn hơn/dài hơn vì startup, latency, audio track và encoder finalization. Cần báo actual duration và quality.

## 17. Tính dung lượng video: bitrate là thước đo quy hoạch, không phải cam kết

Một lỗi test thường gặp là “còn 15 MB chắc quay được 30 giây vì video chỉ 30 giây”. Dung lượng phụ thuộc **bitrate, thời lượng, audio, container metadata, encoder mode, hiệu ứng và file tạm**.

### 17.1. Công thức

Với bitrate trung bình theo **bit/giây**:

\[
B_{\mathrm{payload}}\approx
\frac{(R_{\mathrm{video}}+R_{\mathrm{audio}})\times t}{8}.
\]

Trong đó:

- \(R_{\mathrm{video}}\): bitrate video trung bình (bits/s).
- \(R_{\mathrm{audio}}\): bitrate audio trung bình (bits/s), bằng 0 nếu silent.
- \(t\): thời lượng theo giây.
- \(B\): byte payload xấp xỉ, **chưa tính** MP4/MOV overhead, encoder fluctuations, staging, cache và filesystem allocation.

**Bitrate là bits/s, không phải bytes/s.** 6 Mb/s = 6.000.000 **bits/giây** ở quy ước thập phân; chia 8 để ra byte/giây.

### 17.2. Các kịch bản **giả định** độc lập

Giả sử video H.264/AVC có bitrate trung bình **6 Mb/s**, audio AAC **128 kb/s**, thời lượng **30 s**:

\[
B_{\mathrm{video}}=6\,000\,000\times30/8
=22\,500\,000\ \text{B}=22{,}5\ \text{MB}.
\]
\[
B_{\mathrm{audio}}=128\,000\times30/8
=480\,000\ \text{B}=0{,}48\ \text{MB}.
\]
\[
B_{\mathrm{total}}\approx\boxed{22{,}98\ \text{MB}}.
\]

| Kịch bản độc lập | Bitrate video | Bitrate audio | Thời lượng | Payload nominal |
|---|---:|---:|---:|---:|
| Video có audio, 1080p | 6 Mb/s | 128 kb/s | 30 s | **22,98 MB** |
| Video silent, 1080p | 6 Mb/s | 0 | 30 s | **22,50 MB** |
| Bị ngắt sau 12 s | 6 Mb/s | 128 kb/s | 12 s | **9,192 MB** |
| Video độ phân giải cao hơn | 20 Mb/s | 128 kb/s | 30 s | **75,48 MB** |
| Audio-only memo | 0 | 128 kb/s | 60 s | **0,96 MB** |

Trong bảng, MB = **1.000.000 byte**. Đây là **bitrate trung bình giả định**, không phản ánh bitrate tự động thật của CameraX/AVFoundation; VBR có thể thay đổi nhiều theo chuyển động, ánh sáng, HDR, codec/profile. File MP4/MOV còn overhead; kích thước trên đĩa và mức trống cần cho encode có thể lớn hơn payload.

### 17.3. Case 15 MB free trước khi quay

Nếu thiết bị chỉ còn **15 MB free usable** và mục tiêu video 30 s ở tổng **6,128 Mb/s**, payload nominal là **22,98 MB**, cao hơn available ngay cả **trước overhead**. Chênh lệch:

\[
22{,}98-15=\boxed{7{,}98\ \text{MB}}.
\]

Đây là dấu hiệu **rủi ro rất cao**, không nên hứa thành công. App có thể:

- Cảnh báo “Dung lượng không đủ để quay video theo cấu hình này”.
- Cho user giảm quality/bitrate nếu vẫn đáp ứng nghiệp vụ, hoặc chỉ lưu ghi chú.
- Có reserve/margin riêng cho container/staging/output.
- Bắt lỗi runtime vì free space có thể thay đổi ngay sau preflight.
- Không chuyển partial file sang READY nếu encoder/finalize thất bại.

**Không lấy 15 MB là một ngưỡng phổ quát**: codec, quality và thiết bị thật khác nhau. Ngay cả khi còn hơn 22,98 MB, app vẫn có thể cần thêm space cho file tạm, export và OS.

### 17.4. Chỉ số frame count

30 fps × 30 s = **900 frames nominal**. Nhưng capture thực có thể:

- Start trễ hoặc stop sớm.
- Dropped/duplicated frames vì thermal/encode.
- Variable frame rate (VFR) hoặc timing gap.
- Frame timestamps không trải đúng khoảng 30 s.

Không so số frame byte-for-byte giữa Android/iOS như một yêu cầu tuyệt đối nếu output policy cho phép VFR. Hãy đo decoded duration, actual timestamps, dropped frames và độ liên tục theo **ngưỡng được đặt trước**.

### 17.5. Kotlin: hàm ước tính nominal có đơn vị

```kotlin
data class MediaSizeEstimate(
    val payloadBytes: Long,
    val payloadDecimalMB: Double
)

fun estimateMediaPayload(
    videoBitsPerSecond: Long,
    audioBitsPerSecond: Long,
    seconds: Long
): MediaSizeEstimate {
    require(videoBitsPerSecond >= 0L)
    require(audioBitsPerSecond >= 0L)
    require(seconds >= 0L)
    val totalBitrate = Math.addExact(
        videoBitsPerSecond, audioBitsPerSecond
    )
    val totalBits = Math.multiplyExact(totalBitrate, seconds)
    val bytes = totalBits / 8
    return MediaSizeEstimate(
        payloadBytes = bytes,
        payloadDecimalMB = bytes / 1_000_000.0
    )
}
```

```kotlin
import org.junit.Assert.assertEquals
import org.junit.Test

class MediaBudgetTest {
    @Test
    fun thirtySecondsAtSixMegabitsWithAudioIs2298MB() {
        val value = estimateMediaPayload(
            videoBitsPerSecond = 6_000_000L,
            audioBitsPerSecond = 128_000L,
            seconds = 30L
        )
        assertEquals(22_980_000L, value.payloadBytes)
        assertEquals(22.98, value.payloadDecimalMB, 0.00001)
    }

    @Test
    fun interruptedAtTwelveSecondsIs9192MBNominal() {
        val value = estimateMediaPayload(
            6_000_000L, 128_000L, 12L
        )
        assertEquals(9_192_000L, value.payloadBytes)
    }

    @Test
    fun silentVideoHasNoAudioBytes() {
        val value = estimateMediaPayload(
            6_000_000L, 0L, 30L
        )
        assertEquals(22_500_000L, value.payloadBytes)
    }
}
```

Unit tests trên **chưa chạy trong bài**. Chúng kiểm tra số học và đơn vị, không kiểm tra encoder bitrate thực, MP4 overhead, storage availability hay codec compatibility.

### 17.6. Swift: công thức cùng ý nghĩa

```swift
import Foundation

struct EstimatedMediaSize {
    let payloadBytes: Int64
    var decimalMegabytes: Double {
        Double(payloadBytes) / 1_000_000
    }
}

enum MediaEstimateError: Error {
    case invalidValues
    case overflow
}

func estimateMediaBytes(
    videoBitsPerSecond: Int64,
    audioBitsPerSecond: Int64,
    durationSeconds: Int64
) throws -> EstimatedMediaSize {
    guard videoBitsPerSecond >= 0,
          audioBitsPerSecond >= 0,
          durationSeconds >= 0 else {
        throw MediaEstimateError.invalidValues
    }
    let (totalRate, addOverflow) =
        videoBitsPerSecond.addingReportingOverflow(audioBitsPerSecond)
    guard !addOverflow else { throw MediaEstimateError.overflow }
    let (totalBits, multiplyOverflow) =
        totalRate.multipliedReportingOverflow(by: durationSeconds)
    guard !multiplyOverflow else { throw MediaEstimateError.overflow }
    return EstimatedMediaSize(payloadBytes: totalBits / 8)
}
```

```swift
import XCTest

final class MediaBudgetTests: XCTestCase {
    func testThirtySecondsWithAudio() throws {
        let value = try estimateMediaBytes(
            videoBitsPerSecond: 6_000_000,
            audioBitsPerSecond: 128_000,
            durationSeconds: 30
        )
        XCTAssertEqual(value.payloadBytes, 22_980_000)
        XCTAssertEqual(value.decimalMegabytes, 22.98, accuracy: 0.00001)
    }

    func testShortInterruptedClip() throws {
        let value = try estimateMediaBytes(
            videoBitsPerSecond: 6_000_000,
            audioBitsPerSecond: 128_000,
            durationSeconds: 12
        )
        XCTAssertEqual(value.payloadBytes, 9_192_000)
    }
}
```

**Phải tách giả định và đo thực:** không lấy con số 22,98 MB để đánh dấu FAIL nếu encoder tạo 18 MB và file vẫn đạt quality contract; mục tiêu là dự trù dung lượng, phân tích rủi ro storage, không ấn định VBR output từng byte.

## 18. Bảo toàn file khi Stop, app crash và khởi động lại

### 18.1. File và database không có transaction chung mặc định

Camera/AVFoundation ghi bytes vào file, còn Room/SwiftData/Core Data ghi metadata vào database. Một giao dịch DB **không tự bao gồm** filesystem, codec pipeline, MediaStore, Photos library hoặc HTTP upload.

Các điểm crash:

| Điểm xảy ra crash | File trên đĩa | DB/outbox | Chính sách phục hồi |
|---|---|---|---|
| Sau Start, trước khi recorder phát sự kiện start | Có thể chưa có hoặc file rỗng | Session PREPARING | Trở lại form; không hiện READY |
| Đang record, trước Stop/finalize | File partial có thể chưa có index container | RECORDING/INCOMPLETE | Quarantine, validate theo policy khi mở lại |
| Sau file finalize thành công, trước validation | File có thể parse được | FINALIZING | Chạy validation lại, giữ đúng owner |
| Sau validation, trước file move/commit | Staging file hợp lệ | VALIDATING | Kiểm tra journal và thực hiện finalize một lần có kiểm soát |
| Sau move file, trước DB READY commit | File app-private đã nằm ở vị trí đích | Chưa READY | Recovery nhận ra artifact orphan theo journal/ID; không tự gắn sai note |
| Sau DB READY, trước enqueue upload | File READY | Cần transaction outbox hoặc scanner phục hồi | Tạo/enqueue operation đúng ID một lần |
| Sau server commit, trước client ACK | File READY trên máy, server có thể đã nhận | ACK_UNKNOWN | Reconcile/retry cùng upload operation ID |
| Sau user logout | File local còn theo retention policy | Owner cũ | Không gửi bằng token/DB scope account mới |

**Không thể làm file move + DB commit + HTTP request thành một transaction ACID duy nhất** bằng một câu lệnh Room/SwiftData. Thiết kế cần **journal, trạng thái idempotent và reconciliation** để xử lý khoảng giữa các bước.

### 18.2. Một journal có phạm vi và chủ sở hữu

```text
CaptureJournal {
  captureSessionId
  accountScope
  sessionGeneration
  noteId
  attachmentId
  intendedKind
  temporaryFileRef
  finalFileRef?
  phase: PREPARING | RECORDING | FINALIZING
       | VALIDATING | READY | INVALID | CANCELLED
  startedAt
  lastObservedPlatformState
  finalizeReceipt?
  validationResult?
}
```

Ghi journal khi feature bắt đầu theo policy; file tạm phải có tên generated từ ID opaque/được kiểm soát, **không lấy raw display name user nhập làm đường dẫn**. Khi khởi động lại app:

1. Tải journal **chỉ trong account scope được phép** hoặc partition nội bộ an toàn.
2. Nếu phase `READY`, kiểm tra file tồn tại/đọc được, không tự assume server ACK.
3. Nếu `FINALIZING/VALIDATING` nhưng file có vẻ còn, chạy validation hoặc đánh dấu NEEDS_REVIEW; không gọi nó là clip hoàn chỉnh 30 giây chỉ từ kích thước.
4. Nếu file bị mất, set status cụ thể và giữ note text.
5. Nếu thuộc tài khoản đã logout, **không tự hiển thị** hoặc gắn vào account hiện tại.
6. Dọn file orphan sau TTL/chính sách và khi không có active reader/operation; không delete mù tất cả file có tên “temp”.

### 18.3. Quy trình import/persist an toàn

```mermaid
flowchart TD
    C["Capture/Picker result"] --> S["App-private staging, owner scoped"]
    S --> V{"Parse + decode representative sample + validate limits"}
    V -->|Sai| I["INVALID / cleanup or quarantine"]
    V -->|Đạt| M["Atomic move/rename best effort within volume"]
    M --> D{"Commit DB metadata + note link + outbox"}
    D -->|Đạt| R["READY_LOCAL / PENDING_UPLOAD"]
    D -->|Lỗi| J["Recovery journal + orphan cleanup"]
    R --> U["Upload with stable attachment/op IDs"]
    U -->|Server receipt matches| A["SYNCED"]
    U -->|Timeout/unknown| Q["ACK_UNKNOWN / reconciliation"]
```

**Cẩn thận:** rename thường có đặc tính atomic **trong cùng filesystem** ở những điều kiện phù hợp, nhưng không hứa mọi provider/cross-volume move đều atomic; không có atomicity giữa move file và DB transaction. Nếu phải copy qua khác filesystem/provider, cần staging riêng và cleanup/recovery.

### 18.4. Bài toán “Stop hai lần”

Giả sử user bấm Stop ở giây 30 đúng lúc deadline tự dừng. Hai callback song song có thể cùng:

- Yêu cầu recorder stop.
- Ghi `READY` hai lần.
- Tạo hai attachments từ một output.
- Enqueue hai upload operations.

Cách phòng vệ: một **session owner** chuyển state bằng compare-and-set/serialized reducer, đặt `stopRequested` đúng một lần, nhận một kết quả finalize theo `captureSessionId` và tạo một `attachmentId` ổn định. Backend phải chống gửi duplicate dù local đã khóa.

### 18.5. Không dọn file chưa có server ACK một cách vô tình

Một app có thể cần hai thời điểm cleanup khác nhau:

- Staging tạm/failed/cancelled: được xóa sau khi không còn reader và theo policy.
- READY local nhưng upload pending/ACK unknown: **phải giữ** nếu người dùng đã được hứa lưu bền vững, cho tới khi ACK hoặc có quyết định retention/xóa rõ.

Không dọn `cacheDir` chứa **bản sao duy nhất** của attachment đã gắn note; cache OS có thể bị evict. File đã được hứa giữ offline nên ở storage bền vững phù hợp, với chính sách backup và owner.

## 19. Upload video/audio lớn: mất mạng không được làm nhân đôi attachment

### 19.1. Upload có nhiều bước hơn POST một blob

Một hợp đồng backend minh họa:

```text
CLIENT (account A, attachmentId att-057-video-1)
  1. Finalize local capture -> READY_LOCAL
  2. Calculate byte length/checksum on finalized bytes if required
  3. Begin upload session:
       operationId = op-upload-057-1 (stable)
       attachmentId = att-057-video-1 (stable)
       totalBytes, content type, noteId, checksum
  4. Transfer chunks or full file according to server contract
  5. Verify uploaded bytes and commit attachment at backend
  6. Receive/retrieve receipt (operation ID, attachment ID,
     server revision, checksum/commit status)
  7. DB transaction: mark exact attachment and operation ACKED
```

Nếu backend chỉ hỗ trợ một request upload, vẫn cần **idempotency** và cơ chế tra cứu/đối soát. Nếu hỗ trợ resumable upload, phải theo contract chunk offsets, session expiration, checksum và finalize. Không tự nghĩ “Content-Range luôn được server hiểu” hay tự assume TUS/multipart nếu backend chưa dùng chuẩn đó.

### 19.2. Mất ACK ở cuối upload

Kịch bản:

1. App đã ghi file local có `attachmentId=att-057-video-1`.
2. Backend nhận đủ bytes, kiểm tra và commit attachment.
3. HTTP response/ACK **bị mất** khi thiết bị chuyển Wi‑Fi sang cellular.
4. App giữ trạng thái `ACK_UNKNOWN`, file local vẫn bền vững.
5. App tra cứu upload status hoặc retry đúng operation/session ID theo backend contract.
6. Backend trả prior receipt hoặc thông báo attachment đã có, **không tạo attachment số hai**.
7. App chỉ chuyển SYNCED sau khi receipt hợp lệ.

**Sai:** khi timeout, tạo UUID attachment mới hoặc xóa file local vì “server chắc đã nhận”. **Đúng:** dùng stable ID và kiểm tra server-authoritative outcome.

### 19.3. Chunk retry và tính toàn vẹn

Để tránh upload lại video lớn khi đã chuyển được 80%, một giao thức resumable có thể lưu:

```text
UploadSession {
  uploadSessionId
  owner/accountScope
  attachmentId
  operationId
  checksumAlgorithm = SHA-256, checksum of final local bytes
  totalBytes
  confirmedServerOffset
  sessionExpiry
  status: INITIATED / TRANSFERRING / VERIFYING / COMMITTED
}
```

Không được chỉ tin offset local sau HTTP timeout; cần hỏi backend hoặc dùng contract resuming có response offset được xác nhận. Với mỗi chunk, đảm bảo offset/checksum và byte range đúng; khi server commit, so **checksum của nội dung thực** nếu API cung cấp. **ETag của object storage không mặc nhiên là MD5/SHA-256 của file**, đặc biệt multipart/encryption; không tự so ETag với SHA-256.

### 19.4. Android và iOS: background transfer khác nhau

| Nền tảng | Hướng tiếp cận | Cảnh báo |
|---|---|---|
| Android | Repository/outbox, WorkManager cho task có điều kiện, transfer theo platform policy | WorkManager không bảo đảm chạy đúng giờ; tác vụ dài có giới hạn foreground service/OS |
| iOS | URLSession background configuration cho những file transfer phù hợp; BGTaskScheduler cho cơ hội công việc theo policy | Background URLSession có semantics riêng với file upload/download; không dùng `data(for:)` như bảo đảm file transfer tồn tại qua termination |
| Cả hai | Stable upload IDs, file local bền, backend authorization/idempotency/reconciliation | App bị user force-quit/force-stop hoặc OS hạn chế thì không hứa upload ngay |

Không tự bật quay video trong background để “tiếp tục upload”: **recording** và **transfer file đã finalize** là hai capability khác nhau.

### 19.5. Account switch trong lúc transfer

User A logout, B login trong khi worker A vẫn có attachment file:

- Worker phải có owner scope và kiểm tra session/generation trước network request.
- Không lấy current token B để gửi media từ A.
- Callback hoàn tất của upload A không ghi metadata vào note B.
- Nếu backend đã commit A trước logout, receipt vẫn phải thuộc A; không coi response là permission để B xem file.
- Cleanup local media A theo policy/retention; không xóa file của B do trùng display name.

Một OS permission CAMERA được cấp cho **ứng dụng** không thay authorization để B đọc attachment của A. Backend luôn kiểm tra owner/role.

## 20. Kiểm thử quyền, riêng tư và metadata media

### 20.1. Quyền theo chức năng, không mở all-or-nothing

| Hành động | Nếu permission bị từ chối | Fallback hợp lý |
|---|---|---|
| Chụp ảnh in-app | Không mở camera | Chọn ảnh qua picker hoặc chỉ lưu chữ |
| Quay video với âm thanh | Camera granted, microphone denied | Silent video nếu sản phẩm cho phép; không gắn audio track giả |
| Ghi âm chú thích | Mic denied | Gõ văn bản |
| Chọn ảnh cũ | User hủy picker | Quay lại note, không đòi quyền full gallery |
| Truy cập Photos/PhotoKit limited | Chỉ thấy tập được cấp | Tôn trọng limited; system picker cho user chọn |
| Phát media local | Không liên quan quyền camera đang bị denied | Vẫn phát file local được phép, không cần mở camera |

**Không biến camera hoặc micro thành yêu cầu đăng nhập/Save Note** nếu nghiệp vụ đặt attachment là tùy chọn. Media permission có thể bị thay đổi trong Settings giữa hai lần dùng; check lại tại điểm mở API.

### 20.2. Vị trí và metadata bị lộ qua ảnh/video

Ảnh chụp hoặc được import có thể chứa EXIF GPS, thời gian, camera model, orientation và thumbnail. Video có metadata container/time, track, geotag từ nguồn ngoài và có thể ghi tiếng nói của người khác. Trước upload:

- Xác định **có cần giữ metadata gốc không**, nhất là với ảnh chứng cứ.
- Nếu không cần geolocation, cân nhắc loại metadata nhạy cảm theo chính sách, **không lặng lẽ suy vị trí từ EXIF** khi user không chọn chia sẻ vị trí.
- Nếu cần chứng cứ gốc, có thể lưu bản gốc bảo vệ chặt và tạo bản chia sẻ đã loại metadata; giải thích khác biệt, không âm thầm sửa dữ liệu phải được bảo toàn.
- Đảm bảo thumbnails, previews và server-side transcodes cũng tuân theo privacy/retention.
- Không upload toàn bộ thư viện hoặc phát tán file nguồn ngoài mục đích user chọn.

### 20.3. Privacy threat map

| Dữ liệu | Người không phù hợp có thể suy được | Kiểm soát |
|---|---|---|
| Video có khuôn mặt/biển số | Danh tính/vị trí/hoạt động | User preview, scope, access controls, deletion |
| Audio giọng nói | Nội dung riêng tư, người tham gia | Chỉ ghi khi được phép và có mục đích, mute/silent fallback |
| EXIF GPS/time | Địa điểm nhạy cảm và thời điểm | Chỉnh metadata có policy, không mặc định gắn |
| Ảnh thu nhỏ trong cache | Nội dung đã “xóa” vẫn có bản sao | Cache key owner, TTL, cleanup |
| Upload logs, signed URL | Khả năng truy cập file trái phép | Redact logs, expiring URL, scoped authorization |
| Media track metadata | Thiết bị ghi, mẫu hoạt động | Data minimization, access limitations |
| File staging/orphan | Dữ liệu còn sau cancellation/logout | Scoped cleanup, retention, backup exclusions |

**Không đưa media thật hoặc access token vào test báo lỗi công khai.** Các test cần nội dung hình/giọng giả, tránh quay người không đồng ý hoặc dữ liệu hiện trường thật không được phép.

### 20.4. Xóa/retention và bản sao

Một attachment có thể tồn tại ở:

- App-private staging và READY file.
- Thumbnail/decoded bitmap cache.
- Photo library/MediaStore nếu user chủ động export.
- Upload chunk staging, object storage backend, CDN.
- Transcoding preview/thumbnail trên server.
- Backup/snapshot hoặc file share ngoài app.

**Xóa metadata DB một dòng không đồng nghĩa mọi bản sao biến mất ngay**. Cần retention và deletion workflow theo owner, quyền, storage class, legal/business purpose và backup policy. Khi user yêu cầu xóa, UI phải phân biệt “đã xóa trên thiết bị” với “đang yêu cầu xóa trên máy chủ”; không hứa physical overwrite của flash/cloud.

### 20.5. Chất lượng media vs bảo vệ privacy

Giảm bitrate, xóa EXIF, tắt audio hoặc giảm resolution đều thay đổi thông tin đầu ra. Với ứng dụng hiện trường:

- Nếu ảnh dùng làm bằng chứng đọc số serial, downsample quá mức có thể làm mất chữ.
- Nếu video dùng phân tích lỗi cơ khí, nén quá mạnh có thể che chuyển động.
- Nếu audio không được phép, không suy âm thanh từ nguồn khác.
- Nếu xóa EXIF, cần xem có phá dữ liệu chứng cứ bắt buộc hay không.

Tối ưu phải có **quality threshold và privacy requirement** rõ. Không mặc định “file nhỏ hơn luôn tốt hơn” hoặc “giữ raw gốc mãi mãi để phòng lúc cần” mà không có mục đích.

## 21. Hiệu năng và năng lượng trên nhiều thiết bị

### 21.1. Capture và playback có những nút thắt khác nhau

| Giai đoạn | Tài nguyên chịu tải | Ví dụ lỗi | Metric nên ghi |
|---|---|---|---|
| Camera preview | Camera ISP, GPU/CPU, display | Giật, preview đen, crop sai | Preview frame timing, startup latency |
| Encode video | Encoder hardware/software, RAM, storage I/O | Frame drop, thermal throttling, file partial | Effective FPS, dropped frames, encode error, thermal |
| Audio capture | Microphone/AudioSession, buffer, encoder | Audio dropout, sai route, quyền bị thu hồi | Audio gap, track presence, level/quality |
| Decode playback | Decoder, GPU/display, audio output | Đứng hình, mất tiếng, lỗi codec | Decoder support, seek/startup latency, stalls |
| Import/transcode | CPU/GPU/accelerator, RAM, temp storage | OOM/timeout, mất orientation/HDR | Peak memory, temp disk, duration |
| Upload | Radio/Wi-Fi, backend, local file I/O | Timeout, duplicate, pin giảm | Bytes transferred, retry count, ACK time |

Một máy có thể encode H.264 tốt nhưng decode HEVC/HDR không đầy đủ, hoặc phát file local tốt nhưng stream qua mạng kém. Không gộp **capture quality** và **playback compatibility** thành một test duy nhất.

### 21.2. Dữ liệu để so sánh công bằng

Một benchmark phải ghi:

- Thiết bị cụ thể, SoC/codec capabilities khi truy được, OS/SDK/build.
- Camera facing, lens/format, requested/effective resolution/FPS/bitrate.
- HDR/SDR, orientation, stabilization, autofocus mode, audio enabled.
- Độ sáng màn hình, tình trạng pin/nhiệt, môi trường mạng, bộ nhớ trống.
- Thời lượng capture thực và output size/checksum.
- Lặp số lần phù hợp, cùng media fixture và thao tác, đo độ phân tán.
- Trạng thái app foreground/background, có audio route khác hay không.

**Không lấy một lần video 15 giây trên máy A so với 30 giây trên máy B** rồi kết luận thiết bị B “tốn pin gấp đôi”; thời lượng, màn hình, encode format và nhiệt ảnh hưởng. Nếu profiler cung cấp energy score tương đối, không tự chuyển sang mAh chính xác.

### 21.3. Thermal throttling và adaptive quality

Trong một phiên quay dài, nhiệt độ có thể làm encoder hoặc camera pipeline giảm hiệu năng, tự dừng hoặc báo lỗi. Test:

1. Ghi chất lượng/độ phân giải/FPS ở đầu phiên.
2. Ghi trạng thái thermal và frame timing qua công cụ hợp lệ khi dùng thiết bị thật.
3. Kiểm tra file output vẫn decode được khi có throttling.
4. Nếu ứng dụng đổi quality để tiếp tục, cần được cho phép bởi product policy và phản ánh trong metadata/UI.
5. Nếu vượt ngưỡng quality, dừng/finalize/đề nghị thử lại; không ghi là hoàn tất 1080p30 khi thực tế bị giảm nghiêm trọng.

Không cố tình nung nóng hoặc khiến thiết bị cá nhân mất an toàn chỉ để có một test thermal PASS. Dùng test lab với điều kiện được kiểm soát và có giới hạn; nếu không đủ điều kiện, ghi `BLOCKED`.

### 21.4. Memory pressure và lớn file

Một video có dung lượng 200 MB trên đĩa **không nên trở thành một `ByteArray` hoặc `Data` 200 MB chỉ để upload**. Dùng streaming/file URL/file descriptor, chunking và bounded buffers theo API. Với ảnh, decode full bitmap có thể lớn hơn file nén nhiều lần; kiểm tra worst-case dimensions và retry khi memory pressure.

Tránh cập nhật preview thumbnails bằng full-resolution image trong danh sách. Có thumbnail cache theo account scope và eviction policy, không giữ media đã logout vì key thiếu owner.

### 21.5. Accessibility trong khi media bị ngắt

- Camera recording có chỉ báo **Đang quay**, elapsed time và nút Dừng đủ vùng chạm.
- Không chỉ dùng chấm đỏ: TalkBack/VoiceOver cần đọc trạng thái.
- Sau cuộc gọi, thông báo **“Bản ghi bị gián đoạn; kiểm tra clip trước khi lưu”**, không tự đóng màn hình.
- Voice memo có thể có transcript/caption nếu tính năng hỗ trợ hợp pháp và người dùng đồng ý; không tự xin mic/speech recognition để “phục hồi” khi denied.
- Playback có Play/Pause/Seek và trạng thái buffering/error bằng chữ; phù hợp Dynamic Type/rotation.
- Nếu âm thanh có nguy cơ phát ra loa khi rút tai nghe, hỏi hoặc pause theo policy, không để VoiceOver focus khiến thao tác phát bị nhầm.
- Bản nháp có thể lưu dù attachment lỗi; người dùng không bị mắc kẹt trong modal yêu cầu lại quyền.

## 22. Tự động hóa logic và fault injection an toàn

### 22.1. Unit test state transition trước khi chạm camera thật

Có thể viết reducer thuần logic để test **khi nào file được phép trở thành READY**. Android Kotlin ví dụ:

```kotlin
enum class CapturePhase {
    IDLE, PREPARING, RECORDING, INTERRUPTED,
    FINALIZING, READY, INVALID, CANCELLED
}

enum class CaptureSignal {
    START,
    PLATFORM_STARTED,
    INTERRUPTED_BY_OS,
    STOP,
    VALIDATED_FINAL_OUTPUT,
    INVALID_FINAL_OUTPUT,
    USER_CANCEL
}

fun reduceCapturePhase(
    phase: CapturePhase,
    signal: CaptureSignal
): CapturePhase = when (phase) {
    CapturePhase.IDLE -> when (signal) {
        CaptureSignal.START -> CapturePhase.PREPARING
        else -> phase
    }
    CapturePhase.PREPARING -> when (signal) {
        CaptureSignal.PLATFORM_STARTED -> CapturePhase.RECORDING
        CaptureSignal.USER_CANCEL -> CapturePhase.CANCELLED
        CaptureSignal.INVALID_FINAL_OUTPUT -> CapturePhase.INVALID
        else -> phase
    }
    CapturePhase.RECORDING -> when (signal) {
        CaptureSignal.INTERRUPTED_BY_OS -> CapturePhase.INTERRUPTED
        CaptureSignal.STOP -> CapturePhase.FINALIZING
        CaptureSignal.USER_CANCEL -> CapturePhase.CANCELLED
        else -> phase
    }
    CapturePhase.INTERRUPTED -> when (signal) {
        CaptureSignal.STOP -> CapturePhase.FINALIZING
        CaptureSignal.USER_CANCEL -> CapturePhase.CANCELLED
        else -> phase
    }
    CapturePhase.FINALIZING -> when (signal) {
        CaptureSignal.VALIDATED_FINAL_OUTPUT -> CapturePhase.READY
        CaptureSignal.INVALID_FINAL_OUTPUT -> CapturePhase.INVALID
        else -> phase
    }
    CapturePhase.READY,
    CapturePhase.INVALID,
    CapturePhase.CANCELLED -> phase
}
```

**Giải thích:** reducer chủ ý **không hỗ trợ Pause/Resume** trong ví dụ, vì phần cứng/API của bài chưa bảo đảm khả năng này. Chỉ một event `VALIDATED_FINAL_OUTPUT` từ component đã kiểm tra file mới cho chuyển READY; không để nút Stop phát event đó trực tiếp.

```kotlin
import org.junit.Assert.assertEquals
import org.junit.Test

class CaptureReducerTest {
    @Test
    fun stopDoesNotImmediatelyMakeFileReady() {
        val next = reduceCapturePhase(
            CapturePhase.RECORDING,
            CaptureSignal.STOP
        )
        assertEquals(CapturePhase.FINALIZING, next)
    }

    @Test
    fun validFileRequiresFinalizing() {
        val ignored = reduceCapturePhase(
            CapturePhase.RECORDING,
            CaptureSignal.VALIDATED_FINAL_OUTPUT
        )
        assertEquals(CapturePhase.RECORDING, ignored)

        val ready = reduceCapturePhase(
            CapturePhase.FINALIZING,
            CaptureSignal.VALIDATED_FINAL_OUTPUT
        )
        assertEquals(CapturePhase.READY, ready)
    }

    @Test
    fun repeatedStopIsIgnored() {
        val first = reduceCapturePhase(
            CapturePhase.RECORDING,
            CaptureSignal.STOP
        )
        val second = reduceCapturePhase(
            first,
            CaptureSignal.STOP
        )
        assertEquals(CapturePhase.FINALIZING, second)
    }

    @Test
    fun osInterruptionCannotAutoRestart() {
        val interrupted = reduceCapturePhase(
            CapturePhase.RECORDING,
            CaptureSignal.INTERRUPTED_BY_OS
        )
        val invalidStart = reduceCapturePhase(
            interrupted,
            CaptureSignal.START
        )
        assertEquals(CapturePhase.INTERRUPTED, invalidStart)
    }
}
```

Đây là **unit tests mô hình**, chưa chạy; reducer chưa chứng minh CameraX thật phát event đúng thứ tự hoặc file MP4 parse được. App thật phải thêm session ID, serialized state owner, timeout, permissions, cancellation và storage journal.

### 22.2. Swift reducer để đối chiếu chính sách trên iOS

```swift
enum CaptureState: Equatable {
    case idle
    case preparing
    case recording
    case interrupted
    case finalizing
    case ready
    case invalid
    case cancelled
}

enum CaptureAction {
    case start
    case platformStarted
    case osInterrupted
    case stop
    case validated
    case invalidOutput
    case cancel
}

func nextState(
    _ current: CaptureState,
    on action: CaptureAction
) -> CaptureState {
    switch (current, action) {
    case (.idle, .start): return .preparing
    case (.preparing, .platformStarted): return .recording
    case (.recording, .osInterrupted): return .interrupted
    case (.recording, .stop), (.interrupted, .stop):
        return .finalizing
    case (.finalizing, .validated): return .ready
    case (.finalizing, .invalidOutput): return .invalid
    case (.preparing, .cancel),
         (.recording, .cancel),
         (.interrupted, .cancel):
        return .cancelled
    default: return current
    }
}
```

```swift
import XCTest

final class CaptureStateTests: XCTestCase {
    func testStopNeedsFinalize() {
        XCTAssertEqual(
            nextState(.recording, on: .stop),
            .finalizing
        )
    }

    func testLateFinalizeDoesNotResurrectCancelledSession() {
        let cancelled = nextState(.recording, on: .cancel)
        XCTAssertEqual(
            nextState(cancelled, on: .validated),
            .cancelled
        )
    }

    func testInterruptionDoesNotAutomaticallyRecordAgain() {
        let interrupted = nextState(
            .recording, on: .osInterrupted
        )
        XCTAssertEqual(
            nextState(interrupted, on: .start),
            .interrupted
        )
    }
}
```

**Mã reducer chỉ chứng minh domain transition**. Nếu codec finalize callback đến sau account switch, guard session owner phải nằm **trước khi dispatch** `.validated`; reducer đơn lẻ không biết account B là ai.

### 22.3. Ba tầng tự động hóa

| Tầng | Kỹ thuật | Có thể chứng minh | Không chứng minh |
|---|---|---|---|
| Unit | Pure reducer, policy functions, byte estimator, fake clock | State không tự READY, Stop idempotent, phép tính | Camera/mic/audio route OS thật |
| Integration | Fake Camera/Media adapter, temp file fixture, Room/SwiftData, mock backend | Crash windows, retry/ACK, track validator, owner | Thermal/codec quirks của OEM |
| Instrumented/device | Android instrumentation, XCTest UI/integration, camera/mic/headset thật, network fault hook | Lỗi runtime, orientation, interruption, storage, route | Mọi thiết bị trên thị trường |

Nên dùng **test doubles** ở các ranh giới camera, clock, network và filesystem để đưa đúng event/exception. Nhưng không tự tuyên bố test double đại diện cho mọi hành vi hardware.

### 22.4. Tạo tình huống gián đoạn an toàn

- **Cuộc gọi:** test trên thiết bị thử với số/đường dây được phép, không thực hiện cuộc gọi gây phiền nhiễu người khác; có thể dùng audio interruption test harness cho unit và xác nhận trên máy thật cho release.
- **Mất mạng:** dùng network link conditioner/proxy/backend fault injection trong lab; ghi chính xác **trước gửi**, **sau server commit trước ACK** hay **giữa các chunk**.
- **Storage nearly full:** dùng emulator/test device hoặc storage sandbox với giới hạn an toàn; không lấp đầy đĩa thiết bị cá nhân làm hỏng hoạt động khác.
- **Process death:** dùng phương tiện kiểm thử phù hợp OS và chụp DB/file state; **user force-stop khác system memory kill**. Không lấy một test force-stop làm minh chứng WorkManager/BGTask tự chạy lại.
- **Permissions:** reset/cấp/thu hồi trong môi trường test theo OS, chú ý xóa app data có thể xóa cả fixture; ghi rõ trạng thái trước mỗi ca.
- **Thermal:** dùng performance test trong điều kiện được phép, không cố làm nóng máy quá mức; ghi các hạn chế công cụ.
- **Camera occupied:** dùng một ứng dụng test khác được phép mở camera, đo lỗi/OS capability thật; không cố phá API camera.
- **Media corrupt:** dùng file test giả được tạo để có track hỏng/thiếu/truncated, không dùng nội dung riêng tư.

### 22.5. Công cụ kiểm tra file độc lập

Nếu môi trường QA có một công cụ probe media (ví dụ `ffprobe`) được phép cài, có thể đối chiếu thông tin container/streams/duration từ **file test hợp pháp**:

```bash
ffprobe -v error -show_entries format=duration,size,format_name -show_entries stream=index,codec_type,codec_name,width,height -of json fixture-video.mp4
```

**Đây là lệnh tham khảo chưa chạy**, output phụ thuộc bản công cụ/file và không chứng minh decode mọi frame. Cần so thêm playback trên Android/iOS, audio track thực tế, rotation/transform/color và checksum. Không xuất raw media hoặc log chứa signed URL ra hệ thống công khai.

### 22.6. Thử nghiệm các kết quả race

Tối thiểu cần các chuỗi event giả:

```text
Race A — duplicate stop:
  Start -> Started -> User Stop -> Deadline Stop -> Finalize OK
Expected:
  one Stop action, one validation, one attachment ID.

Race B — logout before finalization:
  Start for account A -> Recording -> A logout / B login
  -> AVCapture/CameraX Finalize for A
Expected:
  no attachment added to account B, A data retained/cleaned by policy.

Race C — file validated but process dies:
  Finalize -> validate -> file move -> PROCESS DEAD before DB READY
Expected:
  recover through owner-scoped journal, no duplicate upload.

Race D — server ACK lost:
  READY local -> upload op-1 -> backend commit -> ACK dropped
  -> retry status for op-1
Expected:
  one accepted attachment on server, local SYNCED only after receipt.

Race E — media chosen twice:
  Picker A -> loading; user selects B -> loading;
  callback A arrives after B
Expected:
  only result of current item/session is attached; old result cleaned.
```

Không cần tạo hết race trên máy thật để test policy reducer, nhưng **những race liên quan OS/codec** vẫn cần được thử trên thiết bị mục tiêu khi kết luận khả năng phát hành.

## 23. Ma trận kiểm thử camera/media trên nhiều thiết bị

Các mã sau là **kịch bản đề xuất chưa thực thi**. Ghi `PASS` khi đã chạy và có bằng chứng đúng expected; `FAIL` khi đã chạy nhưng sai; `BLOCKED` nếu không có máy, dữ liệu, quyền hoặc công cụ để quan sát; `N/A` khi tính năng thực sự không áp dụng và có lý do. Không biến việc **đọc được code** thành bằng chứng chạy trên điện thoại.

### 23.1. Capability và compatibility

| Mã | Điều kiện / thao tác | Kỳ vọng | Phạm vi |
|---|---|---|---|
| **CMI-01** | DEV-A1 Android thấp nhất hỗ trợ, mở camera sau | Preview khởi động, lifecycle/permission đúng | Device/capability |
| **CMI-02** | DEV-A2 Android đời mới, kiểm tra 1080p30 | Chỉ chọn khi capability hỗ trợ; metadata thực khớp | Android encode |
| **CMI-03** | DEV-A3 Android OEM khác/RAM thấp | Không crash/OOM khi preview/record và xem lại | Android stability |
| **CMI-04** | DEV-I1 iPhone iOS thấp nhất hỗ trợ | Capture/AVPlayer hợp lệ theo deployment target | iOS compatibility |
| **CMI-05** | DEV-I2 iPhone iOS mới, camera nhiều lens | Discovery lens/format, không hardcode khả năng | iOS camera |
| **CMI-06** | Máy không có camera trước/ultra-wide | Không mở device null; fallback camera có sẵn/text | Capability |
| **CMI-07** | Cấu hình 4K/60 fps không được hỗ trợ | App hạ lựa chọn với UI đúng hoặc báo unavailable | Codec/capability |
| **CMI-08** | File AVC phát trên máy, HEVC chỉ trên một số máy | Detect decode support/fallback, không crash | Cross-device decoder |
| **CMI-09** | Import JPEG, HEIC và PNG hợp lệ | Decode, orientation, thumbnail theo contract | Image formats |
| **CMI-10** | Portrait/landscape/tablet/foldable theo phạm vi | Preview scale/crop đúng, controls còn thao tác được | Display/UI |

### 23.2. Quyền, camera và thao tác ghi

| Mã | Điều kiện / thao tác | Kỳ vọng | Phạm vi |
|---|---|---|---|
| **CMI-11** | Cài app mới, chỉ nhập ghi chú chữ | Không tự xin CAMERA/mic, lưu form được | Permissions |
| **CMI-12** | Người dùng từ chối CAMERA | Không mở camera, có picker/nhập chữ fallback | Permissions/UX |
| **CMI-13** | Người dùng cấp CAMERA và bấm Quay | Chỉ start khi owner/permission/hardware đủ | Capture |
| **CMI-14** | Quyền CAMERA bị thu hồi giữa hai thao tác | Check lại và handle lỗi, không tiếp tục vô quyền | Lifecycle/security |
| **CMI-15** | Camera granted, mic denied, user chọn silent video | Video track có; audio track vắng theo policy | Permissions/media |
| **CMI-16** | Mic denied khi ghi voice memo audio-only | Không tạo audio rỗng như thành công, nhập chữ được | Permissions |
| **CMI-17** | User hủy Photo Picker/PhotosPicker | Giữ draft, không tạo attachment giả | Picker |
| **CMI-18** | iOS PhotoKit chỉ có limited access | Tôn trọng tập đã chọn, không ép full library | iOS Photos |
| **CMI-19** | Android picker trả `content://` cloud provider | Dùng ContentResolver/import, không dựa file path | Android import |
| **CMI-20** | iOS document provider URL security-scoped | Đọc/copy khi có quyền, đóng scope đúng | iOS import |
| **CMI-21** | Bấm Start nhiều lần nhanh | Một session/recorder, không double capture | Concurrency |
| **CMI-22** | Camera đang bị app khác chiếm | Báo bận/không thể mở, không làm mất note | Camera contention |

### 23.3. Gián đoạn và quản lý vòng đời

| Mã | Điều kiện / thao tác | Kỳ vọng | Phạm vi |
|---|---|---|---|
| **CMI-23** | User quay mục tiêu 30 giây rồi Stop | Chuyển FINALIZING, chỉ READY sau validation | Capture lifecycle |
| **CMI-24** | User Stop trùng deadline Stop | Platform stop/finalize/attachment chỉ một lần | Race |
| **CMI-25** | Cuộc gọi ở giây 12 khi quay có audio | Không báo đủ 30s; partial valid hoặc INVALID đúng thực tế | Interruption |
| **CMI-26** | Cuộc gọi kết thúc/InterruptionEnded | Không tự bật lại camera/mic trái intent | Privacy/lifecycle |
| **CMI-27** | App vào nền giữa quay | Dừng/interrupt theo policy và OS, giữ draft | Background |
| **CMI-28** | Khóa màn hình khi quay foreground | Không hứa tiếp tục vô hạn; state/file rõ | Device lifecycle |
| **CMI-29** | Xoay màn hình trong preview | Preview transform/UI đúng, không mở camera hai lần | Rotation |
| **CMI-30** | Xoay máy giữa recording | Không tạo file/session trùng; saved orientation hợp lệ | Rotation/capture |
| **CMI-31** | OS kill tiến trình trong recording | Không giả callback Finalize; journal báo incomplete | Process death |
| **CMI-32** | Mở lại app sau capture bị kill | Recovery không tự publish partial, không mất note | Persistence |
| **CMI-33** | Account A logout rồi B login trong capture | Session A dừng/khóa; không gắn file vào B | Security |
| **CMI-34** | Finalize callback A tới sau khi B đã login | Drop/fence callback cũ, không ghi DB của B | Race/security |
| **CMI-35** | User bấm Hủy khi encoder đang xử lý | Không tạo READY giả; dọn đúng file owner khi an toàn | Cancellation |
| **CMI-36** | Device nóng/encode bị throttle | Ghi frame/thermal errors, không tuyên bố chất lượng giả | Thermal |

### 23.4. Dung lượng, định dạng và tính toàn vẹn file

| Mã | Điều kiện / thao tác | Kỳ vọng | Phạm vi |
|---|---|---|---|
| **CMI-37** | 15 MB free và video nominal 22,98 MB | Cảnh báo/không hứa đủ chỗ; handle runtime error | Storage |
| **CMI-38** | Storage đầy trong khi recorder ghi | Không publish corrupt file; giữ text và báo lỗi | Runtime I/O |
| **CMI-39** | Finalize trả file 0 byte | INVALID, không upload | Integrity |
| **CMI-40** | File đặt đuôi .mp4 nhưng không phải MP4 | Parser reject, không trust extension | Content validation |
| **CMI-41** | MP4 có metadata nhưng thiếu video track | Không READY như video hợp lệ | Track validation |
| **CMI-42** | Video intentionally silent | Có video track, audio track absent, UI rõ | Media policy |
| **CMI-43** | User đã chọn audio và quyền đủ | Track audio phải có/nghe được theo acceptance test | Audio integrity |
| **CMI-44** | Duration/width/rotation metadata sai hoặc thiếu | Quality flag/error, không điền giả 30s/1080p | Metadata |
| **CMI-45** | Video portrait, front camera mirror, rotation metadata | Playback/thumbnail hiện đúng hướng | Orientation |
| **CMI-46** | HEVC profile không được decoder hỗ trợ | Fallback/unsupported message, không crash | Codec |
| **CMI-47** | Video HDR phát trên màn SDR/khác màu | Màu tương đối đúng hoặc limitation được nêu | Color/HDR |
| **CMI-48** | Video variable frame rate và dropped frames | Duration/quality theo timestamp, không mặc định 900 frames | Frame timing |
| **CMI-49** | Clip partial ở giây 12 sau interruption | Chỉ giữ nếu decode/quality đạt và user đồng ý | Partial recovery |
| **CMI-50** | MP4 parse được nhưng một đoạn sample decode lỗi | Deep validation/playback phát hiện, không pass metadata-only | Decode |

### 23.5. Playback, audio focus và route changes

| Mã | Điều kiện / thao tác | Kỳ vọng | Phạm vi |
|---|---|---|---|
| **CMI-51** | Player mất audio focus khi đang phát memo | Pause/duck theo policy, không tự phát lớn | Android playback |
| **CMI-52** | Cuộc gọi đến khi AVPlayer/ExoPlayer phát | Pause/interruption state, không tự play trái intent | Android/iOS audio |
| **CMI-53** | Rút tai nghe khi phát nội dung nhạy cảm | Pause/safe output policy, tránh lộ qua loa | Audio route/privacy |
| **CMI-54** | Bluetooth headset disconnect giữa Play | Không crash; route/pause state rõ | Audio hardware |
| **CMI-55** | OS đổi route do session/category change | Phân loại lý do, không coi tất cả là unplug | AVAudioSession |
| **CMI-56** | User Play/Pause/Seek tới cuối file local | State READY/ENDED, controls đúng, không xóa file | Playback UX |
| **CMI-57** | App hứa offline replay, đã import file bền vững | Phát được khi mất mạng và đúng tài khoản | Offline playback |
| **CMI-58** | Remote video buffering/network dropout | Player hiển thị buffering/retry theo policy | Streaming |
| **CMI-59** | Media3/AVPlayer báo ready trước khi tải hết | Không ghi “toàn bộ file đã tải” từ ready state | State semantics |
| **CMI-60** | Large Text/TalkBack/VoiceOver khi playback lỗi | Trạng thái và fallback có nhãn, controls truy cập được | Accessibility |

### 23.6. Upload, account isolation và recovery

| Mã | Điều kiện / thao tác | Kỳ vọng | Phạm vi |
|---|---|---|---|
| **CMI-61** | File finalized READY khi offline | Local file + attachment + pending operation còn sau restart | Offline |
| **CMI-62** | Mất mạng trước gửi attachment | Server chưa nhận, local pending còn | Network |
| **CMI-63** | Server commit file, ACK bị mất | ACK_UNKNOWN; reconcile same ID, không upload thành bản trùng | Idempotency |
| **CMI-64** | Chunk upload timeout sau gửi một phần | Query confirmed offset, không tin local offset chưa ACK | Resumable upload |
| **CMI-65** | Checksum sau upload không đúng | Không SYNCED, không công bố corrupt attachment | Integrity |
| **CMI-66** | Retry cùng attachment ID/operation ID | Backend accepted effect chỉ một lần | Backend contract |
| **CMI-67** | User B cố fetch media thuộc A | Backend từ chối, không rò signed URL/file | Authorization |
| **CMI-68** | A logout, worker A còn chạy, B login | Không dùng token B gửi file A; callback không ghi store B | Session fencing |
| **CMI-69** | File move xong nhưng DB READY chưa commit, app crash | Journal phục hồi đúng owner, không tạo hai attachment | Recovery |
| **CMI-70** | Cleanup TTL chạy khi local READY chưa ACK | Không xóa bản duy nhất của attachment pending | Retention |

### 23.7. Privacy, hiệu năng và phát hành

| Mã | Điều kiện / thao tác | Kỳ vọng | Phạm vi |
|---|---|---|---|
| **CMI-71** | Import ảnh có EXIF GPS nhưng note không cần vị trí | Không tự thu/gắn location trái policy | Privacy |
| **CMI-72** | Media upload request có token/signed URL | Logs/telemetry không tiết lộ secrets | Security audit |
| **CMI-73** | A logout, thumbnail cache còn | B không nhìn thấy thumbnail/file của A | Cache isolation |
| **CMI-74** | User hủy ghi âm/chụp | File tạm/preview được dọn theo policy, không upload | Data minimization |
| **CMI-75** | User yêu cầu xóa attachment đã sync | Local/backend deletion status minh bạch | Deletion |
| **CMI-76** | Restore backup thiếu file hoặc key | Không crash, metadata không sai owner/READY | Backup/recovery |
| **CMI-77** | Import ảnh pixel rất lớn hoặc video dài | Streaming/downsample/bounded memory, không OOM | Performance |
| **CMI-78** | Lặp thử 5 lần cùng profile trên máy thật | Báo variability, startup latency, frame drops, thermal | Performance evidence |
| **CMI-79** | So battery/thermal trên máy thật với baseline | Không suy ra mAh từ relative score hoặc simulator | Energy evidence |
| **CMI-80** | Nâng OS/SDK/codec dependency và release review | Re-run permission/interrupt/format/device smoke matrix | Regression |

### 23.8. Ca ưu tiên để phát hiện mất dữ liệu

Vòng đầu ưu tiên `CMI-11..17`, `CMI-21..35`, `CMI-37..45`, `CMI-49/50`, `CMI-53/54`, `CMI-61..70` và `CMI-71..76`. Đây là những đường có thể gây **mất nháp, báo lưu giả, lộ nội dung, tạo upload trùng hoặc mất attachment chưa ACK**. Với sản phẩm có yêu cầu codec/HDR hoặc Bluetooth đặc biệt, bổ sung nhóm `CMI-46..48` và `CMI-51..60` vào nhóm chặn phát hành.

### 23.9. Mẫu báo cáo cho một ca gián đoạn

```text
Test case: CMI-25
Run ID: media-lab-run-01
Device: [model, OS, camera facing, lens, codec capabilities]
App: [build, target SDK / deployment version]
Account / note: test-A / CV-057
Capture session: media-s57-01
Requested mode: 1080p30, video with audio, max 30 seconds
Interruption injected: incoming call at ~12 seconds

Expected:
  - No attachment presented as a completed 30-second video.
  - Recorder/platform enters interrupted/stop/finalize path.
  - Partial file, if any, validated before user may keep it.
  - Note title/body remain saved; no duplicate attachment.
  - Camera/mic do NOT auto-resume after call without current intent.

Actual:
  [platform callbacks with session ID, sanitized]
  [file bytes, parsed tracks, duration, decode result]
  [final UI and local DB state]

Result: PASS / FAIL / BLOCKED / N/A
Evidence: [device logs without private media,
           session journal, validation summary, screenshot]
```

**Ghi rõ sự kiện có thể quan sát:** nếu thiết bị/OS thực tế không làm dừng video vì incoming call, test không được giả rằng đã có interruption; cần ghi behavior và đánh giá theo acceptance policy. Để kiểm chứng riêng nhánh reducer, fake event injection có thể cho PASS unit test nhưng **không thay kết quả device test**.

### 23.10. Mẫu báo cáo fault injection sau upload

```text
Test case: CMI-63
File: attachmentId att-057-video-1
Upload operation: op-upload-057-1
Server fixture: authenticated test-A, note CV-057
Failure point: AFTER backend commit, BEFORE client receives ACK

Expected:
  - One server attachment ID/revision for op-upload-057-1.
  - Client state ACK_UNKNOWN until receipt/reconciliation.
  - Retry does not create another attachment.
  - READY local file is retained across network/OS restart.
  - User sees “Đã lưu trên máy, chờ xác nhận đồng bộ”.

Actual: [server audit, upload session, app outbox, device file]
Result: PASS / FAIL / BLOCKED / N/A
```

**Không ghi PASS nếu chỉ làm mất mạng trước khi upload**, vì như vậy không kiểm chứng tình huống **server đã commit nhưng ACK thất lạc**. Nếu backend không hỗ trợ test hook/reconciliation, đánh dấu `BLOCKED` và nêu rõ giới hạn.

## 24. Bài thực hành: kiểm thử camera/video qua gián đoạn và nhiều thiết bị

### 24.1. Dữ kiện đầu vào

Dùng **một báo cáo** và **các lần chạy độc lập**:

- Tài khoản giả `test-A`, ghi chú `CV-057` với title “Kiểm tra tủ điều khiển”, phần chữ đã lưu local.
- Video tùy chọn, user chọn quay tối đa **30 s** bằng camera sau khi có quyền; mục tiêu **1920×1080 @ 30 fps nếu được hỗ trợ**.
- Nếu người dùng bật audio và có quyền mic, video có track audio; nếu denied có thể quay silent theo contract của bài.
- Định dạng ưu tiên/được giả định cho phép tính là **H.264/AVC trong MP4, trung bình 6 Mb/s video và AAC 128 kb/s audio**. Việc encoder thật có tạo đúng như vậy phải được đo, không mặc định.
- File attachment được sinh `attachmentId=att-057-video-1`, session ban đầu `media-s57-01`. Upload operation sau user confirm là `op-upload-057-1`.
- Test trên các **lớp thiết bị** `DEV-A1/A2/A3/DEV-I1/I2` và `DEV-I3` nếu app hỗ trợ iPad; ghi model cụ thể khi chạy.
- Các fault **tách riêng**: cuộc gọi ở giây 12, storage chỉ còn 15 MB, audio route bị rút, process death giữa finalize và HTTP ACK loss sau backend commit.

**Không dùng dữ liệu cá nhân thật.** Clip fixture có thể chỉ quay một bảng màu/đồ vật không nhạy cảm và âm thanh test có quyền sử dụng; không ghi hình người ngoài hoặc thiết bị công ty khi chưa được phép.

### 24.2. Nhiệm vụ triển khai

1. **Định nghĩa khả năng:** trước khi bắt đầu, query hardware và codec/resolution; map device nào hỗ trợ 1080p30, silent video, camera facing, AAC playback.
2. **Thiết kế state machine:** `IDLE → PREPARING → RECORDING → FINALIZING → READY/INVALID`; gián đoạn có trạng thái `INTERRUPTED`, hủy có `CANCELLED`.
3. **Android:** bind CameraX preview/video đúng lifecycle; cấu hình output app-private; kiểm tra CAMERA/mic riêng, chuyển `VideoRecordEvent.Finalize` thành result theo `sessionId`.
4. **iOS:** dùng AVCaptureSession/AVCaptureMovieFileOutput hoặc pipeline được dự án chọn; observe interruption/runtime error và kiểm tra delegate finalize; giữ owner qua SwiftUI view updates.
5. **Tạo fallback:** camera/mic unavailable không làm mất text note; có thể chọn ảnh qua picker hoặc lưu note không attachment.
6. **Dựng file validator:** đảm bảo file tồn tại/đọc được, loại media đúng, track video, duration, codec/profile, orientation; thử decode/playback một số đoạn. Nếu audio được yêu cầu, kiểm tra track audio.
7. **Bật theo dõi audio:** Android Media3/AudioFocus/becoming noisy; iOS AVAudioSession interruption/route change; định nghĩa hành vi pause/resume theo intent.
8. **Chạy happy path** trên ít nhất một Android/iPhone thật: quay và phát lại; so actual duration/resolution/FPS, không dùng values requested làm actual.
9. **Case cuộc gọi ở giây 12:** xác minh session không âm thầm resume; file partial nếu có chỉ được giữ sau validation với nhãn chính xác và quyết định của user.
10. **Case còn 15 MB:** dự tính 22,98 MB theo bitrate giả định; kiểm tra app không hứa quay đủ 30 s và lỗi ghi runtime không công bố corrupt file.
11. **Case xoay máy:** khi preview và khi recording; đảm bảo không tạo thêm session/file và video saved đúng orientation.
12. **Case rút tai nghe:** phát một voice memo giả rồi ngắt route; theo policy bảo vệ riêng tư, player pause hoặc hiển thị confirmation trước khi phát loa.
13. **Case process death:** giết tiến trình bằng phương tiện thử phù hợp, đọc journal/temp/READY/outbox sau restart; không tự coi file partial là đã lưu.
14. **Case mất ACK:** backend test hook cố ý drop HTTP receipt sau khi commit file; client giữ `ACK_UNKNOWN` và retry/reconcile **cùng `op-upload-057-1`/attachment ID**, chứng minh server chỉ một attachment.
15. **Tạo report per-device:** capability, OS/build, permission, file metadata, audio/video tracks, duration, decoded quality, interruption events, storage, receipt and result.
16. **Rà security/privacy:** EXIF GPS, file tạm, cache, signed URL trong logs, account switch A/B, deletion/retention.
17. **Chạy ma trận CMI:** ghi PASS/FAIL/BLOCKED/N/A với bằng chứng và lý do, không tự gán PASS cho ca chưa có thiết bị thật.

### 24.3. Đáp án tự đối chiếu về số liệu

| Câu hỏi | Phép tính/diễn giải | Kết quả giả định |
|---|---|---|
| Video 6 Mb/s × 30 s | \(6.000.000\times30/8\) | **22,5 MB** |
| Audio 128 kb/s × 30 s | \(128.000\times30/8\) | **0,48 MB** |
| Tổng payload 30 s | \(22,5+0,48\) | **22,98 MB** |
| Clip sau 12 s ở cùng bitrate | \((6.000.000+128.000)\times12/8\) | **9,192 MB** |
| Số frame nominal 30 fps × 30 s | \(30\times30\) | **900**, không bảo đảm actual |
| 15 MB free so với payload 22,98 MB | \(22,98-15\) | **Thiếu nominal 7,98 MB**, chưa tính overhead |
| Video silent 30 s | \(6.000.000\times30/8\) | **22,50 MB**, không có audio track theo policy |
| Server ACK mất sau upload | Không tính bằng bytes; đối soát operation ID | **Một accepted attachment**, không hai |

Nếu file thực quay có kích thước khác 22,98 MB mà codec/player/quality vẫn hợp lệ, không tự đánh FAIL: bitrate là **giả định**, không phải byte-exact output. Nếu file bị gián đoạn, không lấy 9,192 MB làm expected exact — phải dùng kết quả validator và duration thật.

### 24.4. Những đáp án phải dựa vào chính sách, không chỉ phép tính

| Vấn đề | Kết luận đúng |
|---|---|
| User bấm Stop | Mới là **yêu cầu** dừng; chưa phải file READY |
| CameraX/AVFoundation finalize callback | Chứng minh API hoàn tất một bước; **vẫn cần validate** theo business rule |
| Cuộc gọi đến giữa recording | Thực tế OS khác nhau; không tự resume camera/mic; partial phải được gắn nhãn |
| Rút headphone khi phát memo | Tránh âm thanh riêng tư tự bật loa nếu policy là pause |
| Storage full khi encode | Không tạo READY/UPLOAD cho file chưa hợp lệ |
| Chỉ có 15 MB trống | Không đủ cho 22,98 MB nominal, vẫn cần bắt runtime failure |
| User logout, B login | Không gắn media/callback/operation cũ của A vào B |
| Background worker hoàn tất | Không đồng nghĩa server ACK |
| Photo Picker user hủy | Không phải permission denied hay lỗi dữ liệu |
| iOS AVAsset báo playable | Bằng chứng một phần, không bảo đảm decode mọi frame |
| App cần giữ attachment offline | Phải dùng file app-private bền vững, không chỉ temporary picker URL |

### 24.5. Mẫu báo cáo cuối của bài thực hành

```text
CAMERA & MEDIA INTERRUPTION REPORT
Project feature: Field note CV-057
Test run ID: [opaque lab run ID]
App version: [build, flavor, SDK target/deployment]
Device: [model, OS version, OEM/SoC, camera/codec capabilities]
Account scope: test-A

Capture configuration
  camera facing/lens: [actual]
  requested mode: 1080p30, AVC/H.264, audio on/off
  actual mode: [parsed track metadata + playback]
  sessionId: media-s57-01
  attachmentId: att-057-video-1

Fault scenario (choose ONE per independent run)
  [ ] normal 30s capture
  [ ] incoming call around 12s
  [ ] free storage ~15MB
  [ ] headphone disconnect during playback
  [ ] process death during finalize
  [ ] ACK drop after server commit

Observed
  session state timeline: [...]
  permission/route/interruption events: [...]
  local file state: TEMP / READY / INVALID / MISSING
  actual bytes/duration/video+audio tracks: [...]
  orientation and decode/playback result: [...]
  local note text preserved: YES / NO
  upload operation/ACK: [...]
  privacy/log/file retention review: [...]

Result: PASS / FAIL / BLOCKED / N/A
Evidence: [sanitized event IDs, media analyzer report,
           database journal/outbox, screenshots/test tools]
Reason for BLOCKED/N/A: [...]
```

Không nhập token, signed URL thật, gương mặt, giọng nói hoặc nội dung tài liệu nội bộ vào báo cáo. Nếu chỉ dùng fake interruption reducer, đánh dấu đúng **unit/integration layer** và để lại device test là chưa được xác minh.

## 25. Quy trình đánh giá và chốt thiết bị kiểm thử trước release

### 25.1. Ma trận coverage theo rủi ro

Một danh sách các mã CMI được đánh dấu PASS vẫn chưa đủ nếu tất cả chạy trên cùng một Android emulator. Nhóm phát triển cần đối chiếu:

| Nhóm rủi ro | Bằng chứng tối thiểu cần có |
|---|---|
| Camera HAL + encoder | Android máy thật trên các OEM/chipset mục tiêu và iPhone thật |
| Audio focus/route | Tai nghe/Bluetooth và cuộc gọi thật trên các platform được hỗ trợ |
| App lifecycle | Background, rotate, lock, process death thực tế theo từng OS |
| Media integrity | Parser + decode/playback + track/duration/orientation |
| Low storage/low memory | Device/test sandbox có điều kiện kiểm soát |
| Formats | File fixtures AVC/HEVC/HEIC/JPEG/VFR/HDR khi hỗ trợ |
| Offline/upload | Backend idempotency/fault injection + local outbox |
| Privacy | Metadata, logs, cache, file owner và backend access |
| Accessibility | TalkBack/VoiceOver/large text và focus sau interruption |
| App upgrade | Schema migration, file references, pending uploads và permissions |

### 25.2. Tính ưu tiên

Nếu nguồn lực hạn chế:

1. **Chặn mất dữ liệu và rò riêng tư trước:** partial invalid được publish, account A/B cross-link, upload trùng, callback auto mic resume, file READY mất sau restart.
2. **Chặn lỗi không tương thích phổ biến:** camera missing, quality fallback, HEIC/HEVC và orientation, audio route.
3. **Chặn suy giảm nghiêm trọng:** low-storage, OOM, thermal, startup/seek latency vượt ngưỡng sản phẩm.
4. **Mở rộng khả năng hỗ trợ:** lens/codec profile/HDR/tablet/OEM bổ sung theo thiết bị người dùng mục tiêu.

Không phát hành tính năng quay video có audio nếu chưa kiểm thử một vòng **ghi — finalize — validate — playback — upload/retry** trên thiết bị thực thuộc các lớp hỗ trợ quan trọng. Nếu chỉ mới có unit tests và simulator UI, báo rõ phạm vi chưa được xác minh.

### 25.3. So sánh Android/iOS không có nghĩa file output phải byte-identical

Hai SDK có thể chọn codec profile, bitrate, container metadata, orientation transform và VFR khác nhau nhưng đều thỏa acceptance criteria. Điều cần đối chiếu:

- Người dùng hoàn thành được cùng mục đích và biết trạng thái.
- Media decode/playback được trên thiết bị cần hỗ trợ.
- Duration, quality và track presence trong mức nghiệp vụ cho phép.
- Không mất note text hoặc phát ra âm thanh ngoài intent.
- File local/remote có owner và ACK đúng.
- Gián đoạn được biểu diễn trung thực thay vì “Đã lưu thành công” giả.

**Không chọn thư viện đa nền tảng chỉ vì giảm số dòng code:** nếu framework che mất thông tin error/interrupt cụ thể của CameraX hoặc AVFoundation, cần adapter native và test OS-specific. Ngược lại, state machine, upload protocol, test fixtures, privacy policy và báo cáo có thể dùng chung ở cấp đặc tả/logic bất kể UI native hay cross-platform.

## 26. Những lỗi thiết kế thường gặp

| Triệu chứng | Nguyên nhân có thể | Khắc phục |
|---|---|---|
| UI báo Saved ngay sau Stop | Lẫn user action với encoder finalize | Chờ result + validator + DB commit |
| Video có file nhưng không mở được | MP4/MOV chưa finalize, thiếu index/track, I/O fail | Staging, validation, INVALID/quarantine |
| Clip 12 giây được báo đủ 30 giây | Dùng timer UI thay media duration | Parse actual timeline và interruption flag |
| Mỗi lần xoay máy xuất hiện recorder mới | Recorder tạo trong view render/recomposition | Session owner độc lập, lifecycle binding |
| Cuộc gọi kết thúc rồi camera tự quay tiếp | Auto-resume không check intent/generation | Explicit policy + session fence |
| Ghi video không tiếng dù UI báo mic bật | Permission/route/input không có track | Check actual audio track và recorder config |
| Mic denied khiến không thể lưu ghi chú | App gộp core Save với optional audio | Tách Save use case và fallback text |
| Playback phát ra loa khi rút tai nghe | Không xử lý becoming noisy/route change | Pause theo privacy policy |
| Android URI chọn ảnh gây `FileNotFoundException` | Dùng `File(uri.path!!)` hoặc quyền provider đã mất | ContentResolver/import bền vững |
| iOS file từ Photos/Files biến mất sau restart | Giữ temporary URL thay vì copy | Persist media trong app-private store |
| 1080p30 trên máy không hỗ trợ | Hardcode camera quality/format | Capability query, fallback và test |
| Video portrait bị nằm ngang | Bỏ qua rotation/preferredTransform | Test preview + saved transform |
| Cùng clip có hai attachment sau timeout | Tạo mới operation/attachment ID khi retry | Stable IDs, backend idempotency |
| File local bị dọn trước server ACK | Xem READY pending như cache vô giá trị | Retention phân loại pending vs disposable |
| File A xuất hiện khi tài khoản B login | Không phân vùng cache/journal/callback | Owner + session generation + backend auth |
| App OOM khi import ảnh/video | Đưa toàn bộ dữ liệu vào RAM | Streaming/downsampling/bounded buffers |
| Tester nói “file valid” chỉ vì bytes > 0 | Không kiểm container/track/decode | Validator nhiều tầng |
| Giảm bitrate làm mất chữ trong clip | Chỉ tối ưu size không đo chất lượng | Quality acceptance test với fixture thật |
| iOS simulator PASS, máy thật FAIL audio | Simulator không tương đương route/hardware | Device test với tai nghe/Bluetooth |
| Báo pin hao “2 mAh” từ energy score | Lẫn đơn vị/estimate | Dùng đơn vị công cụ, không tự quy đổi |
| Không thu hồi file export sau xóa note | Bỏ quên copy MediaStore/Photos/CDN | Retention/deletion workflow minh bạch |

## 27. Câu hỏi tự kiểm tra

1. Tại sao một video file tồn tại với kích thước lớn hơn 0 vẫn có thể là file không hợp lệ?
2. Khác nhau giữa user Stop, platform Finalize, validation pass, DB READY và server ACK là gì?
3. Vì sao camera/mic permission phải kiểm tra theo tính năng, không chặn toàn bộ form Nhật ký?
4. Media3 audio focus khác lỗi microphone khi quay video ra sao?
5. Trên iOS, notification `AVCaptureSessionInterruptionEnded` có buộc app tự quay tiếp không?
6. Khi cuộc gọi đến ở giây thứ 12, vì sao không được báo “Đã ghi video 30 giây”?
7. Với video bị gián đoạn nhưng parse/decode được, user nên có những lựa chọn nào?
8. Nếu mic denied nhưng camera granted, khi nào video không tiếng là kết quả hợp lệ?
9. Vì sao không hardcode camera front/back, 4K hoặc codec HEVC cho mọi thiết bị?
10. Vì sao xoay máy cần kiểm tra cả preview và file saved?
11. Một file MP4 portrait có thể dùng rotation metadata như thế nào, và vì sao width/height chưa đủ?
12. Bằng chứng nào cho biết một video có audio track thật chứ không chỉ icon microphone trong UI?
13. Khi user rút tai nghe khi đang phát nội dung nhạy cảm, những rủi ro UX/privacy nào xảy ra?
14. Vì sao PhotosPicker/Android Photo Picker và quyền đọc toàn thư viện là hai cách tiếp cận khác nhau?
15. Vì sao không thể biến content URI từ provider thành filesystem path bằng `File(uri.path!!)`?
16. Tại sao file đang nằm trong thư mục tmp không đủ để hứa phát offline sau restart?
17. Với video 6 Mb/s và audio 128 kb/s trong 30 giây, payload nominal là bao nhiêu MB?
18. Tại sao 15 MB trống là mức rủi ro với cấu hình 30 giây giả định, nhưng vẫn không phải một ngưỡng chung cho mọi video?
19. Khi bitrate thực là VBR, vì sao không thể yêu cầu file cuối đúng từng byte theo công thức nominal?
20. 30 fps × 30 s = 900 frames có nghĩa chắc chắn file có đúng 900 frame không?
21. Tại sao `MediaExtractor`/`AVAsset` đọc được track chưa chứng minh toàn bộ timeline giải mã thành công?
22. Nếu OS kill app trước callback finalize, làm sao không đánh mất hoặc công bố nhầm file?
23. Điều gì có thể xảy ra ở khoảng giữa move file và commit DB; journal giúp gì?
24. Vì sao Stop phải idempotent khi user nhấn Stop đúng lúc deadline kích hoạt?
25. Khi server đã commit video nhưng ACK mất, vì sao retry cùng operation ID quan trọng?
26. Vì sao object storage ETag không mặc nhiên là checksum SHA-256 của video?
27. Nếu A logout và B login trước callback upload A, hệ thống phải kiểm tra những định danh nào?
28. HEIC/HEVC/HDR, variable frame rate và audio route ảnh hưởng compatibility như thế nào?
29. Vì sao emulator/Simulator không đủ để kết luận thermal, microphone route và codec hardware?
30. Một test race bằng fake adapter có thể khẳng định gì và không khẳng định gì về OS thật?
31. Nếu ảnh có EXIF GPS nhưng người dùng không muốn gắn vị trí, cần xử lý metadata theo nguyên tắc nào?
32. Vì sao việc xóa attachment trong DB không chứng minh file đã bị xóa khỏi thumbnail cache/CDN/backup?
33. Khi một thiết bị không có camera trước, test nên FAIL hay N/A đối với chức năng front-camera-only? Điều kiện nào cần ghi rõ?
34. Vì sao WorkManager success hoặc iOS background transfer callback không tự đồng nghĩa note đã được backend ACK?
35. Trong báo cáo release, nên phân biệt PASS/FAIL/BLOCKED/N/A như thế nào để không che phần thiếu thiết bị?

## 28. Checklist bàn giao trước phát hành

- [ ] Có ma trận thiết bị theo OS, camera HAL/OEM, codec, audio route, storage/RAM và lifecycle; ghi model/build cụ thể.
- [ ] Có core note editor/fallback khi camera/microphone unavailable hoặc user từ chối.
- [ ] Chọn camera facing, format, quality, fps theo capability, không hardcode cho mọi máy.
- [ ] Có state machine phân biệt PREPARING/RECORDING/INTERRUPTED/FINALIZING/READY/INVALID.
- [ ] Stop/cancel/deadline và callback đều kiểm tra session ID/account/generation, không double finalize.
- [ ] Không báo Saved ngay sau Stop; file chỉ READY sau platform result và integrity validation.
- [ ] File photo/video/audio được kiểm MIME/container, tracks, duration, dimensions/orientation và decode/playback phù hợp.
- [ ] Video silent khi mic denied được ghi nhận đúng, không báo có tiếng giả.
- [ ] Clip bị gián đoạn không được tuyên bố là clip 30 giây hoàn chỉnh.
- [ ] Không tự resume camera/mic/playback trái intent sau cuộc gọi hoặc foreground return.
- [ ] Android CameraX/Media3/MediaStore/Photo Picker được kiểm thử trên OEM/OS mục tiêu.
- [ ] iOS AVCaptureSession/AVAudioSession/AVPlayer/PhotosPicker được kiểm thử trên iPhone/iPad mục tiêu.
- [ ] Audio route becoming noisy, headphone/Bluetooth disconnect được xử lý theo privacy policy.
- [ ] Đã thử rotation trong preview/recording, screen lock, background, process death.
- [ ] Đã thử low storage, file partial, codec unsupported, HEIC/HEVC/HDR/VFR khi thuộc phạm vi hỗ trợ.
- [ ] File import từ content URI/security-scoped URL được copy/validate bền vững khi user được hứa lưu.
- [ ] Không decode/upload toàn video vào RAM; memory/thermal/latency có số liệu trên thiết bị thật.
- [ ] Có journal/recovery cho khoảng cách file move/DB commit và output incomplete.
- [ ] File READY pending được giữ qua mất mạng và restart; upload dùng ID ổn định/idempotency.
- [ ] Timeout sau backend commit có lối reconciliation, không tạo attachment trùng.
- [ ] Backend authorization/account isolation/retention/delete được kiểm chứng.
- [ ] Không rò ảnh/audio/EXIF GPS/token/signed URL trong telemetry, logs và test artifacts.
- [ ] UI có label, trạng thái và controls Play/Pause/Stop cho TalkBack/VoiceOver/Dynamic Type.
- [ ] Unit/integration/device test được phân biệt; simulator không dùng làm bằng chứng camera/thermal thật.
- [ ] 80 ca CMI-01..CMI-80 có trạng thái theo phạm vi chạy; BLOCKED/N/A có lý do.
- [ ] Đã đối chiếu file output/receipt thật với requested setting, không nhầm giả định bitrate hay duration là actual.

**Kết luận:** kiểm thử camera và media trên nhiều thiết bị không dừng ở nút Quay hoặc Play hoạt động. Một sản phẩm đáng tin cần **khả năng phát hiện capability, state machine chịu gián đoạn, kiểm tra file sau finalize, xử lý audio route và permissions đúng ý định, lưu trữ có journal, upload có idempotency và tôn trọng quyền riêng tư**. Với fixture 30 giây, bitrate giả định cho payload khoảng **22,98 MB**, nhưng file thực còn phụ thuộc codec và thiết bị; cuộc gọi ở giây 12 không được tạo một “video 30 giây thành công” giả. Hãy chứng minh bằng **test trên máy thật và bằng chứng cụ thể** rằng người dùng không mất ghi chú, không rò media, không bị tự bật microphone/camera và không xuất hiện attachment trùng sau lỗi mạng hay tiến trình.








