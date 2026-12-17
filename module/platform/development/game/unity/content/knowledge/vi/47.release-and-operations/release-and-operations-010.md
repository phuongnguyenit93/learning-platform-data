# Đánh giá dữ liệu sau phát hành để ưu tiên cải tiến

Sau khi phát hành một game Unity, nhóm có thể nhận cùng lúc nhiều tín hiệu: **người chơi thoát ở màn hướng dẫn**, **một nhóm máy Android có frame time tăng**, **một số phiên bị crash**, **người chơi phàn nàn nút điều khiển quá nhỏ** và **một hiệu ứng đẹp nhưng tốn GPU**. Nếu chỉ chọn việc có nhiều lượt bình luận nhất hoặc chỉ nhìn một con số “DAU đang tăng”, nhóm dễ tối ưu sai chỗ. Cần một quy trình biến **dữ liệu có nguồn, mẫu số và bối cảnh rõ** thành quyết định phát hành: **sửa điều gì trước, thử giả thuyết nào, đo lại bằng cách nào và khi nào phải dừng rollout**.

Bài thuộc chương **Phát hành và vận hành** của module **GAME_UNITY**, gắn với game Unity có scene, GameObject/prefab, C#/`MonoBehaviour`, vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích. Ta sẽ thiết kế đo lường sau phát hành, phân biệt lỗi kỹ thuật với vấn đề trải nghiệm, đọc retention/funnel/performance theo nhóm thiết bị, dùng thông tin từ Player logs/crash reports và tổ chức backlog cải tiến dựa trên **mức độ ảnh hưởng, độ tin cậy, công sức và rủi ro**. Bài có ví dụ C# thu thập sự kiện bằng adapter, phép tính unit test được và tình huống thực hành có đáp án.

**Phạm vi:** đây là quy trình học tập về telemetry và quyết định vận hành, không phải lời khẳng định một SDK analytics tự thu thập được mọi dữ liệu hoặc quy định riêng tư giống nhau ở mọi khu vực. Mọi con số/ngưỡng trong bài thực hành đều là **giả định do nhóm đặt**. Với SDK, dashboard, Play Console/App Store Connect hay crash service đang dùng, phải kiểm tra **đúng phiên bản, quyền truy cập và dữ liệu thực tế**.

## 1. Chuỗi quyết định sau phát hành

Đừng bắt đầu bằng danh sách biểu đồ. Bắt đầu bằng câu hỏi mà nhóm muốn trả lời:

- Bản phát hành mới có **làm người chơi mất tiến trình, không vào game hoặc crash** không?
- Ở **thiết bị và cấu hình nào** người chơi không đạt frame time/memory budget?
- Người chơi có **vào được phần cốt lõi** của gameplay không, hay rời đi ở onboarding?
- Những người đã qua onboarding có **quay lại** và hoàn thành mục tiêu trải nghiệm không?
- Sửa một lỗi có làm tăng crash, thời gian tải hoặc giảm khả năng tiếp cận ở nhóm khác không?

Một vòng quyết định có thể lặp:

```text
Release v42 (build ID, rollout cohort)
   │
   ▼
Đo telemetry + crash/ANR + Profiler + hỗ trợ người chơi
   │ ghi nhận coverage, consent, build, device, thời gian
   ▼
Kiểm chất lượng dữ liệu và mẫu số
   │ dedupe, thiếu event, lệch mẫu, thời gian quan sát
   ▼
Phân nhóm và tìm điểm bất thường
   │ OS/device/quality/network/scene/version/cohort
   ▼
Giả thuyết có thể kiểm chứng
   │ log → tái hiện → profile → xác nhận tầng gây lỗi
   ▼
Xếp ưu tiên theo mức độ nghiêm trọng và ảnh hưởng
   │ safety/data loss/crash gate trước RICE
   ▼
Hotfix / thí nghiệm / tối ưu / cải thiện UX
   │
   ▼
Canary/staged rollout + guardrail + hậu kiểm
   └──────────────────► Cập nhật dữ liệu và backlog
```

**Một số đo không phải nguyên nhân.** P95 frame time tăng sau 20 phút **không đủ** kết luận quá nhiệt; retention giảm cùng thời gian nâng package **không đủ** kết luận package gây ra; nhiều ticket hỗ trợ về một lỗi **không chứng minh** tỷ lệ gặp lỗi nếu người chơi ở khu vực/thiết bị khác không gửi ticket.

### 1.1. Ba tầng bằng chứng

| Tầng | Nguồn | Vai trò | Giới hạn |
| --- | --- | --- | --- |
| **Telemetry tổng hợp** | Sự kiện gameplay, phiên, funnel, KPI, feature flag | Phát hiện độ lớn/phân bố vấn đề | Có thể thiếu/méo do consent, offline, sampling |
| **Chẩn đoán kỹ thuật** | Crash stack, ANR, Player logs, Unity Profiler, Memory Profiler, Frame Debugger, device tools | Tìm đường lỗi CPU/GPU/memory/network | Mẫu chẩn đoán có thể nhỏ và không đại diện |
| **Dữ liệu định tính** | Báo lỗi, đánh giá, phỏng vấn, usability test, accessibility feedback | Hiểu hoàn cảnh và mức độ gây khó chịu | Có thiên lệch tự chọn; không tự suy tỷ lệ toàn bộ dân số |

Khi một người chơi báo “tôi mất 20 pha lê”, đó là **tín hiệu có mức nghiêm trọng cao** cần xác minh ngay dù số lượng báo cáo ít. Đừng yêu cầu đủ cỡ mẫu A/B trước khi xử lý nghi vấn mất dữ liệu hoặc bảo mật.

## 2. Chuẩn bị sơ đồ sự kiện trước khi phân tích

Không có một định nghĩa event thống nhất, hai dashboard có thể đưa ra hai kết luận khác nhau từ cùng bản phát hành. Ví dụ “số lần hoàn thành màn” có thể đếm **mọi lần replay**, trong khi retention cần đếm **người chơi duy nhất** của cohort.

### 2.1. Một event envelope tối thiểu

| Field | Ý nghĩa | Quy tắc |
| --- | --- | --- |
| `event_id` | Mã duy nhất của một event | Dùng để chống nhân đôi khi gửi lại sau mất mạng |
| `event_name` | Tên hành động đã định nghĩa | Dùng một danh sách enum/catalog, không tạo tên động vô hạn |
| `event_time_utc` | Thời điểm phát sinh theo UTC | Tách khỏi thời điểm backend nhận, chấp nhận độ lệch clock |
| `received_time_utc` | Thời điểm hệ thống nhận | Dùng kiểm trễ ingest; không thay mù thời điểm chơi |
| `build_id` / `app_version` | Phiên bản gameplay/asset/SDK | Bắt buộc để phân biệt release cohort |
| `platform`, `os_version`, `device_tier` | Ngữ cảnh máy | Chỉ mức chi tiết cần thiết, tránh fingerprinting |
| `session_id` | Định danh một phiên gameplay | Dedupe phiên; không coi là user ID vĩnh viễn |
| `pseudonymous_user_id` (nếu hợp lệ) | Liên kết hoạt động theo chính sách privacy | Chỉ thu thập khi có cơ sở hợp lệ, kiểm quyền truy cập/lưu trữ |
| `scene_id` / `level_id` / `experiment_variant` | Bối cảnh trong game | Dùng ID ổn định, không log tên tài khoản/chat |
| `schema_version` | Version hợp đồng event | Giúp backend xử lý bản client cũ/mới |

