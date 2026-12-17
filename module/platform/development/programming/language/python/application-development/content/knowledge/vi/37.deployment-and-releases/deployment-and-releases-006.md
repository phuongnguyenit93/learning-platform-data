# Smoke test, kiểm tra readiness và xác nhận sau triển khai

> **Trọng tâm bài học:** Đối chiếu nhận dạng release, readiness, kết quả smoke và cửa sổ quan sát để lập quyết định xác nhận có phạm vi rõ ràng. **Nguyên tắc cốt lõi:** Chỉ chấp nhận khi mọi cổng bắt buộc có bằng chứng phù hợp; một `FAIL` dẫn đến `STOP`, còn thiếu bằng chứng mà không có `FAIL` dẫn đến `HOLD`.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt startup, liveness, readiness, smoke test và xác nhận bản phát hành.
- Viết tiêu chí chấp nhận có kết quả kỳ vọng, phạm vi, thời điểm và điều kiện dừng.
- Đọc bằng chứng của web process, cơ sở dữ liệu, worker nền và CLI mà không suy rộng từ một tín hiệu duy nhất.
- Tách kết quả **đạt**, **không đạt** và **chưa đủ bằng chứng**.
- Lập biên bản xác nhận hoặc đề xuất fallback có điều kiện tương thích rõ ràng.

## 1. Bối cảnh và phạm vi

Một tiến trình Python khởi động thành công chưa đủ để kết luận bản phát hành đã hoạt động đúng. Tiến trình có thể dùng nhầm cấu hình, một worker vẫn giữ bản cũ, hoặc trang mở được nhưng chức năng cần cơ sở dữ liệu lại không có dữ liệu mong đợi. Xác nhận sau triển khai là việc nối **đúng bản phát hành**, **đúng thành phần**, **đúng kết quả nghiệp vụ** với một quyết định có bằng chứng.

Bài này thuộc phần **Triển khai và phát hành** của **PYTHON_APPLICATION_DEVELOPMENT**. Phạm vi là ứng dụng Python từ công cụ dòng lệnh đến dịch vụ web, có phụ thuộc, cơ sở dữ liệu, API, tác vụ nền và máy chủ WSGI hoặc ASGI. Trọng tâm không phải triển khai lại, mà là đọc và đánh giá bằng chứng sau một lần phát hành.

> **Giới hạn thực hành:** Tất cả dịch vụ, release ID, bản ghi, kết quả HTTP, log và số đo bên dưới đều là dữ liệu tổng hợp, tĩnh của một dịch vụ lành tính do nhóm sở hữu. Không có địa chỉ dịch vụ, thông tin đăng nhập hay hệ thống thật cần truy cập. Người học chỉ đối chiếu hồ sơ đã cho; không gửi yêu cầu, chạy probe, tạo lưu lượng, chạy test, triển khai hay thực hiện fallback.

Kiến thức nên có: hiểu môi trường Python và phụ thuộc, API trả dữ liệu có cấu trúc, vai trò của cơ sở dữ liệu và hàng đợi, ý nghĩa của một bản đóng gói ứng dụng. Không cần Kubernetes để làm các bài tập.

## 2. Mỗi loại kiểm tra trả lời một câu hỏi khác nhau

| Khái niệm | Câu hỏi chính | Ví dụ bằng chứng tĩnh | Không thể tự chứng minh |
|---|---|---|---|
| Startup | Thành phần đã hoàn thành giai đoạn khởi tạo chưa? | Bản ghi khởi tạo cấu hình và tài nguyên bắt buộc đã hoàn tất | Các tài nguyên còn dùng được về sau |
| Liveness | Thành phần còn sống và có khả năng tiến triển theo hợp đồng đã định không? | Trạng thái tiến trình và tín hiệu tiến triển | Đúng release, đúng dữ liệu nghiệp vụ |
| Readiness | Tại thời điểm này, thành phần đã đủ điều kiện phục vụ công việc được giao chưa? | Cấu hình hợp lệ, tài nguyên bắt buộc sẵn sàng, startup xong | Mọi chức năng nghiệp vụ đều đúng |
| Smoke test | Một nhóm chức năng quan trọng, nhỏ và có giới hạn có cho kết quả mong đợi không? | Hồ sơ đọc một fixture, dựng giao diện, hoàn thành tác vụ mẫu | Toàn bộ hồi quy, năng lực chịu tải, mọi trường hợp biên |
| Xác nhận sau triển khai | Bằng chứng có đủ để chấp nhận release trong phạm vi đã cam kết không? | Nhận dạng release + readiness + smoke + cửa sổ quan sát + quyết định | Dịch vụ sẽ không có lỗi trong tương lai |