Ví dụ danh sách event cho game:

```text
app_session_started
first_playable_ready
level_started
level_completed
level_failed
save_write_succeeded
save_write_failed          [mã lỗi không nhạy cảm]
optional_tutorial_skipped
reduce_motion_changed
app_backgrounded

Crash/ANR:
  thu thập bằng crash reporting/device service thích hợp,
  không phụ thuộc việc app tự gửi event khi sắp crash.
```

**Không dùng `app_session_ended` làm nguồn duy nhất của mẫu số phiên:** khi tiến trình bị kill/crash, thiết bị hết pin, OS giết ứng dụng hoặc mất mạng, event kết thúc **có thể không bao giờ đến**. Tạo sessionization có quy tắc: start event, khoảng không hoạt động, timeout và điều chỉnh dữ liệu đến muộn; báo cáo riêng phiên đã đóng chắc chắn và phiên suy luận kết thúc.

### 2.2. Mẫu số và đơn vị phải được ghi cùng số đo

| Câu hỏi | Tử số | Mẫu số đúng |
| --- | --- | --- |
| Crash-free sessions | Phiên **không** xảy ra crash theo nguồn crash đáng tin | Tổng phiên có thể quan sát trong cùng thời gian/build/nhóm |
| Crash-free users | Người **không** có crash | Người duy nhất đủ điều kiện theo cùng nguồn và cửa sổ |
| D1 retention | Người của **cohort cài/hoạt động D0** quay lại vào ngày D1 theo định nghĩa | Tổng người D0 **đã đủ thời gian quan sát D1** |
| Tutorial completion | Người duy nhất hoàn thành tutorial (hoặc attempts, nếu định nghĩa theo attempt) | Người duy nhất đã **bắt đầu** tutorial trong cùng cohort |
| Funnel conversion | Người đã đi qua bước B | Người đủ điều kiện đã đến bước A, không dùng tất cả DAU |
| P95 frame time | Phân vị của **các frame times được lấy mẫu** | Các frame hợp lệ trong scene/cửa sổ/thiết bị định nghĩa |
| Peak memory | Đỉnh của loại memory đã chọn trong một lần chạy | Một lượt đo có trace và đơn vị, không chia thành “tỷ lệ người” |

**Không so crash-free sessions với crash-free users** như cùng một KPI. Một người chơi có thể tạo nhiều phiên; một người gặp crash nhiều lần làm tỷ lệ sessions xấu, nhưng chỉ là **một** user bị ảnh hưởng. Ngược lại, một crash trong lần đầu chơi có thể rất nghiêm trọng dù tổng sessions lớn.

### 2.3. Quy tắc chất lượng dữ liệu

Trước khi đưa số vào backlog:

1. **Event version:** event cũ và mới có đổi tên/ý nghĩa không? Nếu đổi, dashboard phải phân biệt hoặc migrate schema.
2. **Dedupe:** retry upload không được nhân đôi `level_completed` hoặc `purchase_verified`; backend dùng `event_id` và ràng buộc phù hợp.
3. **Late events:** offline client có thể upload sự kiện của hôm trước sau reconnect; định nghĩa cửa sổ khóa số liệu và chính sách dữ liệu đến muộn.
4. **Coverage:** bao nhiêu phần trăm player/session có telemetry hợp lệ? Có nhóm thiết bị OS cũ gửi lỗi nhiều hơn nên **bị biến mất khỏi số liệu** không?
5. **Consent:** một số người không cấp quyền phân tích tùy mục đích; dashboard cần ghi đó là nhóm được quan sát, **không tự tuyên bố đại diện mọi người chơi**.
6. **Bot/test traffic:** build QA, sandbox, automated tests và client giả lập phải tách khỏi dữ liệu production.
7. **Sampling:** nếu chỉ thu 1/10 frame, báo rõ cách lấy mẫu; nếu chỉ có mạng mạnh mới gửi log, P95 có thể bị lệch.
8. **Cardinality:** không dùng raw error text, URL chứa token, tên object sinh động hoặc từng tọa độ player làm label dashboard không giới hạn.
9. **Trật tự:** event xảy ra lúc 10:00 nhưng đến server lúc 10:30; đừng sắp theo ingest order rồi kết luận level completed trước started.
10. **Quyền riêng tư:** thời hạn lưu, cơ sở xử lý dữ liệu, quyền xóa/được biết và quyền truy cập nội bộ phải được xác định theo chính sách và quy định áp dụng.

**Thiếu dữ liệu là một trạng thái riêng.** Không mặc định null crash count là zero crash; nếu SDK crash reporting hỏng ở Android đời cũ, nhóm đó có thể trông “ổn” nhất trên dashboard dù là nhóm chịu lỗi nặng.

## 3. Nhóm KPI vận hành cần quan sát

### 3.1. Độ ổn định và độ tin cậy

**Crash-free sessions** trong một cửa sổ cụ thể:

```text
Crash-free sessions (%) =
   (Tổng phiên quan sát - số phiên có ít nhất một crash)
   / Tổng phiên quan sát × 100
```

Nếu có `20.000` phiên, `180` phiên có ít nhất một crash thì: `(20.000 - 180) / 20.000 × 100 = 99,1%`. Không dùng số **crash events** nếu một session có thể phát nhiều reports và vô tình trừ hai lần. Nếu không có định danh session đáng tin, phải ghi hạn chế thay vì giả số chính xác.

Ngoài crash, cần theo dõi theo nền tảng:

- **ANR / app not responding** trên Android theo định nghĩa của nguồn đo; một số trường hợp không tạo crash stack.
- **Freeze/hang, failed initialization**, thời gian tới menu/first playable và lỗi scene load.
- **Failed save / failed cloud sync**: tỷ lệ lỗi, mức nghiêm trọng (mất dữ liệu thật hay lỗi có thể retry), thời điểm.
- **Network failure**: kết nối thất bại, reconnect thành công, time-to-rejoin, timeout và disconnect reason; đừng gộp retry người dùng hủy với lỗi server.
- **Lỗi theo build/package**: chỉ xuất hiện sau hotfix hay đã có từ baseline? Xem thay đổi trong thành phần client/server.
- **Tỷ lệ rollback/hotfix**: khả năng phản ứng; không dùng số lượt hotfix nhiều làm thước đo chất lượng tích cực.

**Gate mức nghiêm trọng:** mất save, lỗi thanh toán, lộ dữ liệu, crash ngăn khởi động hoặc mất kết nối hàng loạt có thể phải **chặn rollout ngay**, dù tổng retention chưa giảm đủ để rõ ý nghĩa thống kê.

### 3.2. Hiệu năng: P95 frame time, memory, nhiệt và tải scene

Trong Unity, có thể dùng **Unity Profiler, Profile Analyzer, Memory Profiler, Frame Timing Manager, ProfilerRecorder** và công cụ hệ điều hành phù hợp để xác nhận. Một SDK analytics không tự chứng minh lỗi ở GPU chỉ vì thấy FPS thấp.

| Metric | Đơn vị và cách đọc | Điều cần tránh |
| --- | --- | --- |
| **Frame time P50/P95/P99** | ms theo frame, trong scene và thời điểm xác định | Dùng FPS trung bình che stutter |
| **CPU main thread / render thread** | ms hoặc marker trong Profiler | Kết luận GPU bottleneck khi CPU đã quá ngân sách |
| **GPU frame timing** | ms trên thiết bị hỗ trợ phép đo | So GPU ms từ Editor và điện thoại như tương đương |
| **Managed GC allocation / spikes** | bytes/frame, GC pause | Chỉ nhìn tổng RAM mà bỏ lỡ allocation hotspot |
| **Peak process/memory** | MB hoặc MiB, nguồn định nghĩa rõ | So peak native/total/resident với managed heap |
| **Cold start / scene load** | ms/s, định nghĩa điểm bắt đầu/kết thúc | Nhầm warm cache và cold install |
| **Thermal/throttling state** | Trạng thái OS/device report khi có | Đổ lỗi cho nhiệt chỉ vì P95 tăng sau 20 phút |

Một game nhắm **30 FPS** có ngân sách trung bình gần `1000 / 30 = 33,33 ms/frame`; **60 FPS** gần `16,67 ms/frame`. P95 `46 ms` cho thấy một phần đáng kể frame chậm hơn mốc 33,3 ms trong cửa sổ đo, nhưng **không trực tiếp suy ra FPS trung bình, nhiệt độ hay số frame dropped**. Cần xem phân bố/frame pacing, CPU/GPU và điều kiện thiết bị.

**Đo theo tình huống thật:** loading, combat đông địch, inventory mở, chuyển scene, gameplay liên tục 20 phút, background–resume. Phân nhóm **model hoặc device tier, OS, graphics API, quality preset, render scale, resolution** và nguồn tải asset. Hai điện thoại cùng Android có thể khác CPU/GPU, RAM và refresh rate; số trung bình của cả Android ít hữu ích để chọn tối ưu.

### 3.3. Trải nghiệm gameplay, onboarding và giữ chân

Định nghĩa rõ **cohort D0**, ví dụ người lần đầu khởi chạy trong ngày UTC đã chọn; **D1** là có hoạt động trong ngày kế tiếp theo định nghĩa dự án. Có dashboard khác dùng cửa sổ 24–48 giờ sau install; **không so hai kiểu D1 như cùng số đo**. Chỉ tính khi cohort **đã đủ ngày quan sát**.

Các metric:

- **Tutorial start/completion:** người được đưa vào/hoàn thành hướng dẫn; phân biệt skip hợp lệ với quit.
- **Time to first meaningful action:** thời gian từ first playable đến hành động đầu tiên có ý nghĩa, không tính thời gian tải nếu metric muốn đo UX gameplay.
- **Level completion/drop-off:** nơi người chơi bỏ cuộc, tần suất retry, lý do fail, input scheme.
- **D1/D7 retention:** người quay lại trong cửa sổ cố định; cần phân nhóm build, device, acquisition cohort và region một cách phù hợp với privacy.
- **Session length:** median/percentile phù hợp; tránh coi phiên ngắn là xấu nếu game thiết kế màn ngắn.
- **Accessibility usage:** tỷ lệ bật giảm chuyển động/phụ đề, lỗi focus, không vào được nút bằng gamepad; **không dùng tùy chọn hỗ trợ làm lý do phân biệt đối xử**.
- **Satisfaction/feedback:** khảo sát với quyền lựa chọn và thời điểm hợp lý, ticket hỗ trợ, accessibility report; có thể là bằng chứng quan trọng khi telemetry không thể đo trực tiếp.

**Đừng dùng doanh thu hoặc số lượt mua làm “đích tối ưu duy nhất”.** Nếu sản phẩm có IAP/ads, cần cân nhắc trải nghiệm, quyền riêng tư, công bằng gameplay, retention và tác động tới người dễ bị ảnh hưởng; không thao túng người chơi hay phá nhịp trận để đẩy một metric.

## 4. Phân nhóm dữ liệu để tránh kết luận từ trung bình

Một tỷ lệ tổng thể có thể che nhóm bị ảnh hưởng nghiêm trọng. Đây là ví dụ về **aggregation bias**; khi cơ cấu người chơi thay đổi giữa hai release, số toàn hệ thống có thể tăng dù từng thiết bị đều không cải thiện.

### 4.1. Những chiều phân nhóm thực tế

| Chiều | Câu hỏi có thể trả lời |
| --- | --- |
| `build_id`/feature flag | Có regression chỉ ở build 42? |
| Android low/high, iOS, desktop | Bản tối ưu có làm máy thấp chậm hơn? |
| OS/graphics API/quality | Crash gắn với API đồ họa hoặc preset nào? |
| Region/network type | Thời gian kết nối và độ trễ có khác theo khu vực/đường truyền? |
| Scene/gameplay phase | Stutter chủ yếu ở boss, menu, loading hay tutorial? |
| Fresh install/upgrade | Lỗi save migration chỉ xuất hiện khi nâng cấp? |
| New/returning users | Onboarding ảnh hưởng người mới hay người đã quen? |
| Input touch/keyboard/gamepad | UI hoặc action map gây drop-off trên thiết bị nào? |

**Không tạo hàng trăm lát cắt rồi chỉ đăng lát xấu nhất mà không ghi đã thử bao nhiêu lát.** Dữ liệu ít trong mỗi ô tạo nhiễu cao; việc tìm bất thường nên có **mẫu số, độ tin cậy, kiểm chứng hồi quy** và giới hạn truy cập đối với nhóm quá nhỏ để bảo vệ riêng tư.

### 4.2. Ví dụ vì sao phải biết cơ cấu mẫu

Giả sử release A có `80%` phiên trên máy mạnh và release B chỉ `40%`. Dù chất lượng trên **từng** loại máy không đổi, P95 tổng và tỷ lệ crash toàn bộ có thể khác do tỉ lệ thiết bị. Khi so A/B:
- Phân nhóm cùng device tier/OS/quality và **cùng cảnh/cửa sổ đo**.
- Xem quy mô mẫu của từng nhóm.
- Nếu cần số chuẩn hóa theo cơ cấu, mô tả **trọng số chuẩn** (ví dụ cơ cấu của baseline) rõ ràng.
- Không dùng số tổng hợp thay cho điều kiện gate tối thiểu của nhóm thiết bị được cam kết hỗ trợ.

Với p95, **không lấy trung bình có trọng số của các P95 theo nhóm rồi gọi đó là P95 chung**. Phân vị của dữ liệu gộp phải tính từ phân bố frame samples đã gộp theo cùng định nghĩa, hoặc giữ P95 từng nhóm. Phân vị không có tính cộng tuyến như tổng/số đếm.

## 5. Phễu onboarding và số lượng người dùng duy nhất

Một funnel chỉ có ý nghĩa khi các bước được liên kết ở đúng thực thể và thời điểm. Ví dụ:

```text
7.000 người D0 (đủ điều kiện quan sát)
  ├─ 6.200 người bắt đầu tutorial       88,6% D0
  └─ 4.000 người hoàn thành tutorial     64,5% người đã bắt đầu

Không hoàn thành sau khi bắt đầu: 2.200 người (35,5%).
Không bắt đầu tutorial: 800 người (11,4%).
```

Nếu người chơi thử tutorial ba lần, đừng đếm họ thành ba **unique users** ở bước start; nếu muốn phân tích attempt success thì làm một funnel **theo attempt** khác. Một số người chủ động skip tutorial hợp lệ cần sự kiện `tutorial_skipped` và phân tích riêng, không tự gọi mọi skip là bỏ cuộc.