Ví dụ tham chiếu: Kubernetes phân biệt ba loại probe. Startup thành công mới cho phép các probe liveness/readiness bắt đầu nếu có cấu hình startup probe. Readiness thất bại làm thành phần không sẵn sàng cho lưu lượng qua Service; nó không có cùng ý nghĩa với liveness dẫn đến khởi động lại theo cơ chế của nền tảng. Đây là ngữ nghĩa riêng của Kubernetes, không phải hành vi mặc định của mọi máy chủ Python. [Tài liệu Kubernetes về các loại probe](https://kubernetes.io/docs/concepts/workloads/pods/probes/).

Trong bài này, `PASS`, `FAIL` và `UNKNOWN` là nhãn **đánh giá hồ sơ**, không phải tên trạng thái probe của một nền tảng:

- **PASS:** Có bằng chứng đúng phạm vi, đủ mới và khớp tiêu chí.
- **FAIL:** Có bằng chứng tin cậy mâu thuẫn với tiêu chí bắt buộc.
- **UNKNOWN:** Thiếu, cũ, không rõ nguồn hoặc không gắn được với đúng release.

Không đổi `UNKNOWN` thành `PASS` chỉ vì chưa thấy lỗi. Một bản ghi “server started” cũng không thay thế kết quả đọc dữ liệu hay kết quả tác vụ nền.

## 3. Xác định hợp đồng bằng chứng trước khi đánh giá

### 3.1. Release ID là khóa nối các lớp

Một release ID nên gắn với bộ hiện vật bất biến mà nhóm đã phê duyệt. Phiên bản gói Python có thể là một phần của hồ sơ, nhưng chưa mô tả đủ cấu hình, tài nguyên giao diện hay mức tương thích dữ liệu của cả lần phát hành.

Hồ sơ tối thiểu nên làm rõ:

| Trường | Mục đích |
|---|---|
| `release_id` | Nhận diện lần phát hành cần xác nhận |
| `build_id` | Đối chiếu hiện vật đóng gói đã được duyệt |
| `config_revision` | Nhận diện bản cấu hình không chứa bí mật |
| `schema_contract` | Mức giao diện dữ liệu mà mã ứng dụng cần |
| `component_id`, `role` | Phân biệt web process, worker nền, CLI |
| Môi trường logic | Tránh dùng kết quả môi trường khác để ký xác nhận |
| Thời điểm quan sát và thời điểm đánh giá | Xác định độ mới, thứ tự và cửa sổ quan sát |
| Kỳ vọng, thực tế, kết luận | Cho phép người khác kiểm tra lại quyết định |
| Giới hạn và người chịu trách nhiệm | Nêu phần chưa được bao phủ, nơi tiếp nhận vấn đề |

Không ghi giá trị biến môi trường nhạy cảm, chuỗi kết nối, token, nội dung cá nhân hay toàn bộ payload nghiệp vụ vào báo cáo. Với cấu hình bí mật, chỉ cần bằng chứng rằng mục bắt buộc có mặt và được nạp hợp lệ; không cần công bố giá trị.

### 3.2. Một bằng chứng có chất lượng cần bốn điều kiện

1. **Đúng đối tượng:** Kết quả thuộc đúng môi trường, release và thành phần cần đánh giá.
2. **Đúng thời điểm:** Nó phản ánh trạng thái sau thay đổi liên quan, không phải ảnh chụp trước phát hành.
3. **Đúng nội dung:** Có giá trị thực tế để đối chiếu, không chỉ chữ “OK” chung chung.
4. **Đúng phạm vi kết luận:** Một kết quả của web-a không đại diện cho web-b hoặc worker nền.

Ví dụ, log mang release mới nhưng không có mã thành phần chưa đủ chứng minh mọi worker đã đổi phiên bản. Ngược lại, một phản hồi có nội dung đúng nhưng đến từ bản cũ cũng chưa xác nhận được bản mới.

Các thành phần có thể cùng tồn tại ở nhiều phiên bản trong giai đoạn chuyển tiếp. Vì vậy, hồ sơ phải nói rõ thời điểm đánh giá đang ở giai đoạn chuyển tiếp hay giai đoạn đã yêu cầu hội tụ. Không coi phiên bản cũ là lỗi nếu nó còn được kế hoạch cho phép; cũng không dùng lý do chuyển tiếp để bỏ qua sai phiên bản sau hạn hội tụ.

## 4. Readiness trong ứng dụng Python

### 4.1. Readiness của thành phần và cổng chấp nhận release

Readiness là quyết định có phạm vi. Một web process có thể cần cấu hình, tài nguyên khởi tạo và giao diện dữ liệu bắt buộc. Worker nền có thể cần bộ xử lý tác vụ đúng phiên bản và khả năng dùng hàng đợi theo hợp đồng của nó. Hai thành phần có thể có tiêu chí khác nhau.

**Cổng chấp nhận release** kết hợp nhiều bằng chứng. Nếu tính năng xem trước là bắt buộc nhưng worker nền thiếu bằng chứng, cổng này chưa đạt dù hai web process đều ready. Điều đó không đồng nghĩa phải tự động gán mọi web process thành không ready.

Nên tách phụ thuộc thành:

- **Bắt buộc:** Thiếu nó thì chức năng mà thành phần cam kết phục vụ không thể đáp ứng đúng. Ví dụ, cơ sở dữ liệu lưu ghi chú trong dịch vụ đọc ghi chú.
- **Có phương án suy giảm đã duyệt:** Có thể thiếu mà vẫn giữ được hợp đồng cốt lõi. Ví dụ, banner gợi ý có thể ẩn và không ảnh hưởng việc đọc ghi chú.

Không coi mọi phụ thuộc phụ là bắt buộc chỉ để tạo một tín hiệu “toàn xanh”. Cũng không đánh dấu phụ thuộc bắt buộc là tùy chọn để làm đẹp kết quả. Readiness cần ngữ nghĩa rõ, chi phí hợp lý và bằng chứng đủ mới; một trạng thái thành công được lưu quá lâu có thể che lỗi mới.

### 4.2. ASGI, nhiều worker và WSGI

Đặc tả **ASGI Lifespan 2.0** mô tả khởi tạo và đóng tài nguyên theo vòng đời event loop. Trong luồng lifespan được hỗ trợ, máy chủ phải chờ `lifespan.startup.complete` trước khi xử lý kết nối. Tín hiệu này xác nhận hoàn tất startup, không đảm bảo tài nguyên luôn khỏe sau đó. [Đặc tả ASGI Lifespan 2.0](https://asgi.readthedocs.io/en/stable/specs/lifespan.html).

Tài liệu Uvicorn nêu rằng khi có nhiều worker, mỗi worker thực hiện lifespan riêng. Vì vậy, trong hồ sơ minh họa, một dòng startup thành công của web-a không được dùng thay cho web-b. [Uvicorn: Lifespan](https://uvicorn.dev/concepts/lifespan/).

Với ứng dụng WSGI, hãy dựa vào hợp đồng khởi tạo của ứng dụng và máy chủ đã chọn, không mặc định tìm thông điệp ASGI. PEP 3333 mô tả giao diện **WSGI v1.0.1** giữa máy chủ và ứng dụng. Việc chọn tín hiệu readiness cụ thể vẫn cần hồ sơ của hệ thống đang xét. [PEP 3333](https://peps.python.org/pep-3333/).

Bài này không đưa tùy chọn khởi chạy hoặc cấu hình máy chủ. Tên thông điệp ASGI ở trên là chi tiết đặc tả để đọc đúng bằng chứng, không phải lệnh phải thực hiện.

### 4.3. Cơ sở dữ liệu, hàng đợi và phụ thuộc

Chỉ có bằng chứng “kết nối được” vẫn để ngỏ nhiều câu hỏi:

- Mã mới có dùng đúng mức giao diện dữ liệu không?
- Kết quả đọc fixture có đúng giá trị và kiểu dữ liệu không?
- Tác vụ nền mới chỉ được nhận vào hàng đợi hay đã hoàn thành?
- Kết quả có gắn với đúng tác vụ mẫu hay là một tác vụ cũ trùng tên?
- Gói Python, tài nguyên giao diện và cấu hình có thuộc cùng hồ sơ release không?

Readiness không phải nơi thực hiện lại migration, sửa dữ liệu, cài thêm gói hay tạo tác dụng phụ nghiệp vụ. Khi hồ sơ thiếu bằng chứng, kết luận là thiếu bằng chứng; không âm thầm biến bước xác nhận thành bước sửa hệ thống.

## 5. Thiết kế smoke test nhỏ nhưng có giá trị

Một ca smoke hữu ích có: chức năng quan trọng, dữ liệu mẫu xác định, kết quả kỳ vọng chính xác, giới hạn thời gian và tiêu chí dừng. Chọn số ít ca đại diện cho đường đi quan trọng của thay đổi. Không biến smoke thành kiểm thử tải hay chạy lại toàn bộ bộ hồi quy.

Trong thực tế, các ca có ghi dữ liệu phải được phê duyệt riêng cùng dữ liệu thử, tính lặp lại, tác dụng phụ và cách dọn dẹp. Bài học này không thực hiện ca ghi nào; ngay cả kết quả tác vụ mẫu cũng chỉ là bản ghi tổng hợp đã cho.

Không chỉ đánh giá mã trạng thái. Một bản ghi HTTP 200 có thể mô tả trang lỗi thân thiện, dữ liệu cũ hoặc nội dung sai kiểu. Đối với API, cần so khớp cả cấu trúc và trường nghiệp vụ cốt lõi. Với giao diện, cần nội dung chính và tài nguyên tương ứng. Với CLI, mã thoát thành công phải đi cùng đầu ra đúng và nhận dạng bản đóng gói. Với tác vụ nền, cần trạng thái hoàn tất và kết quả đúng, không chỉ trạng thái đã tiếp nhận.

Ví dụ thiết kế ca trong hồ sơ học tập:

| Mã ca | Phạm vi | Kỳ vọng được chốt trước | Bằng chứng không đủ |
|---|---|---|---|
| S1 | API đọc fixture | Trạng thái 200; kiểu JSON; đúng mã, tiêu đề, revision | Chỉ có 200 |
| S2 | Giao diện ghi chú | Nội dung chính đúng; bundle giao diện đúng hồ sơ | Chỉ có trang chủ mở được |
| S3 | Xử lý nền | Tác vụ mẫu hoàn tất; đúng kết quả và release worker; thời gian trong giới hạn | Chỉ có “accepted” |
| S4 | CLI trong gói phát hành | Đúng release; mã thoát 0; đầu ra khớp fixture | Chỉ biết chương trình đã khởi động |

Nếu release không bao gồm CLI hay worker, đánh dấu **không áp dụng có lý do** trong kế hoạch đã duyệt. Không bỏ một ca bắt buộc sau khi thấy nó không đạt rồi ghi là “không áp dụng”.

## 6. Ví dụ hoàn chỉnh: đọc một hồ sơ hậu phát hành tĩnh

### 6.1. Dịch vụ và tiêu chí đã duyệt

**Sổ tay nhóm** là dịch vụ Python lành tính do nhóm sở hữu. Dịch vụ có hai web process ASGI, một worker tạo bản xem trước và một CLI kiểm tra định dạng tệp ghi chú. Tất cả tên sau là nhãn dữ liệu, không phải tên máy hay địa chỉ truy cập.

Hồ sơ phát hành:

| Thuộc tính | Giá trị tổng hợp |
|---|---|
| Môi trường logic | `release-lab` |
| Release cần xác nhận | `notes-r42` |
| Build cần có | `build-42` |
| Cấu hình không nhạy cảm | `cfg-7` |
| Giao diện dữ liệu cần dùng | `schema-12` |
| Web process dự kiến | `web-a`, `web-b` |
| Worker dự kiến | `preview-a` |
| Bản đóng gói CLI dự kiến | `cli-package` |
| Bundle giao diện | `assets-42` |
| Bản ổn định trước | `notes-r41` |
| Mốc hoàn tất phát hành giả định | `T0` |
| Điểm ra quyết định | `T0 + 10 phút` |

Hợp đồng đánh giá riêng cho ví dụ:

- Tại điểm quyết định, cả bốn thành phần phải thuộc `notes-r42`, `build-42`, `cfg-7`. Giai đoạn cùng tồn tại bản cũ đã kết thúc.
- Hai web process phải có startup hoàn tất, phụ thuộc bắt buộc sẵn sàng và tương thích `schema-12` tại cả ba mốc hồ sơ: phút 1, phút 5, phút 10.
- Bản ghi trạng thái cuối phải không cũ quá 60 giây tại điểm quyết định. Bản ghi lịch sử chỉ chứng minh đúng các mốc đã ghi, không chứng minh mọi thời điểm ở giữa.
- S1, S2 và S4 phải khớp đầy đủ nội dung kỳ vọng. Thời gian S1, S2 không quá 1.000 ms mỗi ca; S3 không quá 5 giây.
- Bảng tổng hợp mẫu cuối phải có tỷ lệ lỗi không quá 1% và p95 thời gian xử lý không quá 250 ms. Đây là tiêu chí giả định của tình huống, không phải chuẩn dùng chung cho ứng dụng Python.
- Banner gợi ý là thành phần tùy chọn; thiếu banner được ghi nhận là suy giảm đã chấp thuận, không làm hỏng chức năng đọc ghi chú.
- Chỉ chấp nhận khi mọi tiêu chí bắt buộc có bằng chứng. Một `FAIL` dẫn đến `STOP`; không có `FAIL` nhưng còn `UNKNOWN` dẫn đến `HOLD`.

### 6.2. Bộ quan sát A: bằng chứng phù hợp

Dữ liệu dưới đây được tác giả dựng sẵn. Không cần và không được tái hiện bằng cách gọi dịch vụ.

**A1. Nhận dạng và độ mới**

| Thành phần | Release | Build | Cấu hình | Độ cũ tại phút 10 |
|---|---|---|---|---|
| web-a | notes-r42 | build-42 | cfg-7 | 10 giây |
| web-b | notes-r42 | build-42 | cfg-7 | 10 giây |
| preview-a | notes-r42 | build-42 | cfg-7 | 20 giây |
| cli-package | notes-r42 | build-42 | cfg-7 | 25 giây |

Hồ sơ nhận dạng này gắn với cùng bộ hiện vật đã duyệt; không có thành phần bổ sung ngoài danh sách dự kiến trong dữ kiện bài tập. Cả bốn bản ghi cuối đều mới hơn giới hạn 60 giây.

**A2. Readiness theo mốc**

Trong bảng, `đủ` nghĩa là hồ sơ của chính web process ghi startup hoàn tất, cấu hình hợp lệ, tài nguyên bắt buộc sẵn sàng và giao diện dữ liệu `schema-12` phù hợp.

| Mốc tổng hợp | web-a | web-b | Banner gợi ý |
|---|---|---|---|
| T0 + 1 phút | đủ | đủ | tạm thiếu, chế độ ẩn banner |
| T0 + 5 phút | đủ | đủ | tạm thiếu, chế độ ẩn banner |
| T0 + 10 phút | đủ | đủ | tạm thiếu, chế độ ẩn banner |

Không suy từ `đủ` của web process rằng worker đã hoàn thành tác vụ. Worker có bằng chứng riêng trong A3.

**A3. Kết quả smoke đã ghi nhận**

| Ca | Kỳ vọng chi tiết | Thực tế tổng hợp | Kết luận |
|---|---|---|---|
| S1 | 200; JSON; `note-demo-01`; tiêu đề `Ghi chú mẫu`; revision số nguyên 3; không quá 1.000 ms | Khớp toàn bộ; 85 ms; ghi nhận qua web-a, notes-r42 | PASS cho ca đã ghi |
| S2 | Nội dung `Ghi chú mẫu`; revision 3; HTML; bundle `assets-42`; không quá 1.000 ms | Khớp toàn bộ; 110 ms; ghi nhận qua web-b, notes-r42 | PASS cho ca đã ghi |
| S3 | `preview-demo-01` hoàn tất; kết quả `Bản xem trước`; worker notes-r42; không quá 5 giây | `completed`; kết quả khớp; preview-a, notes-r42; 2,4 giây | PASS |
| S4 | CLI notes-r42; mã thoát 0; đầu ra `1 ghi chú hợp lệ` với fixture một ghi chú | Khớp toàn bộ; cli-package, notes-r42 | PASS |

Chi tiết tĩnh của S3 minh họa cách nối tác vụ với worker. Đây không phải yêu cầu gửi vào hàng đợi:

```json
{
  "record_kind": "synthetic_completed_job",
  "environment": "release-lab",
  "release_id": "notes-r42",
  "component_id": "preview-a",
  "case_id": "S3",
  "job_id": "preview-demo-01",
  "correlation_id": "sample-preview-42",
  "observed_at": "T0+09m40s",
  "status": "completed",
  "result_text": "Bản xem trước",
  "duration_seconds": 2.4
}
```

Trường `correlation_id` giúp đối chiếu các bản ghi của cùng việc xử lý. Một mã tương quan chỉ có giá trị khi các bản ghi thực sự khớp; tự có một mã chưa chứng minh tác vụ thành công. Ở đây `observed_at` là ký hiệu thời gian tương đối cho bài tập, không phải chuỗi thời gian chuẩn để đưa vào hệ thống thật.

**A4. Bảng tổng hợp quan sát**

Đây là số liệu tổng hợp giả định từ tập mẫu đã cung cấp cho người đánh giá, không phải lưu lượng được tạo ra trong bài học. Mỗi dòng dùng cùng định nghĩa đo thời gian xử lý và cùng phạm vi chức năng; dòng r41 chỉ là mốc tham chiếu.

| Bộ mẫu | Số quan sát | Số lỗi | p95 thời gian xử lý |
|---|---|---|---|
| Tham chiếu notes-r41 trước T0 | 200 | 1 | 160 ms |
| notes-r42, đoạn phút 5 đến phút 10 | 200 | 0 | 180 ms |

Tỷ lệ lỗi của tập r42 là `0 / 200 × 100% = 0%`, đạt giới hạn 1%. Tập tham chiếu có `1 / 200 × 100% = 0,5%`. p95 r42 là 180 ms, dưới giới hạn 250 ms và cao hơn mốc tham chiếu 20 ms.

Bài tập cho sẵn p95, không cho từng thời gian riêng lẻ để tính lại phân vị. Không tính p95 toàn hệ thống bằng trung bình các p95. Hai trăm quan sát trong một bộ mẫu cũng không chứng minh khả năng chịu tải hoặc tỷ lệ lỗi dài hạn. Không có lỗi trong mẫu không đồng nghĩa không tồn tại lỗi.

### 6.3. Quyết định từ bộ A

| Cổng bằng chứng | Đánh giá | Lý do |
|---|---|---|
| Nhận dạng release | PASS | Bốn thành phần khớp release, build và cấu hình |
| Độ mới cuối cửa sổ | PASS | 10, 10, 20, 25 giây đều không quá 60 giây |
| Readiness web tại ba mốc | PASS | Cả hai process đều đủ điều kiện, schema phù hợp |
| Smoke bắt buộc | PASS | S1–S4 đều khớp kỳ vọng trong phạm vi đã ghi |
| Tổng hợp mẫu quan sát | PASS | Tỷ lệ lỗi 0%; p95 180 ms |
| Banner tùy chọn | Suy giảm được chấp thuận | Ẩn banner đúng hợp đồng |

**Kết luận:** Chấp nhận `notes-r42` **trong phạm vi hồ sơ A** tại `T0 + 10 phút`, kèm ghi nhận banner đang ẩn. Không kết luận đã kiểm tra mọi chức năng, mọi web process với mọi ca, hay trạng thái giữa các mốc. Sau khi ký xác nhận, trách nhiệm theo dõi vận hành vẫn cần được bàn giao rõ ràng.

### 6.4. Bộ quan sát B: HTTP thành công nhưng chưa thể xác nhận

Bộ B là **tình huống độc lập**, không cộng gộp với A. Giữ nguyên hợp đồng và các kỳ vọng ở mục 6.1, nhưng chỉ có các bằng chứng sau tại phút 10:

| Dữ kiện B | Ý nghĩa |
|---|---|
| web-a: notes-r42, build-42, cfg-7; trạng thái cuối mới 10 giây | Nhận dạng web-a phù hợp |
| web-b: notes-r41, build-41, cfg-7; trạng thái cuối mới 10 giây | Trái yêu cầu hội tụ sang r42 |
| S1: 200, dữ liệu fixture đúng, do web-b xử lý | Chức năng mẫu đúng trên r41, chưa xác nhận chức năng đó trên r42 |
| preview-a: chỉ có bản ghi “accepted”, không có kết quả hoàn tất | S3 chưa đủ bằng chứng |
| Bản readiness gần nhất của web-b cách thời điểm quyết định 8 phút | Không đáp ứng độ mới; startup thành công trước đó không bù được |
| Không có bảng tổng hợp mẫu cuối | Chưa đánh giá được cổng quan sát |

Kết luận phù hợp là **STOP xác nhận release**, vì có `FAIL` nhận dạng web-b. Đồng thời ghi `UNKNOWN` cho readiness mới của web-b, kết quả S3 và bảng tổng hợp cuối. Mã 200 của S1 không xóa được các vấn đề này.

Chưa đủ bằng chứng để nói nguyên nhân chắc chắn là bộ cân bằng, cache, cấu hình máy chủ hay lỗi đóng gói. Báo cáo nên giữ nguyên dữ kiện và phần chưa biết, thay vì đoán nguyên nhân rồi sửa hệ thống ngoài phạm vi.

### 6.5. Phân tích thiết kế và sản phẩm đầu ra

Đầu vào của ví dụ là hợp đồng ở mục 6.1 và một trong hai bộ hồ sơ độc lập A hoặc B. Đầu ra hoàn chỉnh của bộ A là biên bản đã điền ở mục 8, với quyết định, số liệu, ngoại lệ và giới hạn; bộ B đi theo nhánh ngoại lệ `STOP` ở mục 6.4, không dùng bằng chứng của A để bù vào phần thiếu.

Ba lựa chọn thiết kế giữ quyết định có thể kiểm tra lại:

1. **Nối nhận dạng trước khi đọc tín hiệu xanh:** Release, build, cấu hình và thành phần phải cùng thuộc bộ hiện vật đã duyệt. Nhờ vậy, HTTP 200 của web-b trong bộ B không bị tính nhầm là thành công của notes-r42.
2. **Tách bằng chứng theo vai trò và thời điểm:** A2 chỉ nói readiness của hai web process tại ba mốc; A3 chứng minh riêng kết quả worker và CLI. Cách tách này tránh dùng startup của một process hay trạng thái `accepted` để suy ra toàn bộ dịch vụ đã đúng.
3. **Chốt cổng và nhánh ngoại lệ trước:** Ngưỡng độ mới, thời gian, lỗi và p95 có đơn vị rõ ràng; banner tùy chọn được chấp thuận từ đầu. Vì vậy, có thể chấp nhận A kèm suy giảm banner nhưng phải dừng B vì sai release, thay vì sửa tiêu chí sau khi xem kết quả.

## 7. Điều kiện dừng và fallback phải tách biệt

### 7.1. Cây quyết định cho hồ sơ

```mermaid
flowchart TD
    A["Đọc hồ sơ và hợp đồng đã duyệt"] --> B{"Đúng môi trường và nhận dạng release?"}
    B -->|Có bằng chứng sai| C["STOP xác nhận"]
    B -->|Chưa rõ| D["HOLD và yêu cầu bổ sung hồ sơ"]
    B -->|Đúng| E{"Readiness, smoke và quan sát bắt buộc?"}
    E -->|Có FAIL| C
    E -->|Không FAIL, còn UNKNOWN| D
    E -->|Tất cả PASS| F["Chấp nhận trong phạm vi đã định"]
    C --> G["Ghi bằng chứng, giới hạn và người tiếp nhận"]
    D --> G
    F --> G
```

`STOP` ở đây là dừng quy trình chấp nhận hoặc mở rộng phát hành, không phải chỉ thị tắt máy chủ. `HOLD` cũng giữ nguyên việc chưa ký xác nhận. Không tự động lặp lại kiểm tra vô hạn để chờ tình cờ có một kết quả xanh.

Các tiêu chí dừng nên được viết trước, ví dụ:

| Tình huống | Quyết định đánh giá | Nội dung cần chuyển cho người phụ trách |
|---|---|---|
| Sai release/build sau hạn hội tụ | STOP | Thành phần nào, kỳ vọng gì, thực tế gì, mốc nào |
| Phụ thuộc bắt buộc không sẵn sàng hoặc dữ liệu fixture sai | STOP | Cổng bị vi phạm và bản ghi liên quan |
| Vượt ngưỡng lỗi/thời gian đã duyệt | STOP | Cửa sổ, mẫu số, đơn vị, tiêu chí so sánh |
| Thiếu hoặc quá cũ bằng chứng bắt buộc | HOLD | Bằng chứng cụ thể còn thiếu, không ghi là lỗi đã chứng minh |
| Chỉ mất chức năng tùy chọn đúng chế độ suy giảm đã duyệt | Có thể chấp nhận có ghi chú | Giới hạn hiện tại và người theo dõi |

Không nới ngưỡng sau khi thấy thất bại, xóa ca lỗi hoặc đổi tên ca bắt buộc thành tùy chọn để đạt kết quả.

### 7.2. Fallback là lựa chọn có điều kiện

Dừng xác nhận không tự chứng minh rằng quay về bản cũ là an toàn. Một release trước đây ổn định có thể không còn tương thích với schema, định dạng tác vụ hoặc cấu hình hiện tại.

Trước khi đề xuất fallback, hồ sơ cần trả lời:

- Bản dự phòng nào đã được duyệt? Hiện vật và cấu hình của nó có còn xác định được không?
- Bản đó có đọc và ghi an toàn với giao diện dữ liệu hiện tại không?
- Tác vụ đang chờ hoặc đang xử lý có tương thích không? Có nguy cơ tạo kết quả lặp không?
- Tài nguyên giao diện và cấu hình liên quan có thuộc cùng phương án dự phòng không?
- Ai có quyền quyết định và ai thực hiện? Tiêu chí xác nhận lại sau fallback là gì?

Trong tình huống học tập, hồ sơ dự phòng ghi `notes-r41` đã được nhóm duyệt tương thích với `schema-12`, cấu hình `cfg-7` và định dạng tác vụ hiện tại. Điều này chỉ cho phép **nêu r41 là ứng viên fallback trong báo cáo B**. Nó không phải lệnh thực hiện, cũng không thay thế việc người phụ trách xác nhận điều kiện thực tế ở thời điểm hành động.

Nếu thiếu bằng chứng tương thích, ghi “fallback chưa đủ điều kiện”. Không tự đảo migration, xóa dữ liệu, phát lại tác vụ hay triển khai bản cũ như một phần của bài tập. Khi có fallback thực sự theo quy trình riêng, cần một hồ sơ nhận dạng và xác nhận mới cho trạng thái sau đó; kết quả smoke của release bị loại không chứng minh bản dự phòng đã hoạt động.

## 8. Biên bản xác nhận có thể kiểm tra lại

Biên bản ngắn nhưng cần chứa dữ kiện, quyết định và giới hạn. Đừng chỉ ghi “deploy OK”. Mẫu dưới đây đã điền bằng bộ A, không phải báo cáo của một hệ thống thật:

```text
BIÊN BẢN MINH HỌA, CHỈ DÙNG DỮ LIỆU TỔNG HỢP
Dịch vụ / môi trường: Sổ tay nhóm / release-lab
Release: notes-r42
Build / cấu hình / dữ liệu: build-42 / cfg-7 / schema-12
Điểm quyết định: T0 + 10 phút
Thành phần: web-a, web-b, preview-a, cli-package
Bằng chứng: A1 nhận dạng; A2 readiness; A3 smoke; A4 tổng hợp mẫu
Kết quả: các cổng bắt buộc PASS
Số liệu chính: 0 lỗi/200 quan sát; p95 180 ms
Ngoại lệ được duyệt: banner gợi ý đang ẩn
Quyết định: chấp nhận trong phạm vi hồ sơ A
Giới hạn: ba mốc readiness; bốn ca smoke; không xác nhận tải/hồi quy đầy đủ
Dự phòng ghi trong hồ sơ: notes-r41, có điều kiện tương thích
Bàn giao: vai trò phụ trách phát hành tiếp nhận; vai trò trực vận hành theo dõi
Hành động thật đã thực hiện trong bài học: không có
```

Trong hồ sơ thực tế, người ký và người nhận bàn giao phải là danh tính hoặc vai trò xác định theo quy trình của nhóm, không để mơ hồ. Bằng chứng cần lưu ở nơi phù hợp với quyền truy cập; biên bản có thể tham chiếu mã hồ sơ thay vì sao chép log nhạy cảm. Các mẫu ở bài học không chứa dữ liệu bí mật và không yêu cầu tạo hay gửi thông báo thật.

## Bài thực hành

Chỉ dùng dữ liệu tĩnh của từng bài, không chạy bất kỳ chương trình hay yêu cầu nào.

### Bài 1: Có đủ để ghi PASS không?

Release kỳ vọng là `notes-r42`. Hồ sơ có:

- Hai web process ghi `notes-r42`, cùng `build-42`, `cfg-7`.
- Readiness đủ điều kiện tại ba mốc, bản ghi cuối mới 20 giây.
- S1, S2 và S4 khớp kỳ vọng.
- S3 chỉ có `accepted`, không có `completed` và không có kết quả.
- Bảng mẫu cuối có 200 quan sát, 0 lỗi, p95 180 ms.

Hãy ghi kết quả của cổng S3 và quyết định chung. Nêu đúng phần bằng chứng còn thiếu.

### Bài 2: Tín hiệu xanh cũ

Ở `T0 + 10 phút`, cả hai web process đúng release và các ca smoke đều khớp. Bản readiness cuối của web-a được ghi tại `T0 + 08 phút`; web-b tại `T0 + 09 phút 40 giây`. Ngưỡng độ cũ tối đa vẫn là 60 giây.

Tính độ cũ từng bản ghi. Có thể suy từ smoke rằng readiness web-a đạt tiêu chí độ mới không?

### Bài 3: Chấp nhận hay dừng?

Bộ dữ liệu độc lập C thỏa toàn bộ tiêu chí nhận dạng, readiness và S1–S4. Bảng mẫu cuối có 200 quan sát, 4 lỗi và p95 240 ms. Giới hạn vẫn là tỷ lệ lỗi không quá 1%, p95 không quá 250 ms.

Tính tỷ lệ lỗi, đánh giá từng ngưỡng và ghi quyết định. Có thể dùng p95 đạt để bù cho tỷ lệ lỗi không đạt không?

### Bài 4: Viết báo cáo có giới hạn

Dùng bộ B, viết 4–6 câu gồm release cần xác nhận, sai lệch đã chứng minh, phần còn thiếu bằng chứng, quyết định và điều kiện cân nhắc fallback. Không khẳng định nguyên nhân gốc nếu dữ liệu không chứng minh.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. **S3 là UNKNOWN; quyết định HOLD.** Thiếu trạng thái hoàn tất, kết quả, thời gian xử lý và nhận dạng worker gắn với đúng tác vụ mẫu. `accepted` không chứng minh thất bại, cũng không chứng minh thành công. Không còn `FAIL` nào khác trong dữ kiện bài này.
2. **web-a cũ 120 giây, web-b cũ 20 giây.** web-a vượt ngưỡng nên readiness mới là UNKNOWN; web-b đạt độ mới. Smoke đúng không thay thế bản ghi readiness theo hợp đồng. Giữ HOLD nếu các cổng khác đều đạt.
3. **Tỷ lệ lỗi là `4 / 200 × 100% = 2%`.** Lỗi vượt 1% nên FAIL; p95 240 ms đạt ngưỡng. Quyết định STOP xác nhận, không lấy trung bình hai tiêu chí để cho qua.
4. Một đáp án phù hợp: “Chưa chấp nhận notes-r42 tại phút 10. web-b còn notes-r41/build-41 dù đã hết giai đoạn chuyển tiếp; đây là FAIL nhận dạng. Kết quả HTTP 200 trên web-b chỉ chứng minh ca mẫu hoạt động ở bản cũ; readiness mới của web-b, hoàn tất S3 và bảng mẫu cuối còn thiếu. Dừng xác nhận và chuyển hồ sơ cho người phụ trách phát hành. notes-r41 chỉ là ứng viên fallback nếu các điều kiện tương thích đã duyệt vẫn đúng; bài tập không thực hiện thay đổi nào.”

</details>

## Câu hỏi tự kiểm tra

1. Startup hoàn tất và readiness khác nhau về thời điểm và phạm vi kết luận như thế nào?
2. Tại sao một release ID đúng vẫn chưa thay thế được build ID, cấu hình và hợp đồng dữ liệu trong hồ sơ?
3. Chỉ có `correlation_id` trùng nhau có đủ chứng minh tác vụ nền thành công không? Cần đối chiếu thêm gì?
4. Có thể lấy trung bình p95 của nhiều bộ mẫu để suy ra p95 toàn hệ thống không? Vì sao bộ mẫu không lỗi vẫn không chứng minh ứng dụng luôn đúng?
5. Vì sao banner gợi ý và cơ sở dữ liệu bắt buộc có thể dẫn đến hai quyết định readiness khác nhau? Có được đổi phân loại sau khi thấy kết quả không?

<details>
<summary>Đáp án gợi ý cho 5 câu hỏi tự kiểm tra</summary>

1. **Startup xác nhận giai đoạn khởi tạo đã hoàn tất; readiness nói điều kiện phục vụ tại thời điểm được quan sát.** Tài nguyên có thể gặp vấn đề sau startup, nên một tín hiệu khởi tạo cũ không chứng minh readiness hiện tại.
2. **Release ID là khóa nối, không phải toàn bộ bằng chứng về các lớp.** Build xác định hiện vật, cấu hình xác định bản thiết lập và hợp đồng dữ liệu xác định mức tương thích; thiếu đối chiếu này vẫn có thể chấp nhận nhầm một thành phần cấu hình sai.
3. **Không.** Phải nối đúng môi trường, release, worker và job, rồi kiểm tra trạng thái hoàn tất, nội dung kết quả và thời gian theo hợp đồng. Mã tương quan chỉ giúp tìm bản ghi cùng việc, không tự chứng minh kết quả đúng.
4. **Không lấy trung bình các p95 để suy ra p95 chung.** Phân vị phụ thuộc phân bố và số quan sát của tập gộp, không chỉ các phân vị thành phần. Mẫu không lỗi chỉ chứng minh không ghi nhận lỗi trong phạm vi mẫu ấy, không bao phủ mọi chức năng hay mọi thời điểm.
5. **Banner có chế độ ẩn được duyệt, còn thiếu cơ sở dữ liệu làm mất chức năng đọc ghi chú đã cam kết.** Quyết định theo vai trò phụ thuộc và hợp đồng đã chốt; đổi mục bắt buộc thành tùy chọn sau thất bại sẽ che vi phạm chứ không tạo bằng chứng đạt.

</details>

## Lỗi thường gặp và cách sửa

| Kết luận vội / cách làm sai | Nguyên nhân và hệ quả | Cách đọc bằng chứng đúng hơn / sửa cụ thể |
|---|---|---|
| “Tiến trình sống nên có thể ký xác nhận” | Nhầm liveness với chấp nhận release; có thể ký cho ứng dụng còn sống nhưng dùng sai cấu hình | Còn thiếu nhận dạng, readiness, smoke và tiêu chí quan sát; lập đủ các cổng trước khi ký |
| “Một process startup xong là mọi worker đã sẵn sàng” | Suy rộng tín hiệu cục bộ sang thành phần khác, bỏ sót worker cũ hoặc chưa khởi tạo | Cần bằng chứng theo thành phần hoặc phạm vi tương đương đã được duyệt; đối chiếu riêng web-a, web-b và preview-a |
| “HTTP 200 là ca smoke đạt” | Chỉ nhìn mã trạng thái nên bỏ qua dữ liệu cũ, sai kiểu hoặc sai release | Đối chiếu release, nội dung, kiểu dữ liệu và giới hạn thời gian; với S1 phải có cả mã ghi chú, tiêu đề và revision số nguyên |
| “Không có log lỗi nghĩa là không lỗi” | Nhầm không nhìn thấy lỗi với bằng chứng không lỗi, trong khi log có thể thiếu | Có thể thiếu log, thiếu mẫu hoặc thiếu đúng phạm vi quan sát; ghi UNKNOWN khi thiếu hồ sơ bắt buộc thay vì tự ghi PASS |
| “Tác vụ accepted là tính năng nền đã hoạt động” | Nhầm tiếp nhận với xử lý xong; có thể chấp nhận chức năng chưa tạo kết quả | Cần hoàn tất và kết quả đúng của chính tác vụ mẫu; nối job ID với worker, release và thời gian xử lý |
| “Banner thiếu nên phải coi mọi process chết” | Không phân biệt phụ thuộc bắt buộc với suy giảm đã duyệt, dẫn đến kết luận quá mức | Đối chiếu vai trò phụ thuộc và chế độ suy giảm được duyệt; ghi banner đang ẩn, không gán liveness thất bại |
| “Còn thiếu bằng chứng thì chạy lặp đến khi xanh” | Chọn kết quả thuận lợi và bỏ mất trạng thái chưa biết, làm sai quyết định | Ghi UNKNOWN, giữ HOLD và giới hạn việc thu thập theo quy trình riêng; trong bài chỉ liệt kê hồ sơ còn thiếu, không chạy thêm ca nào |
| “Bản trước từng tốt nên fallback luôn an toàn” | Bỏ qua schema, tác vụ hoặc cấu hình đã thay đổi, có thể gây sai dữ liệu | Kiểm tra tương thích dữ liệu, tác vụ, cấu hình và quyền thực hiện; trong báo cáo chỉ ghi ứng viên có điều kiện, không tự thực hiện fallback |

## Checklist nghiệm thu hồ sơ

- [ ] Ghi đúng môi trường logic, release, build, cấu hình và danh sách bốn thành phần dự kiến của tình huống đang đánh giá.
- [ ] Đối chiếu nhận dạng từng thành phần với hạn hội tụ đã chốt; không dùng bằng chứng của bản cũ để xác nhận bản mới.
- [ ] Có bản ghi readiness riêng cho cả hai web process tại ba mốc yêu cầu, gồm startup, phụ thuộc bắt buộc và `schema-12`.
- [ ] Tính độ cũ của bản ghi cuối tại điểm quyết định bằng cùng đơn vị; chỉ ghi đạt độ mới khi không quá 60 giây.
- [ ] Đối chiếu S1, S2, S4 với đầy đủ nội dung, kiểu dữ liệu, bản đóng gói hoặc bundle và giới hạn thời gian áp dụng.
- [ ] Đối chiếu S3 với đúng job, release worker, trạng thái hoàn tất, kết quả và giới hạn 5 giây; không dùng `accepted` thay `completed`.
- [ ] Ghi rõ cửa sổ mẫu, mẫu số, số lỗi và p95; tính tỷ lệ lỗi rồi so riêng với 1% và so p95 với 250 ms.
- [ ] Phân biệt phụ thuộc bắt buộc và banner tùy chọn theo hợp đồng ban đầu; không nới tiêu chí hoặc đổi phân loại sau khi xem kết quả.
- [ ] Quyết định `STOP` khi có `FAIL`, `HOLD` khi không có `FAIL` nhưng còn `UNKNOWN`; chỉ chấp nhận nếu mọi cổng bắt buộc `PASS`.
- [ ] Biên bản có mã bằng chứng, giới hạn, ngoại lệ, vai trò tiếp nhận và điều kiện fallback; không chứa bí mật, không khẳng định đã thực hiện hành động thật.

Điểm cốt lõi là **quyết định dựa trên hợp đồng đã chốt và bằng chứng có nguồn, có thời điểm, có phạm vi**. Readiness cho biết điều kiện phục vụ hiện tại; smoke cho thấy một số đường đi quan trọng hoạt động; hồ sơ hậu phát hành nối chúng với đúng release. Khi thiếu một mắt xích bắt buộc, câu trả lời hữu ích nhất là nêu chính xác mắt xích đó, thay vì ghi “thành công” quá sớm.

## Tài liệu tham khảo

- [Kubernetes: Container Probes](https://kubernetes.io/docs/concepts/workloads/pods/probes/). Tra cứu ngữ nghĩa startup, liveness và readiness trong Kubernetes để không nhầm loại tín hiệu hoặc hệ quả của chúng.
- [ASGI Lifespan Protocol 2.0](https://asgi.readthedocs.io/en/stable/specs/lifespan.html). Tra cứu thông điệp vòng đời và ý nghĩa của `lifespan.startup.complete` khi đọc hồ sơ khởi tạo ứng dụng ASGI.
- [Uvicorn: Lifespan](https://uvicorn.dev/concepts/lifespan/). Tra cứu vòng đời theo worker để xác định phạm vi của từng bản ghi startup trong ứng dụng nhiều worker.
- [PEP 3333: Python Web Server Gateway Interface v1.0.1](https://peps.python.org/pep-3333/). Tra cứu giao diện WSGI, phân biệt với thông điệp lifespan của ASGI khi chọn bằng chứng cho máy chủ Python.