### 5.1. Định nghĩa một funnel có thể review

1. Chọn **đối tượng đếm**: người chơi, session hay attempt.
2. Chọn **điểm bắt đầu** và **thời hạn để hoàn thành**; không đếm finish sau ba tháng vào cùng funnel D0 nếu mục tiêu là onboarding ngày đầu.
3. Chọn cách xử lý **event đến muộn**, replay scene, crash trước step 2, người bỏ qua tutorial.
4. Dedupe theo `event_id` và thực thể; không để retry upload thành ra hai người chơi.
5. Phân đoạn build và thiết bị; so chênh tỉ lệ **theo cùng mẫu số**.
6. Trước khi kết luận, xem session replay/feedback theo chính sách privacy, kiểm UI/input/accessibility và tự chơi lại trên thiết bị.

**Chỉ số drop-off chỉ dẫn nơi nên điều tra**, không tự chứng minh tutorial “quá khó”. Người chơi có thể bị crash khi load scene, audio bắt đầu sai, một nút bị che trên màn hình nhỏ hoặc đơn giản là không muốn xem hướng dẫn.

## 6. Thu thập dữ liệu trong Unity mà không rải SDK khắp gameplay

Một hệ thống analytics thực tế cần chịu được **scene load/unload**, **app pause/resume**, network failure và việc người chơi thay đổi lựa chọn riêng tư. Mục tiêu của code ví dụ là giới thiệu **contract và ownership**, không thay thế SDK analytics, crash reporter hoặc hệ thống bảo mật.

### 6.1. Kiến trúc gợi ý

```text
Gameplay / MonoBehaviour / UI
       │ event tên cố định và payload tối thiểu
       ▼
ReleaseTelemetryBridge (một owner xuyên scene)
       │ kiểm consent, schema, event ID, build ID
       ▼
IReleaseEventSink
       ├─ Debug/no-op sink khi test
       └─ Adapter SDK / bounded durable queue / ingestion API
               │ retry, backoff, dedupe ở backend
               ▼
         Analytics storage / aggregates
               │
       release dashboard + incident alerts
```

Không đưa raw player chat, email, auth token, purchase receipt, IP hoặc tọa độ theo thời gian vào event payload tùy tiện. **Một ID được hash vẫn có thể là dữ liệu có thể liên kết đến cá nhân** tùy cơ chế và ngữ cảnh; hãy đánh giá quyền riêng tư thay vì mặc định “hash là ẩn danh”.

**Crash reporting là luồng khác:** nếu tiến trình crash, code trong `OnDestroy` hoặc `OnApplicationQuit` không chắc chạy. Sử dụng crash/OS reporting phù hợp theo chính sách và kết hợp với session data ở backend bằng định nghĩa rõ.

### 6.2. Contract C# với sự kiện có cấu trúc

Tạo `ReleaseTelemetryContracts.cs` trong runtime assembly:

```csharp
using System;

public enum ReleaseEventType
{
    SessionStarted,
    LevelStarted,
    LevelCompleted,
    TutorialSkipped,
    AppBackgrounded
}

[Serializable]
public sealed class ReleaseEventEnvelope
{
    public int SchemaVersion;
    public string EventId;
    public string EventName;
    public long EventTimeUtcMillis;
    public string BuildId;
    public string Platform;
    public string SessionId;
    public string SceneId;
    public int LevelId;
}

public interface IReleaseEventSink
{
    // Adapter quyết định hàng đợi, retry và gửi mạng.
    // Không giả định request HTTP hoàn tất trong một frame.
    void Enqueue(ReleaseEventEnvelope message);
}
```

`ReleaseEventEnvelope` giữ trường ổn định và payload số đơn giản; một game thật có thể định nghĩa **nhiều event schemas rõ** thay vì một struct chứa hàng loạt trường tùy chọn. Mỗi event cần version và contract về đơn vị, không tự thay ý nghĩa `LevelId` từ ID nội bộ sang thứ tự màn hiển thị mà không nâng schema.

### 6.3. MonoBehaviour bridge với vòng đời rõ

Tạo `ReleaseTelemetryBridge.cs` trên root `GameServices` trong scene bootstrap. Giao diện `Configure` được gọi từ privacy/bootstrap service của game khi đã có sự lựa chọn hoặc cơ sở xử lý dữ liệu phù hợp; ví dụ **mặc định không gửi analytics** cho tới khi được cấu hình cho phép.

```csharp
using System;
using UnityEngine;
using UnityEngine.SceneManagement;

public sealed class ReleaseTelemetryBridge : MonoBehaviour
{
    private static ReleaseTelemetryBridge instance;

    private IReleaseEventSink sink;
    private bool analyticsAllowed;
    private bool sessionStartSent;
    private string sessionId;
    private string buildId;

    private void Awake()
    {
        if (instance != null && instance != this)
        {
            Destroy(gameObject);
            return;
        }

        instance = this;
        sessionId = Guid.NewGuid().ToString("N");
        buildId = Application.version; // Production: inject build ID.
        DontDestroyOnLoad(gameObject);
    }

    public void Configure(
        IReleaseEventSink eventSink, bool allowAnalytics,
        string currentBuildId)
    {
        sink = eventSink;
        analyticsAllowed = allowAnalytics && eventSink != null;

        if (!string.IsNullOrWhiteSpace(currentBuildId))
            buildId = currentBuildId;

        if (analyticsAllowed && !sessionStartSent)
        {
            Track(ReleaseEventType.SessionStarted, 0);
            sessionStartSent = true;
        }

        if (!analyticsAllowed)
        {
            // Production: yêu cầu adapter xóa hàng đợi analytics
            // nếu người chơi thu hồi consent theo chính sách.
            // Không chỉ đổi cờ rồi giữ queue cũ.
        }
    }

    public void RecordLevelStarted(int levelId)
    {
        if (levelId >= 0)
            Track(ReleaseEventType.LevelStarted, levelId);
    }

    public void RecordLevelCompleted(int levelId)
    {
        if (levelId >= 0)
            Track(ReleaseEventType.LevelCompleted, levelId);
    }

    public void RecordTutorialSkipped()
    {
        Track(ReleaseEventType.TutorialSkipped, 0);
    }

    private void OnApplicationPause(bool paused)
    {
        if (paused)
            Track(ReleaseEventType.AppBackgrounded, 0);
    }

    private void Track(ReleaseEventType type, int levelId)
    {
        if (!analyticsAllowed || sink == null ||
            instance != this)
            return;

        var message = new ReleaseEventEnvelope
        {
            SchemaVersion = 1,
            EventId = Guid.NewGuid().ToString("N"),
            EventName = type.ToString(),
            EventTimeUtcMillis =
                DateTimeOffset.UtcNow.ToUnixTimeMilliseconds(),
            BuildId = buildId,
            Platform = Application.platform.ToString(),
            SessionId = sessionId,
            SceneId = SceneManager.GetActiveScene().name,
            LevelId = levelId
        };

        sink.Enqueue(message);
    }

    private void OnDestroy()
    {
        if (instance == this)
            instance = null;
    }
}
```

**Đọc code đúng phạm vi:**

- `IReleaseEventSink` là **adapter do dự án triển khai**, không phải API Unity tự gửi dữ liệu. Nó cần hàng đợi có giới hạn, retry/backoff, kiểm kết nối và quyền riêng tư. Không dùng `Debug.Log` để giả làm backend sản xuất.
- `Guid.NewGuid()` tạo **ID event/session** mới, phục vụ dedupe/retry; không phải user identity hay chứng minh người này có quyền mua/vật phẩm.
- `Application.version` là version hiển thị; pipeline thật nên **inject build ID duy nhất** (ví dụ revision+variant) để phân biệt hai bản cùng marketing version. Không gửi raw commit secret hoặc thông tin nhạy cảm.
- Nếu `Configure` được gọi sau khi người chơi đã hoàn thành tutorial, dữ liệu trước đó **không được backfill tự động** bởi mẫu này; analytics coverage phải ghi rõ. Không lén lưu sự kiện analytics trước khi người chơi cho phép theo chính sách áp dụng.
- `sessionStartSent` là trạng thái của một instance. Nếu người chơi revoke/regrant trong cùng phiên, nó không tự mở một user session mới; chính sách định nghĩa session phải được quyết định ở tầng ingestion.
- `DontDestroyOnLoad` chỉ giữ một root trong một tiến trình; khi scene bootstrap được nạp lại phải tránh prefab manager thứ hai. Gameplay không giữ tham chiếu đến UI đã Destroy trong sink.
- `OnApplicationPause` có thể không đến đúng lúc trên mọi nền tảng; không phụ thuộc nó làm event duy nhất cho crash, session end hoặc time spent.
- `SceneManager.GetActiveScene().name` là ngữ cảnh, không bảo đảm level ID ổn định khi đổi tên scene; event production nên dùng ID gameplay riêng cho funnel.
- Nếu adapter phát callback về Unity từ thread nền, dispatch phù hợp trước khi dùng UnityEngine APIs. `Track` trong ví dụ được gọi từ main thread.
- Khi analytics không được phép, các **sự kiện optional** không được gửi; với telemetry cần thiết cho bảo mật/ổn định, phải thiết kế một luồng riêng có **cơ sở xử lý hợp lệ** và thông báo minh bạch, không dùng cờ optional này để suy toàn bộ nghĩa vụ pháp lý.

### 6.4. Những gì không nên đo bằng Track mỗi frame

**Không gọi `Track` trong `Update()` cho mỗi frame** chỉ để biết FPS. Điều đó tạo hàng trăm event/giây, làm tăng GC/network usage và có thể tự gây giật hình – đúng thứ bạn đang cố đo. Thay vào đó:

- Thu frame times theo **một cửa sổ hữu hạn** ở runtime/Profiler.
- Tính phân phối hoặc summary từ mẫu có mô tả sampling và scene.
- Gửi **một sample/window**, không gửi từng frame khi không có nhu cầu chẩn đoán đặc biệt và quyền riêng tư phù hợp.
- Khi có spike, lấy Profiler capture/test case riêng trên thiết bị đại diện.
- Không nhập P95 do Editor Game View báo vào dashboard như số đo mobile release.

## 7. Phép tính KPI thuần C# và unit test

Tách tính metric khỏi MonoBehaviour để CI/test không cần khởi tạo Unity scene. Dùng một công thức thống nhất cho tử số/mẫu số và chặn dữ liệu không hợp lệ.

### 7.1. ReleaseMetrics.cs

```csharp
using System;

public static class ReleaseMetrics
{
    public static double CrashFreeSessionsPercent(
        long totalSessions, long sessionsWithCrash)
    {
        ValidateCounts(totalSessions, sessionsWithCrash);

        return 100.0 *
            (totalSessions - sessionsWithCrash) /
            totalSessions;
    }

    public static double RetentionPercent(
        long eligibleCohort, long returnedUsers)
    {
        ValidateCounts(eligibleCohort, returnedUsers);
        return 100.0 * returnedUsers / eligibleCohort;
    }

    public static double FunnelStepPercent(
        long stepStartUsers, long stepCompletedUsers)
    {
        ValidateCounts(stepStartUsers, stepCompletedUsers);
        return 100.0 * stepCompletedUsers / stepStartUsers;
    }

    public static double RiceScore(
        double reach, double impact,
        double confidence, double effortPersonWeeks)
    {
        if (double.IsNaN(reach) || double.IsInfinity(reach) ||
            double.IsNaN(impact) || double.IsInfinity(impact) ||
            double.IsNaN(confidence) || double.IsInfinity(confidence) ||
            double.IsNaN(effortPersonWeeks) ||
            double.IsInfinity(effortPersonWeeks) ||
            reach < 0 || impact < 0 ||
            confidence < 0 || confidence > 1 ||
            effortPersonWeeks <= 0)
            throw new ArgumentOutOfRangeException(
                nameof(effortPersonWeeks), "Invalid RICE inputs.");

        return reach * impact * confidence / effortPersonWeeks;
    }

    private static void ValidateCounts(
        long denominator, long numerator)
    {
        if (denominator <= 0 ||
            numerator < 0 || numerator > denominator)
            throw new ArgumentOutOfRangeException(
                nameof(denominator),
                "Counts are missing or inconsistent.");
    }
}
```

**Vì sao ném lỗi ở mẫu số bằng 0?** “0 người đủ điều kiện” không có cùng ý nghĩa với “0% retention” hay “100% crash-free”. Một pipeline thống kê có thể biểu diễn **N/A/no sample** thay vì exception; ví dụ dùng exception trong hàm thuần để phát hiện call sai ở test. Khi xuất dashboard, đừng tạo một điểm 0 gây cảnh báo giả.

RICE là **một cách hỗ trợ xếp hạng tương đối**, không phải mô hình được Unity quy định. `impact` là trọng số do nhóm hiệu chỉnh, `confidence` trong [0,1], `effort` tính bằng person-weeks; các điểm số chỉ so có ích khi nhóm dùng **cùng định nghĩa reach/impact/cửa sổ thời gian**.

### 7.2. NUnit tests

```csharp
using System;
using NUnit.Framework;

public sealed class ReleaseMetricsTests
{
    [Test]
    public void CrashFreeSessions_DedupedBySession()
    {
        double result = ReleaseMetrics
            .CrashFreeSessionsPercent(20000, 180);

        Assert.AreEqual(99.1, result, 0.000001);
    }

    [Test]
    public void D1Retention_UsesEligibleD0Cohort()
    {
        double result = ReleaseMetrics
            .RetentionPercent(7000, 2580);

        Assert.AreEqual(36.857142857, result, 0.00001);
    }

    [Test]
    public void TutorialCompletion_UsesStartedUsers()
    {
        double result = ReleaseMetrics
            .FunnelStepPercent(6200, 4000);

        Assert.AreEqual(64.516129032, result, 0.00001);
    }

    [Test]
    public void MissingDenominatorMustNotLookLikeZero()
    {
        Assert.Throws<ArgumentOutOfRangeException>(() =>
            ReleaseMetrics.RetentionPercent(0, 0));
    }

    [Test]
    public void RiceRejectsZeroEffort()
    {
        Assert.Throws<ArgumentOutOfRangeException>(() =>
            ReleaseMetrics.RiceScore(100, 1, 0.8, 0));
    }
}
```

Unit tests chỉ chứng minh **công thức** với dữ liệu đầu vào. Chúng không chứng minh production event schema, crash reporting coverage, consent, backend dedupe hay việc user thực sự quay lại D1. Cần test analytics instrumentation qua **một hành trình gameplay thật** và đối chiếu dashboard/ingestion với trace kiểm thử.

## 8. Từ dashboard tới ưu tiên: severity gate trước điểm số

Chọn thứ tự bằng **hai tầng**:

**Tầng 1 – điều kiện không thể thương lượng:** data loss, lỗi thanh toán/entitlement, rủi ro bảo mật, crash nghiêm trọng và không thể vào game. Khi có bằng chứng đáng tin, nhóm **dừng/giới hạn rollout** hoặc điều tra khẩn cấp, bất kể RICE.

**Tầng 2 – backlog cải tiến có thể so sánh:** onboarding drop-off, cải thiện VFX, giảm load time, tối ưu dung lượng, accessibility UX. Khi không bị chặn bởi incident gate, dùng độ rộng ảnh hưởng, mức tác động dự kiến, confidence và effort để ưu tiên, nhưng vẫn xem dependency/rủi ro.

### 8.1. Một rubric cho triage

| Thuộc tính | Câu hỏi cần trả lời |
| --- | --- |
| **Severity** | Người chơi mất dữ liệu/không vào game, hay chỉ khó chịu nhẹ? |
| **Reach** | Có bao nhiêu người/phiên/thiết bị **trong cùng cửa sổ** bị ảnh hưởng? |
| **Impact** | Sửa lỗi tác động tới gameplay, retention, trust, accessibility ra sao? |
| **Confidence** | Có reproduction, stack trace và đối chứng hay mới là phỏng đoán? |
| **Effort** | Mất bao nhiêu person-weeks, QA và rủi ro migration? |
| **Urgency** | Bản đang rollout rộng? Store deadline? Có workaround? |
| **Dependency** | Phải sửa crash trước rồi mới đo onboarding được? |
| **Guardrail** | Sửa A có làm xấu frame/memory, save hoặc crash ở nhóm B? |

**Không tự biến tất cả thành một phép cộng số học duy nhất.** Một lỗi xóa save của 10 người chơi có thể phải giải quyết trước cải thiện shader cho 10.000 người. RICE hữu ích để sắp những cải tiến còn lại, không phải giấy phép trì hoãn incident.

### 8.2. Quy trình tạo một ticket cải tiến có thể hành động

Mỗi ticket nên chứa:

```text
ISSUE: Android low-end – p95 Arena vượt frame budget
RELEASE: buildId=v42.android.arm64.release
SIGNAL: p95 48 ms ở nhóm máy thấp; crash-free sessions 98,5%
DENOMINATOR: 16.000 sessions, 240 sessions có crash
BASELINE: v41 theo cùng loại thiết bị (nếu đã thu hợp lệ)
HYPOTHESIS: load/GC/texture/CPU/GPU? Chưa kết luận
REPRO: Arena 20 phút, quality preset/mobile route cố định
EVIDENCE: trace Profiler/OS memory/error code; log không có secrets
NEXT CHECK: CPU/GPU split + memory + nhiệt trạng thái nếu có
OWNER: performance engineer + QA device
GUARDRAIL: không hỏng save, visuals, input và crash rate
DECISION: sửa/canary/dừng rollout dựa theo gate
```

Không ghi `“Fix Android lag”` rồi đóng ticket khi FPS trung bình của một máy tốt hơn. Cần **thiết bị, scene, cửa sổ, mẫu số, giả thuyết và điều kiện xác minh**.

## 9. Ưu tiên có kiểm chứng bằng cohort và A/B test

### 9.1. So trước–sau không tự là quan hệ nhân quả

Một feature mới cùng lúc phát hành với mùa lễ, campaign quảng cáo hoặc thay đổi mix thiết bị có thể làm DAU/retention thay đổi dù feature không phải nguyên nhân. Với thay đổi không khẩn cấp, có thể cân nhắc:

- **Canary/staged rollout:** thả một tỷ lệ nhỏ release mới, so với nhóm đang dùng bản ổn định theo thiết bị/OS phù hợp, xem guardrails.
- **Feature flag + A/B:** chia ngẫu nhiên các đơn vị đủ điều kiện vào control/treatment ổn định; dùng cùng cơ chế logging và cửa sổ quan sát.
- **Counterfactual hợp lý:** hỏi điều gì sẽ xảy ra nếu **không thay đổi**; không lấy số sau release làm tác động tuyệt đối.
- **Pre-register primary metric:** ví dụ tutorial completion trong 24 giờ, guardrails crash-free sessions và p95, điều kiện dừng.
- **Đủ thời gian/size:** không nhìn dashboard mỗi giờ rồi dừng thí nghiệm ngay khi p-value vừa qua ngưỡng mà không có kế hoạch kiểm soát sequential testing.
- **Kiểm sự phân bổ:** sample ratio mismatch, người chơi chuyển giữa variants, bot/test traffic, user quay lại ở device khác.
- **Ethics:** không thực nghiệm buộc người chơi mất dữ liệu, vô hiệu accessibility cần thiết hoặc chịu lỗi bảo mật; incident cần sửa ngay.

Nếu nhóm không có nền tảng thử nghiệm/consent phù hợp, một **rollout nhỏ có theo dõi kỹ** và test QA vẫn hữu ích. Gọi nó là observation, **không đánh tráo thành A/B ngẫu nhiên** khi không có random assignment.

### 9.2. Guardrail thực tế

Ví dụ test cải thiện tutorial nhằm tăng completion **không được** làm:
- crash-free sessions giảm dưới ngưỡng;
- P95 frame time vượt budget trên Android low;
- save migration mất pha lê;
- người dùng dùng gamepad không thể focus nút;
- giảm chuyển động bị bỏ qua hoặc thông tin cảnh báo chỉ còn bằng audio;
- bộ nhớ vượt mức an toàn trên device target.

**Cải thiện KPI chính nhưng vi phạm guardrail thì FAIL.** Khi kết quả đẹp nhưng retention cohort chưa đủ thời gian chín, đánh dấu **inconclusive/pending**, không ép PASS.

## 10. Vận hành release: khi nào rollback, hotfix hoặc tối ưu tiếp?

Không phải mọi vấn đề đều giải quyết bằng một Player update. Tùy lỗi có thể:

| Tình huống | Hành động thường phù hợp | Điều phải kiểm |
| --- | --- | --- |
| Crash startup trên build mới | Dừng staged rollout, chuẩn bị hotfix hoặc quay về hướng ổn định nếu kênh cho phép | Player crash logs, crash-free theo device/build |
| Save migration mất tiến trình | Dừng rollout, bảo toàn backup/account state, sửa migration/data repair | Không overwrite dữ liệu mới khi quay lại |
| Android low P95 vượt ngưỡng | Giảm phạm vi, tìm CPU/GPU/memory root cause, quality fallback/hotfix | Visual QA, input, scene và frame metrics |
| Tutorial completion thấp nhưng game ổn định | Usability test, kiểm focus/caption, cân nhắc A/B cải thiện | Retention và guardrails |
| Multiplayer reconnect giảm | Kiểm session/Relay/NGO logs, timeout, region/server load | Protocol version, matchId và state resync |
| Quy mô server tăng đột biến | Theo dõi capacity, queue time, error budgets, gradual scaling | Không suy “server chậm” chỉ từ số phòng |
| Lỗi chỉ thấy ở UI option nhỏ | Có thể gom vào patch kế tiếp nếu workaround rõ | Severity, số người ảnh hưởng và accessibility |

**Rollback thực tế bị giới hạn bởi store và dữ liệu:** không phải lúc nào người chơi cũng có thể downgrade app qua cửa hàng; nếu client mới đã ghi save format mới hoặc backend đã đổi schema, revert source cũ có thể làm mất dữ liệu. Đôi khi **hotfix tiến lên** với version mới an toàn hơn. Đừng gọi `git revert` là hoàn tất rollback production.

### 10.1. Ngưỡng và thời điểm ra quyết định

Một release playbook có thể đặt:

- **Trước rollout:** baseline, dashboard, health checks, crash/performance/save gates, contacts và artifact có thể tái tạo.
- **Trong rollout:** theo dõi 1 giờ, 24 giờ và cohort D1/D7 **khi đã đủ thời gian**; xác định ai được quyền pause.
- **Khi vi phạm guardrail:** ghi incident, dừng mở rộng, giữ dữ liệu/bằng chứng, giao owner, không tự tăng phạm vi để “kiếm thêm mẫu”.
- **Sau fix:** chạy unit/Play Mode/Player tests, canary lại, so cùng window và device tier; báo cáo sai khác và giới hạn độ tin cậy.
- **Sau ổn định:** review postmortem và cập nhật backlog/monitoring để ngăn lặp.

Thời điểm và số liệu là **chính sách đội tự chọn**, không có một lịch cố định áp dụng cho mọi game. Nếu lỗi nghiêm trọng đã rõ, **không đợi D7** mới hành động.

## 11. Bài thực hành: ưu tiên cải tiến cho bản Unity vừa phát hành

### 11.1. Dữ kiện giả định

Game co-op Unity `SkyHarbor` phát hành **build v42**. Nhóm quan sát **7 ngày**, dùng cùng định nghĩa session và mốc D0/D1; sự kiện từ môi trường QA đã bị loại và đã dedupe. Để đơn giản hóa bài tính, coi các nhóm sau **không chồng nhau** và dữ liệu đủ điều kiện đã được đo theo cùng phạm vi. Trong thực tế, phải kiểm telemetry coverage, consent, sampling và cohort maturity trước khi công bố kết luận cho toàn bộ người chơi.

| Nhóm | Người có telemetry hợp lệ | Phiên có thể quan sát | Phiên ≥1 crash | P95 Arena | Peak memory mẫu |
| --- | ---: | ---: | ---: | ---: | ---: |
| **Android low** | **8.000** | **16.000** | **240** | **48 ms** | **910 MB** |
| **Android high** | **4.000** | **9.000** | **36** | **24 ms** | **680 MB** |
| **iOS** | **3.000** | **7.500** | **15** | **22 ms** | **740 MB** |

Nhóm đặt **guardrail sau release**: crash-free sessions **≥ 99,5%** cho từng nhóm được hỗ trợ; P95 Arena **≤ 33,3 ms**; peak memory **≤ 800 MB** trong phép đo đã định nghĩa. Các đỉnh bộ nhớ ở bảng là **mẫu đo của bài**, không phải phân vị toàn dân số. Nếu từng máy dùng cách đo memory khác nhau thì không được so số này mà không chuẩn hóa.

Đồng thời có các cohort D0 đã đủ thời gian D1:

| Nhóm | Người D0 đủ điều kiện | Quay lại D1 | Tutorial started | Tutorial completed |
| --- | ---: | ---: | ---: | ---: |
| **Android low** | **4.000** | **1.200** | **3.600** | **1.800** |
| **Android high** | **2.000** | **900** | **1.800** | **1.500** |
| **iOS** | **1.000** | **480** | **800** | **700** |

Mốc D1 được nhóm định nghĩa là có hoạt động vào **ngày UTC kế tiếp** so với D0, sau khi mỗi cohort đã đủ thời gian theo dõi. Tiêu chí trải nghiệm thử nghiệm: **D1 ≥ 40%** trong từng nhóm. Tutorial completion tính trên **người đã bắt đầu**, không phải trên tất cả người D0.

Các tín hiệu chất lượng khác:

- Android low có báo cáo **đôi khi không thể chọn nút bằng tay cầm** ở màn tutorial. Chưa xác nhận điều này có gây giảm retention.
- Có **hai báo cáo nghi mất dữ liệu save** sau upgrade (chưa tái hiện). Người trực vận hành phải điều tra ưu tiên cao vì mức độ nghiêm trọng, **không đợi số báo cáo lớn**.
- Team có thể lựa chọn sửa perf/crash Android low, cải thiện tutorial navigation, hoặc chỉnh một hiệu ứng UI trang trí.
- Không có đo baseline v41 cùng thiết bị trong đề; **không được khẳng định các vấn đề là regression do v42** chỉ dựa vào dữ kiện v42.

Đội ước lượng ba **hạng mục cải tiến chưa bị incident gate chi phối**, trên cùng cửa sổ reach một tuần, chỉ để luyện RICE:

| Hạng mục | Reach người/tuần | Impact trọng số | Confidence | Effort person-weeks |
| --- | ---: | ---: | ---: | ---: |
| **P1** – tối ưu perf Android low | 8.000 | 3,0 | 0,95 | 4 |
| **P2** – sửa onboarding focus/navigation | 7.000 | 1,5 | 0,80 | 3 |
| **P3** – cải thiện hiệu ứng trang trí | 15.000 | 0,25 | 0,90 | 2 |

**Không lấy reach này làm bằng chứng mọi người thực sự bị lỗi**: reach là quy mô người dự kiến có thể nhận lợi ích theo giả định của nhóm; số bị ảnh hưởng thật cần instrumentation và reproduction riêng. Cả ba RICE chỉ được so trong cùng thang impact do đội định nghĩa.

### 11.2. Nhiệm vụ

1. Tính **crash-free sessions theo từng nhóm và toàn bộ ba nhóm**. Không tính crash-free **users** vì bảng chưa cho số user có crash.
2. So từng nhóm với ba guardrail **99,5% / 33,3 ms / 800 MB**. Có nên chỉ nhìn trung bình Android+iOS rồi cho rollout thêm không?
3. Tính **D1 retention từng nhóm và tổng cohort**; so ngưỡng D1 ≥40%.
4. Tính **tutorial completion** từng nhóm và toàn bộ, dùng đúng mẫu số started. Từ đó xác định nơi cần usability test.
5. Phân loại: crash/perf Android low, nghi mất save, lỗi gamepad tutorial và VFX UI; item nào cần **incident/triage trước RICE**?
6. Tính ba **RICE scores** theo công thức `Reach × Impact × Confidence / Effort`, xếp thứ tự phần cải tiến và nêu ít nhất hai giới hạn của điểm số.
7. Nếu P95 tăng từ phút 1 sang phút 20 nhưng chỉ có frame metric, có được kết luận quá nhiệt không? Liệt kê phép đo xác minh trên thiết bị.
8. Thiết kế **6 event schemas** hoặc signal sources cho session, tutorial, level, crash, save và performance; ghi event ID, build, timestamp, privacy và dedupe.
9. Đề xuất kế hoạch **canary/staged rollout và hậu kiểm**, gồm guardrail, thiết bị Android low, D1 cohort đã đủ thời gian, save/scene/input/audio và owner rollback.
10. Giải thích vì sao số tốt hơn sau hotfix **chưa chứng minh nguyên nhân** khi không so cùng thiết bị/cohort/baseline hoặc không có đối chứng phù hợp.

### 11.3. Tự đối chiếu và đáp án

**Câu 1 – Crash-free sessions:**

- Android low: `(16.000 − 240) / 16.000 × 100 = 98,5%` → không đạt 99,5%.
- Android high: `(9.000 − 36) / 9.000 × 100 = 99,6%` → đạt.
- iOS: `(7.500 − 15) / 7.500 × 100 = 99,8%` → đạt.
- Toàn bộ: `16.000 + 9.000 + 7.500 = 32.500` phiên; `240 + 36 + 15 = 291` phiên có crash; crash-free `(32.500 − 291)/32.500 × 100 ≈ 99,10%`. Tỷ lệ tổng cũng **dưới 99,5%**. Không tính `(98,5 + 99,6 + 99,8)/3` vì số phiên từng nhóm khác nhau; cũng không lấy 291 trừ số user.

**Câu 2 – Guardrails:**

| Nhóm | Crash-free ≥99,5% | P95 ≤33,3 ms | Memory ≤800 MB | Kết luận |
| --- | --- | --- | --- | --- |
| Android low | **FAIL** 98,5% | **FAIL** 48 ms | **FAIL** 910 MB | **Chặn mở rộng** cho nhóm này |
| Android high | PASS 99,6% | PASS 24 ms | PASS 680 MB | Đạt ba ngưỡng mẫu |
| iOS | PASS 99,8% | PASS 22 ms | PASS 740 MB | Đạt ba ngưỡng mẫu |

Android low vi phạm ba chỉ số, không được che bằng các thiết bị mạnh hơn. Một số nhóm đạt số mẫu chưa đồng nghĩa **toàn bộ QA phát hành** đã PASS; vẫn phải xử lý nghi vấn mất save, người dùng không vào được UI và dữ liệu coverage.

**Câu 3 – D1 retention:**

- Android low: `1.200/4.000 = 30%` → FAIL ngưỡng 40%.
- Android high: `900/2.000 = 45%` → PASS.
- iOS: `480/1.000 = 48%` → PASS.
- Toàn cohort: `(1.200 + 900 + 480) / (4.000 + 2.000 + 1.000) = 2.580 / 7.000 ≈ 36,86%` → FAIL. Đây là **weighted aggregate qua số D0**, không lấy trung bình ba phần trăm bằng nhau.

**Câu 4 – Tutorial completion:**

- Android low: `1.800/3.600 = 50%`.
- Android high: `1.500/1.800 ≈ 83,33%`.
- iOS: `700/800 = 87,5%`.
- Tổng: `(1.800 + 1.500 + 700)/(3.600 + 1.800 + 800) = 4.000/6.200 ≈ 64,52%`.
- Trên Android low có **1.800 người bắt đầu nhưng không hoàn thành** theo cửa sổ của bài. Cần test thật xem nút focus, Input System, frame time, scene load, crash và hướng dẫn có tác động không; **không kết luận tất cả là do nút tay cầm**.

**Câu 5 – Incident và mức ưu tiên:** nghi mất save cần **bảo toàn dữ liệu, điều tra ngay**, dù chỉ hai báo cáo. Android low vi phạm crash/performance/memory guardrail và cần **dừng mở rộng** theo chính sách ví dụ. Lỗi không thao tác được bằng gamepad có thể là **accessibility/playability blocker** cần kiểm trên thiết bị; nếu làm người chơi không thể tiếp tục, ưu tiên trên điểm RICE. VFX trang trí không được vượt các lỗi này.

**Câu 6 – RICE:**

- P1: `8.000 × 3 × 0,95 / 4 = 5.700`.
- P2: `7.000 × 1,5 × 0,80 / 3 = 2.800`.
- P3: `15.000 × 0,25 × 0,90 / 2 = 1.687,5`.
- Thứ tự hỗ trợ: **P1 → P2 → P3**. Nhưng score không mô tả severity mất save; impact/confidence là **ước lượng chủ quan**, effort có thể đổi sau profiling, reach không chắc là affected users và có phụ thuộc giữa các cải tiến.

**Câu 7 – Không suy ra nhiệt:** phải đo CPU/GPU frame timing, Profiler/GC, RAM/VRAM, nhiệt/trạng thái throttling **nếu OS cung cấp**, power mode, mạng, scene và mức sáng/quality/resolution trên **cùng thiết bị**. Frame P95 tăng không chứng minh nguyên nhân. Kiểm lặp ở nhiệt độ/mức tải được kiểm soát nếu điều kiện thử cho phép.

**Câu 8 – Event/sources:** ví dụ `app_session_started`, `tutorial_started`, `tutorial_completed`, `level_completed`, `save_write_failed` và **crash/ANR report** từ crash service; performance summary theo cửa sổ riêng. Mỗi sự kiện analytics có event ID/schema version/build/session/context UTC; crash dùng đúng nguồn đáng tin và nguồn mẫu số tương thích; có consent/retention/access control và backend dedupe.

**Câu 9 – Rollout:** giữ v42 không mở rộng ở Android low, tái hiện crash/performance/save, sửa có test Edit/Play/Player, chụp baseline đúng thiết bị, canary hạn chế theo cohort đã định nghĩa, kiểm crash-free/P95/memory, gameplay tutorial/tay cầm/audio/scene save, D1 khi cohort đã chín, có release owner được quyền pause và quy trình hotfix/rollback không phá save.

**Câu 10 – Tránh ngộ nhận nhân quả:** sau fix, cơ cấu device khác, sample ít, traffic acquisition đổi, chỉ báo từ người chọn gửi telemetry và các asset đã cache khác có thể làm số đẹp hơn. Cần so **cùng nhóm thiết bị, cửa sổ thời gian, scene và build context**, theo dõi guardrails, có đối chứng thích hợp khi khả thi; với incident không trì hoãn sửa chỉ để tạo A/B.

### 11.4. Tiêu chí hoàn thành

- Phân biệt **fact, hypothesis và quyết định**, không tự suy nguyên nhân từ retention hoặc P95.
- Tính đúng crash-free sessions/users, D1 retention, funnel theo **mẫu số đúng**; biết khi nào metric là N/A.
- Có event schema, ID chống trùng, build/device/scene context, privacy và ingestion quality rõ ràng.
- Dùng Unity logs/Profiler/Memory Profiler, test thiết bị, crash/ANR service và feedback để xác nhận vấn đề.
- Ưu tiên **mất dữ liệu, không vào game, crash, accessibility blocker** trước khi dùng RICE cho cải tiến thường.
- Biết đánh giá cohort/device tier và không lấy trung bình phân vị P95 hoặc trộn bản phát hành khác nhau.
- Tổ chức staged rollout, guardrails, hotfix/rollback và hậu kiểm với owner, bằng chứng và kiểm thử Player.
- Kết luận hạn chế khi thiếu mẫu, thiếu baseline, telemetry coverage không rõ hoặc chưa đủ D1/D7 maturity.

**Kết quả cần đạt:** người học xây được quy trình đánh giá dữ liệu sau phát hành cho game Unity, từ định nghĩa event và KPI theo đúng mẫu số, phân tích crash, hiệu năng, onboarding và giữ chân theo build/thiết bị/cohort, đến xác minh nguyên nhân bằng Profiler và Player QA; từ đó ưu tiên cải tiến dựa trên mức độ nghiêm trọng, ảnh hưởng, độ tin cậy, nguồn lực và guardrails, đồng thời kiểm soát rollout/hotfix mà không đánh đổi dữ liệu hay trải nghiệm người chơi.
