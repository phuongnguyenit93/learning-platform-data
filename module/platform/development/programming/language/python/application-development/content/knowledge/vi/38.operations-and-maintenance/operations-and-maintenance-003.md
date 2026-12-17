# Xử lý sự cố từ triệu chứng, log, metric và thay đổi gần nhất

> **Trọng tâm bài học:** nối triệu chứng, log, metric và thay đổi gần nhất để khoanh vùng hồi quy của ứng dụng Python bằng hồ sơ tĩnh. **Nguyên tắc cốt lõi:** phân biệt quan sát với suy luận, so sánh đúng mẫu số và chỉ đề nghị quyết định trong thẩm quyền; chưa có bằng chứng xác nhận thì chưa tuyên bố nguyên nhân cuối cùng hoặc phục hồi.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Mô tả triệu chứng theo chức năng, khoảng thời gian và mức ảnh hưởng thay vì đặt tên nguyên nhân quá sớm.
- Đọc log cùng metric và lịch sử thay đổi, giữ nhất quán đơn vị, phạm vi và phiên bản.
- Tách dữ kiện quan sát được, suy luận và phần chưa biết.
- Xếp hạng các giả thuyết cạnh tranh, nêu được bằng chứng phản bác mỗi giả thuyết.
- Đề xuất giữ triển khai, chuyển cấp xử lý hoặc xem xét phương án phục hồi có điều kiện; không coi chẩn đoán sơ bộ là quyền thao tác.

Kiến thức nền cần có: biến cấu hình, kiểu dữ liệu Python, exception, mã trạng thái HTTP, bản phát hành và tệp khóa phụ thuộc. Không cần một dịch vụ đang chạy để hoàn thành bài.

Một bản phát hành Python có thể khởi động bình thường nhưng làm một nhóm yêu cầu thất bại. Dòng log cuối cùng thường chỉ cho biết thao tác nào bị lỗi; biểu đồ tổng thể có thể che khuất nhóm người dùng bị ảnh hưởng. Công việc phân loại sự cố ban đầu là nối các bằng chứng này thành một giải thích có thể kiểm tra, đồng thời biết lúc nào cần giữ nguyên hiện trạng và chuyển cho người có thẩm quyền.

Bài học thuộc phần **Vận hành và bảo trì** của mô-đun phát triển ứng dụng Python. Phương pháp dùng được khi duy trì công cụ dòng lệnh, API, ứng dụng web WSGI/ASGI hoặc tác vụ nền. Trọng tâm là hồi quy cấu hình và phụ thuộc thông thường, không phải điều tra sự cố an ninh.

> **Phạm vi thực hành:** chỉ đọc các bản chụp log, metric, thay đổi và đặc tả tổng hợp được cung cấp ngay trong bài. Tất cả tên dịch vụ, phiên bản ứng dụng, gói nội bộ, mã yêu cầu và số liệu tình huống đều hư cấu, thuộc bộ dữ liệu học tập. Không truy cập hệ thống thật, không gửi yêu cầu thử, không tạo tải, không kiểm tra máy chủ, không sử dụng thông tin xác thực, không thực thi mã hoặc lệnh và không tự thay đổi cấu hình. Các phương án giảm ảnh hưởng bên dưới chỉ là đề xuất để người phụ trách duyệt.

## 1. Bốn loại bằng chứng trả lời bốn câu hỏi khác nhau

| Nguồn | Câu hỏi chính | Không tự chứng minh được |
| --- | --- | --- |
| Triệu chứng nghiệp vụ | Người dùng không làm được việc gì? | Lớp nào gây ra lỗi |
| Metric | Bao nhiêu, từ lúc nào, tập trung ở nhóm nào? | Một yêu cầu cụ thể đã đi qua những bước nào |
| Log và traceback | Sự kiện nào xảy ra trong một lần xử lý? | Tỷ lệ ảnh hưởng toàn hệ thống nếu log bị lấy mẫu hoặc lặp |
| Thay đổi gần nhất | Những điều kiện nào vừa khác trước? | Thay đổi nào là nguyên nhân chỉ vì nó xảy ra gần thời điểm lỗi |

**Triage** là phân loại ban đầu để xác định mức ảnh hưởng, phạm vi và người cần tiếp nhận. **Giảm ảnh hưởng** nhằm khôi phục trải nghiệm. **Sửa lỗi lâu dài** nhằm loại bỏ cơ chế gây lỗi và ngăn tái diễn. Ba công việc liên quan nhưng không đồng nhất: một phương án phục hồi có thể hợp lý trước khi mọi nguyên nhân đã được xác nhận, miễn là có đủ điều kiện an toàn và phê duyệt.

Một câu mở đầu hữu ích:

> Trong cửa sổ [thời gian, múi giờ], chức năng [X] có [số lỗi/tổng số lần xử lý], tập trung ở [nhóm]. Chưa xác nhận nguyên nhân; cần phân biệt [A] với [B].

Tránh mở đầu bằng “cơ sở dữ liệu hỏng” khi dữ kiện duy nhất là trang trả lỗi 500. Câu đó khiến nhóm tìm bằng chứng phù hợp với kết luận đã chọn.

### Luồng phân tích trên hồ sơ tĩnh

```mermaid
flowchart TD
    A["Hồ sơ tĩnh được phép sử dụng"] --> B["Chuẩn hóa cửa sổ, mẫu số và nhãn"]
    B --> C{"Dữ kiện so sánh được?"}
    C -->|Không| D["Ghi giới hạn và đề nghị bổ sung bản xuất"]
    C -->|Có| E["Khoanh nhóm lỗi và nối log với thay đổi"]
    E --> F["Xếp hạng giả thuyết và bằng chứng phản bác"]
    F --> G["Lập ghi chú và đề nghị người phụ trách quyết định"]
    D --> G
    G --> H["Chờ bằng chứng được phép về kết quả"]
    H --> I{"Đủ căn cứ xác nhận hiệu quả?"}
    I -->|Chưa| D
    I -->|Đủ| J["Ghi kết luận có phạm vi và tiêu chí đóng"]
```

Mỗi ô là bước đọc hoặc lập hồ sơ, không phải thao tác trên ứng dụng. Nhánh thiếu dữ kiện quay về yêu cầu bản xuất được phép, không dẫn đến thử cấu hình hay gửi yêu cầu vào dịch vụ.

## 2. Chuẩn hóa trước khi so sánh

### 2.1. Cùng thời gian và cùng đối tượng đo

Với mỗi bảng hoặc biểu đồ, ghi rõ:

1. Khoảng bắt đầu, kết thúc và múi giờ. Trong bài dùng UTC, cửa sổ dạng `[bắt đầu, kết thúc)`: bao gồm mốc đầu, không bao gồm mốc cuối.
2. Thời gian sự kiện hay thời gian hệ thống thu thập nhận được bản ghi. Độ trễ thu thập có thể làm cảnh báo đến sau lỗi.
3. Số đo là tổng trong cửa sổ, giá trị tức thời hay bộ đếm tích lũy. Không lấy hai số tích lũy từ hai vòng đời tiến trình khác nhau rồi trừ trực tiếp nếu có reset chưa được xử lý.
4. Mẫu số là yêu cầu, lần thử, công việc hay người dùng. Một công việc có ba lần thử vẫn có thể chỉ là một công việc bị ảnh hưởng.
5. Nhãn phân nhóm: chức năng, phiên bản ứng dụng, bản cấu hình, bộ phụ thuộc và loại dữ liệu đầu vào đã được khái quát hóa.

Nếu không có cùng phạm vi, hãy viết “chưa so sánh được”, không cố tạo ra một tỷ lệ chính xác giả tạo. Khi bộ dữ liệu thiếu mẫu hoặc nhãn, điều đúng cần làm là đánh dấu giới hạn và chuyển yêu cầu bổ sung bản xuất phù hợp cho người sở hữu dữ liệu.

### 2.2. Đo lỗi đúng mẫu số

Với số đếm trong cùng một cửa sổ:

```text
Tỷ lệ lỗi = số yêu cầu thất bại / tổng số yêu cầu × 100%
Tỷ lệ gộp = tổng số lỗi các nhóm / tổng số yêu cầu các nhóm × 100%
```

Không lấy trung bình các phần trăm nhóm có kích thước khác nhau. Phân biệt thêm:

- Tỷ lệ HTTP 5xx là một chỉ báo kỹ thuật, không tự bao quát mọi thất bại nghiệp vụ.
- Số lần ghi log ERROR không nhất thiết là số yêu cầu thất bại.
- Tỷ lệ thấp trong nhóm rất ít mẫu chưa đủ để kết luận nhóm đó ổn định.
- Khoảng trống metric là thiếu quan sát, không mặc nhiên là không có lỗi.

### 2.3. Đọc độ trễ nhưng không để nó lấn át lỗi

p95 là phân vị 95 của tập thời lượng được đo, không phải thời gian trung bình và cũng không phải giới hạn tối đa. Luôn hỏi p95 tính trên mọi yêu cầu hay chỉ trên yêu cầu thành công. Lỗi kết thúc sớm có thể làm độ trễ nhìn vẫn tốt dù trải nghiệm xấu đi.

Không cộng hoặc lấy trung bình các p95 của nhiều nhóm để tạo p95 toàn dịch vụ. Cần phân phối gốc hoặc dạng phân phối có thể gộp; tài liệu Prometheus cũng phân biệt histogram với các phân vị đã tính sẵn của summary và cảnh báo việc lấy trung bình các phân vị. Bài này chỉ đọc các p95 đã xuất riêng, không suy ra p95 gộp từ chúng. [Prometheus: Histograms and summaries](https://prometheus.io/docs/practices/histograms/)

## 3. Ca minh họa: lỗi xem trước báo cáo sau bản phát hành

### 3.1. Bối cảnh và hợp đồng nghiệp vụ

`preview-lab` là ứng dụng web Python 3.13 dùng giao diện ASGI trong bộ dữ liệu tổng hợp. Có hai chức năng được thống kê: `preview` tạo bản xem trước và `list` liệt kê báo cáo. Đây chỉ là nhãn chức năng, không phải địa chỉ để truy cập.

Đặc tả đã lưu quy định:

- Trường `subtitle` là tùy chọn; không có giá trị là đầu vào hợp lệ.
- Bản cấu hình `cfg17` đặt `COMPACT_RENDER` ở dạng **chuỗi** `"false"`, với ý định dùng bộ dựng `legacy`.
- Bộ dựng `compact` chưa được chấp thuận làm mặc định cho nhóm báo cáo này.
- Hai bản ứng dụng cùng dùng `cfg17` và cùng phiên bản lược đồ dữ liệu. Bộ hồ sơ phát hành ghi nhận không có thay đổi lược đồ trong khoảng đang xét.
- Bài không cung cấp bản chụp dữ liệu nghiệp vụ; không cần nội dung báo cáo để phân loại lỗi.

Các cửa sổ bên dưới thuộc ngày giả định `2025-04-08`. Bản xuất chốt lúc `10:12Z`, chứa đầy đủ số đếm đến `10:10Z`; chưa có số liệu sau đó. Các thống kê yêu cầu đã được khử trùng theo mã yêu cầu và không có retry tự động trong tập này. Log minh họa chỉ là trích đoạn, không dùng thay cho các tổng số đếm.

### 3.2. Lịch sử thay đổi đã lưu

| Thời điểm UTC | Bản ghi thay đổi | Ý nghĩa khi triage |
| --- | --- | --- |
| 09:50 | `r41` đang phục vụ; `cfg17`; bộ phụ thuộc `deps8` | Mốc nền trước thay đổi |
| 09:58 | Hồ sơ `r42` được chốt | Có hai thay đổi trong cùng bản phát hành |
| 10:00 | Bắt đầu nhóm triển khai giới hạn `r42`; `r41` vẫn hoạt động | Tạo được so sánh hai nhóm trong cùng thời gian |
| 10:02 | Metric đã lưu bắt đầu cho thấy lỗi `preview` tăng | Đây là lúc quan sát từ metric, không phải bằng chứng lỗi đầu tiên tuyệt đối |
| 10:04 | Cảnh báo về tỷ lệ lỗi được ghi nhận | Cảnh báo trễ hơn lúc metric bắt đầu lệch |
| 10:10 | Kết thúc cửa sổ thống kê | Chưa có kết quả phục hồi |

Hồ sơ thay đổi `r41 → r42` ghi đúng hai mục:

| Thành phần | `r41` | `r42` |
| --- | --- | --- |
| Quy tắc đọc cờ `COMPACT_RENDER` | Hàm nội bộ đọc tường minh chuỗi `true/false`; chuỗi khác bị từ chối | Đổi thành biểu thức `bool(raw_compact)` |
| Phụ thuộc nội bộ hư cấu `layout-helper` | `1.6`, thuộc `deps8` | `1.7`, thuộc `deps9` |

Các số phiên bản của `layout-helper` chỉ định danh bản trong tình huống. Không có khẳng định nào về một thư viện công khai có tên tương tự. Bản xuất không chứa báo cáo kiểm thử đối chiếu riêng từng thay đổi.

### 3.3. Metric đã chuẩn hóa

Bảng dưới là **số yêu cầu trong từng cửa sổ**, không phải giá trị bộ đếm tích lũy. p95 tính riêng trên tất cả yêu cầu của từng hàng, gồm cả thành công và thất bại.

| Cửa sổ UTC | Chức năng | Bản ứng dụng | Tổng yêu cầu | HTTP 5xx | p95 (ms) |
| --- | --- | --- | ---: | ---: | ---: |
| 09:50–10:00 | `preview` | `r41` | 5.000 | 5 | 210 |
| 09:50–10:00 | `list` | `r41` | 3.000 | 3 | 90 |
| 10:00–10:10 | `preview` | `r41` | 4.000 | 4 | 212 |
| 10:00–10:10 | `preview` | `r42` | 1.000 | 120 | 218 |
| 10:00–10:10 | `list` | `r41` | 2.400 | 2 | 91 |
| 10:00–10:10 | `list` | `r42` | 600 | 1 | 92 |

Bản tóm tắt theo loại đầu vào cũng đã được cung cấp, không cần xem nội dung yêu cầu:

| Cùng cửa sổ 10:00–10:10, chức năng `preview` | `subtitle` vắng giá trị: tổng / 5xx | `subtitle` có giá trị: tổng / 5xx |
| --- | ---: | ---: |
| `r41` | 480 / 0 | 3.520 / 4 |
| `r42` | 120 / 120 | 880 / 0 |

Hai nhóm đều có 12% yêu cầu vắng `subtitle`. Đây là một yếu tố đã kiểm soát được khi so sánh; không có nghĩa mọi đặc tính đầu vào khác đều giống nhau.

### 3.4. Trích đoạn log đã lưu

`request_id` và `runtime_ref` dưới đây là mã tổng hợp. `runtime_ref` nối log lúc khởi tạo với yêu cầu do cùng một phiên bản tiến trình xử lý. Các trường `event`, `app_rev`, `cfg_rev` và `deps_rev` là quy ước log của ứng dụng minh họa, không phải trường tự động có sẵn trong Python.

```text
2025-04-08T09:50:01Z INFO event=config_loaded runtime_ref=sim-a app_rev=r41 cfg_rev=cfg17 deps_rev=deps8 compact_raw="false" compact_enabled=false
2025-04-08T10:00:01Z INFO event=config_loaded runtime_ref=sim-b app_rev=r42 cfg_rev=cfg17 deps_rev=deps9 compact_raw="false" compact_enabled=true
2025-04-08T10:03:11Z INFO event=render_selected request_id=sim-101 runtime_ref=sim-b app_rev=r42 renderer=compact subtitle_present=false
2025-04-08T10:03:11Z ERROR event=preview_failed request_id=sim-101 runtime_ref=sim-b exception=AttributeError source=compact_renderer:88 expression="subtitle.strip()" message="'NoneType' object has no attribute 'strip'"
2025-04-08T10:03:11Z INFO event=request_finished request_id=sim-101 runtime_ref=sim-b feature=preview status=500 duration_ms=34
2025-04-08T10:03:12Z INFO event=render_selected request_id=sim-102 runtime_ref=sim-a app_rev=r41 renderer=legacy subtitle_present=false
2025-04-08T10:03:12Z INFO event=request_finished request_id=sim-102 runtime_ref=sim-a feature=preview status=200 duration_ms=148
```

Bản tổng hợp log đầy đủ trong hồ sơ cho biết 120 yêu cầu `preview` lỗi của `r42` đều có cùng nhóm lỗi `AttributeError` tại `compact_renderer:88`, đều chọn `compact` và đều vắng `subtitle`. Bốn lỗi nền của `r41` thuộc một nhóm lỗi khác, chưa được phân tích trong ca này. Không suy ra chúng có chung nguyên nhân với `r42`.

## 4. Đi từ dữ kiện đến giả thuyết, không nhảy đến kết luận

### 4.1. Tính mức ảnh hưởng

Từ bảng metric:

```text
preview trước phát hành: 5 / 5.000 × 100% = 0,10%
preview r41 đồng thời:   4 / 4.000 × 100% = 0,10%
preview r42 đồng thời: 120 / 1.000 × 100% = 12,00%
preview gộp sau đó:    124 / 5.000 × 100% = 2,48%
Toàn bộ hai chức năng: 127 / 8.000 × 100% = 1,5875% ≈ 1,59%
```

Nếu lấy `(0,10% + 12,00%) / 2 = 6,05%`, ta sẽ báo sai tỷ lệ lỗi `preview` gộp vì hai nhóm có số yêu cầu khác nhau. Nếu chỉ nhìn tỷ lệ 1,59% của toàn bộ ứng dụng, ta lại che khuất nhóm `preview/r42` đang lỗi 12%.

Phát biểu triệu chứng có căn cứ:

> Trong 10:00–10:10 UTC, chức năng xem trước có 124/5.000 yêu cầu trả 5xx. Nhóm `r42` có 120/1.000 lỗi, so với 4/4.000 của `r41` cùng thời gian. Trong hồ sơ, lỗi mới tập trung ở báo cáo không có phụ đề. Chưa có dữ liệu sau 10:10 UTC.

Không chuyển “120 yêu cầu lỗi” thành “120 người dùng lỗi”: bộ dữ liệu không có số người dùng duy nhất. Tương tự, tỷ lệ 120 lần mức nền là một mô tả tỷ số trong mẫu, không phải dự báo chính xác cho mọi lưu lượng tương lai.

### 4.2. Đọc log theo chuỗi sự kiện

Với `sim-101`, thứ tự có ích là:

```text
runtime sim-b: nhận cfg17, giá trị hiệu lực compact=true
    → yêu cầu sim-101: chọn compact, subtitle vắng giá trị
    → thao tác subtitle.strip() phát sinh AttributeError
    → yêu cầu kết thúc với status=500
```

Đây là **chuỗi liên kết trong hồ sơ**, không phải lời mời tái hiện trên dịch vụ. `AttributeError` giải thích điểm thất bại trực tiếp. Nó chưa giải thích tại sao bộ dựng đó được chọn khi cấu hình có ý định tắt cờ.

Một traceback đầy đủ có thể giúp đọc đường gọi và chuỗi exception, nhưng vẫn phải đặt trong ngữ cảnh yêu cầu và phiên bản. Không dừng ở dòng thư viện cuối cùng rồi quy trách nhiệm cho toàn bộ thư viện. Với Python 3.13, `Logger.exception()` ghi ở mức ERROR và thêm thông tin exception; tài liệu quy định dùng phương thức này trong khối xử lý exception. Đây là kiến thức để đánh giá thiết kế log, không phải yêu cầu bật ghi log mới trong bài. [Python 3.13: Logger.exception](https://docs.python.org/3.13/library/logging.html#logging.Logger.exception)

Một lỗi có thể được ghi ở nhiều lớp. Python logging còn có cơ chế truyền bản ghi lên các logger tổ tiên; việc gắn handler ở nhiều cấp có thể làm cùng bản ghi xuất hiện nhiều lần. Vì vậy, khi tổng hợp hồ sơ, cần phân biệt số sự kiện log với số yêu cầu duy nhất. [Python 3.13: Logger.propagate](https://docs.python.org/3.13/library/logging.html#logging.Logger.propagate)

### 4.3. Giải thích cơ chế cấu hình bằng ngữ nghĩa Python

Theo quy tắc truth value của Python 3.13, chuỗi rỗng được xem là false; chuỗi không rỗng như `"false"` được xem là true. Vì vậy `bool(raw_compact)` không phải phép phân tích ý nghĩa văn bản `true/false`. [Python 3.13: Truth Value Testing](https://docs.python.org/3.13/library/stdtypes.html#truth-value-testing)

| Giá trị đầu vào trong hồ sơ | Kiểu dữ liệu | Quy tắc cũ của ứng dụng | Quy tắc mới trong `r42` |
| --- | --- | --- | --- |
| `"false"` | Chuỗi không rỗng | Boolean false | Boolean true |
| `"true"` | Chuỗi không rỗng | Boolean true | Boolean true |
| Chuỗi khác ngoài hai giá trị hợp lệ | Chuỗi | Từ chối theo hợp đồng cấu hình | Có thể bị xem là true nếu không rỗng |

Phân tích tĩnh giải thích được vì sao **cùng `cfg17` nhưng giá trị hiệu lực khác nhau**. Thông tin đó mạnh hơn việc chỉ thấy hai mốc thời gian gần nhau. Số hiệu cấu hình không đổi không bảo đảm ý nghĩa cấu hình không đổi khi mã đọc nó đã đổi.

Chuỗi nguyên nhân được hỗ trợ mạnh nhất hiện tại:

```text
thay đổi cách đọc cờ ở r42
    → chuỗi "false" bị hiểu thành true
    → chọn nhánh compact ngoài ý định
    → nhánh compact gọi strip trên subtitle=None
    → một nhóm đầu vào hợp lệ trả 500
```

Cần phân biệt ba lớp: thay đổi kích hoạt là cách đọc cờ; lỗi trực tiếp là xử lý giá trị tùy chọn trong nhánh `compact`; điều kiện dữ liệu là `subtitle` vắng giá trị theo hợp đồng. Không gọi dữ liệu người dùng “sai” khi nó vẫn đúng đặc tả.

### 4.4. Lập bảng giả thuyết cạnh tranh

| Giả thuyết | Bằng chứng ủng hộ | Giới hạn hoặc bằng chứng ngược | Kết luận hiện thời |
| --- | --- | --- | --- |
| Cách đọc cờ làm bật nhầm `compact` | Snapshot mã, cấu hình thô và hiệu lực khớp cơ chế; lỗi nằm ở nhánh được bật | Chưa có kết quả đối chiếu tách riêng thay đổi | Giả thuyết dẫn đầu, cơ chế có căn cứ mạnh |
| Nâng `layout-helper` gây hồi quy | Cùng xuất hiện trong `r42`; có khả năng liên quan dựng báo cáo | Chưa có bằng chứng trực tiếp về thay đổi hành vi của gói; mã đọc cờ đã giải thích được việc chọn nhánh | Chưa loại trừ tương tác, chưa đủ để quy lỗi riêng cho gói |
| Đầu vào vắng `subtitle` không hợp lệ | Các lỗi mới đều có điều kiện này | Đặc tả cho phép; `r41` xử lý 480 yêu cầu loại này không có 5xx trong cửa sổ | Không phù hợp để coi là nguyên nhân do người dùng |
| Mọi chức năng của ứng dụng đều lỗi tương tự | Có cảnh báo tỷ lệ lỗi tổng | `list` không có mức tăng giống `preview/r42`; `r41` vẫn gần nền | Không được dữ liệu hiện có hỗ trợ |

Từ “chưa loại trừ” không có nghĩa hai giả thuyết mạnh ngang nhau. Nó chỉ ghi lại giới hạn của kết luận. Tách mức tin cậy khỏi mức ảnh hưởng: chưa biết hết nguyên nhân vẫn có thể có đủ bằng chứng đề nghị dừng mở rộng một bản phát hành.

## 5. Tương quan, cơ chế và bằng chứng đối chiếu

“Sau triển khai thì lỗi tăng” là **tương quan theo thời gian**. Nó giúp khoanh vùng nhưng chưa tách được hai thay đổi đi cùng nhau. Một kết luận nhân quả đáng tin cần nhiều mảnh ghép:

1. **Thứ tự thời gian:** điều kiện nghi ngờ xuất hiện trước kết quả lỗi, có xét độ trễ thu thập.
2. **Phạm vi phù hợp:** lỗi tập trung ở nhóm thực sự có thay đổi, không chỉ biểu đồ toàn cục.
3. **Cơ chế cụ thể:** có đường nối từ thay đổi đến hành vi, không chỉ cùng xuất hiện.
4. **Đối chiếu hợp lệ:** nhóm hoặc báo cáo kiểm chứng đã có giúp phân biệt các nguyên nhân cạnh tranh.
5. **Khả năng phản bác:** chỉ rõ dữ kiện nào, nếu xuất hiện, sẽ khiến phải đổi nhận định.

Trong ca này, so sánh cùng cửa sổ giảm ảnh hưởng của khác biệt theo thời gian. Hai nhóm có cùng tỷ lệ vắng phụ đề giảm một khác biệt về cơ cấu đầu vào. Tuy nhiên `r41` và `r42` vẫn khác cả mã lẫn phụ thuộc, và không có bảo đảm rằng mọi đặc tính khác đã được cân bằng. Không gọi đây là thí nghiệm ngẫu nhiên đã chứng minh tuyệt đối.

Ví dụ dữ kiện có thể làm thay đổi nhận định: một bản ghi đáng tin cho thấy yêu cầu `r42` vẫn chọn `legacy` nhưng phát sinh cùng lỗi tại cùng vị trí, hoặc bản đối chiếu độc lập cho thấy cùng quy tắc đọc cờ mà chỉ đổi phụ thuộc đã làm sai kết quả. Khi đó cần xem lại phạm vi cơ chế thay vì bỏ qua bằng chứng trái chiều.

Nếu hồ sơ chưa có kiểm chứng tách biến, đầu ra hợp lệ là một **yêu cầu bổ sung bằng chứng**, chẳng hạn báo cáo kiểm thử hồi quy đã được người phụ trách chuẩn bị cho đúng tổ hợp mã, cấu hình và bộ phụ thuộc. Trong bài không tự chạy kiểm thử, cài gói, đổi phiên bản hoặc tái phát yêu cầu. Không bịa ra kết quả đối chiếu chưa tồn tại.

## 6. Giữ an toàn khi chưa có kết luận cuối cùng

### 6.1. Tách đề xuất khỏi thao tác

Với hồ sơ trên, đề xuất hợp lý đầu tiên là **chưa mở rộng `r42` và chuyển thông tin cho người phụ trách bản phát hành**. Đây không phải tuyên bố rằng việc giữ triển khai đã được thực hiện. Người phân tích chỉ lập phiếu quyết định trong phạm vi bài học.

| Phương án để người có thẩm quyền xem xét | Điều kiện cần biết trước khi duyệt | Vì sao không tự làm |
| --- | --- | --- |
| Giữ mở rộng bản phát hành | Người chịu trách nhiệm, phạm vi nhóm hiện tại, tác động của việc giữ | Cần phối hợp trạng thái triển khai, không chỉ sửa một ghi chú |
| Xem xét trở về bản đã biết tốt | Artifact cũ có sẵn; tương thích dữ liệu, cấu hình, công việc đang xử lý; có kế hoạch và tiêu chí xác nhận | Đổi bản có thể ảnh hưởng tác vụ đang chạy, không mặc nhiên an toàn |
| Sửa cờ hoặc cách đọc cờ | Có hợp đồng kiểu rõ ràng; biết giá trị hiệu lực sau sửa; có đánh giá thay đổi và bằng chứng phù hợp | Đổi chuỗi thành giá trị khác để “ép chạy” có thể che lỗi parser |
| Hạ riêng phụ thuộc | Có bằng chứng gói liên quan; tổ hợp phụ thuộc được chấp thuận; có bản dựng xác định | Hồ sơ hiện tại chưa quy nguyên nhân riêng cho gói |

Không tăng retry, tăng timeout, bỏ validation, khởi động lại hàng loạt hoặc sửa trực tiếp môi trường chỉ để thử vận may. Những thay đổi đó có thể tăng tác dụng phụ, thay đổi bằng chứng và làm khó phân biệt nguyên nhân. Không xóa log hoặc che giấu lỗi để biểu đồ trông bình thường.

### 6.2. Khi nào dừng phân tích và chuyển cấp

Giữ nguyên hiện trạng trong phạm vi được giao, ghi phần chưa biết và chuyển người phụ trách khi:

- Thiếu quyền quyết định hoặc chưa rõ ai chịu trách nhiệm cho phương án phục hồi.
- Không xác định được artifact, cấu hình hiệu lực hoặc tính tương thích dữ liệu của bản dự kiến dùng lại.
- Log và metric mâu thuẫn về thời gian, phiên bản, mẫu số hoặc mức lấy mẫu.
- Có dấu hiệu công việc bị xử lý trùng, dữ liệu không nhất quán hoặc ảnh hưởng vượt nhóm đã khoanh vùng.
- Cần dữ liệu nằm ngoài hồ sơ đã cho hoặc phát hiện nội dung không thuộc phạm vi sự cố vận hành thông thường.

Chuyển cấp không phải gửi toàn bộ log thô cho mọi người. Gói bàn giao nên chứa phạm vi, số liệu, mã bằng chứng tổng hợp, giả thuyết dẫn đầu, giới hạn, phương án đề nghị và quyết định cần người nhận đưa ra. Chỉ chia sẻ với người được phép xem; không đưa thông tin xác thực hoặc nội dung người dùng vào ghi chú.

### 6.3. Không tuyên bố phục hồi trước bằng chứng

Dù một phương án đã được duyệt hoặc có người báo đã thay đổi, vẫn cần phân biệt:

```text
Đề xuất → Được duyệt → Đã được thực hiện → Có bằng chứng hiệu quả → Đủ điều kiện đóng
```

Ca này dừng ở bản chụp `10:12Z`, nên **chưa xác nhận phục hồi**. Khi người sở hữu cung cấp bản xuất tiếp theo, tiêu chí đánh giá cần giữ cùng định nghĩa lỗi, có đủ mẫu của cả nhóm vắng và có phụ đề, so với mức nền hoặc mục tiêu đã thống nhất, đồng thời không xuất hiện lỗi mới hoặc tác dụng phụ. Không chỉ xem một phút không có log ERROR, và không dùng việc không còn yêu cầu vào nhánh lỗi làm bằng chứng chức năng đó đã hoạt động tốt.

## Sản phẩm mẫu: ghi chú bàn giao đã điền

Đây là đầu ra đầu-cuối của ca ở mục 3: đầu vào gồm hợp đồng `subtitle` tùy chọn, bản chụp `cfg17`, hai thay đổi trong `r42`, bảng metric và log đã lưu. Sau các bước chuẩn hóa, nối sự kiện, xếp hạng giả thuyết và kiểm tra điều kiện chuyển cấp ở mục 4–6, sản phẩm là ghi chú quyết định dưới đây; không phải mã để thực thi hay biên bản xác nhận một thao tác đã xảy ra.

```text
Vấn đề: lỗi xem trước báo cáo tăng sau khi xuất hiện nhóm r42.
Phạm vi dữ liệu: bản xuất tổng hợp chốt 10:12Z ngày 2025-04-08;
đầy đủ số đếm đến 10:10Z, chưa có dữ liệu sau đó.

Ảnh hưởng trong 10:00–10:10 UTC:
- preview/r42: 120/1.000 yêu cầu trả 5xx (12%).
- preview/r41 cùng cửa sổ: 4/4.000 (0,10%).
- preview gộp: 124/5.000 (2,48%).
- Không có số người dùng duy nhất; chưa kết luận mọi chức năng đều lỗi.

Bằng chứng chính:
- cfg17 có chuỗi COMPACT_RENDER="false" ở cả hai bản.
- r42 ghi compact_enabled=true; r41 ghi false.
- Snapshot thay đổi cho thấy r42 dùng bool(raw_compact).
- 120 lỗi mới chọn compact và vắng subtitle, là điều kiện đầu vào hợp lệ.

Nhận định:
- Dẫn đầu: parser cờ bật nhầm nhánh compact; nhánh này xử lý sai None.
- Nâng layout-helper đi cùng bản phát hành, chưa có bằng chứng quy lỗi riêng.
- Chưa có kiểm chứng tách hai thay đổi; chưa xác nhận phục hồi.

Đề nghị quyết định:
- Người phụ trách bản phát hành xem xét giữ mở rộng r42.
- Đánh giá phương án phục hồi theo quy trình đã duyệt và tính tương thích.
- Bổ sung báo cáo đối chiếu phù hợp; không đề nghị thử trên dịch vụ thật.

Trạng thái: ghi chú phân tích, không có thao tác thay đổi nào được thực hiện.
```

**Ba lựa chọn thiết kế của sản phẩm:**

1. Ghi cả `120/1.000` và `4/4.000` trong cùng cửa sổ thay vì chỉ tỷ lệ tổng: người tiếp nhận thấy nhóm mới lệch nền mà không nhầm số yêu cầu với số người dùng.
2. Tách bằng chứng, nhận định và đề nghị quyết định thành các phần riêng: chuỗi `"false"`, giá trị hiệu lực và vị trí lỗi hỗ trợ cơ chế parser, nhưng không biến giả thuyết thành một thao tác đã được duyệt.
3. Giữ mốc chốt dữ liệu và câu “chưa xác nhận phục hồi”: ghi chú vẫn đúng ngay cả khi chưa có bản xuất tiếp theo, tránh đóng sự cố chỉ vì đã có lời giải thích hợp lý.

**Nhánh ngoại lệ:** nếu bản xuất bổ sung thiếu nhãn phiên bản hoặc dùng cửa sổ khác, không ghép số đó vào bảng hiện tại và không dùng nó để xác nhận phục hồi. Giữ kết luận trong phạm vi dữ liệu đến `10:10Z`, ghi rõ phần thiếu và đề nghị người sở hữu cung cấp bản xuất có thể đối chiếu; mọi đề nghị giữ triển khai vẫn cần người có thẩm quyền quyết định.

Khi dùng mẫu cho tình huống khác, điền người chịu trách nhiệm và thời điểm cập nhật đã thực sự thống nhất. Không tự gán người, hẹn mốc hoặc báo “đã giữ triển khai” chỉ vì đó là khuyến nghị của mình.

## 7. Áp dụng cho các dạng ứng dụng Python khác

| Loại ứng dụng | Triệu chứng có ích | Bằng chứng tĩnh cần nối với nhau |
| --- | --- | --- |
| Công cụ dòng lệnh | Tệp kết quả thiếu, lần chạy kết thúc lỗi, thời lượng tăng | Báo cáo kết quả đã lưu, mã lần chạy, phiên bản công cụ, cấu hình và bộ phụ thuộc |
| API hoặc web WSGI/ASGI | Một chức năng trả lỗi hoặc sai kết quả | Tổng yêu cầu theo chức năng/bản, mã tương quan, exception, cấu hình hiệu lực |
| Tác vụ nền | Công việc thất bại, kết quả đến trễ, lần thử tăng | Số công việc duy nhất, số lần thử, thời gian chờ so với thời gian xử lý, bản worker |
| Chức năng liên quan cơ sở dữ liệu | Một thao tác không hoàn tất hoặc kết quả không nhất quán | Báo cáo ứng dụng đã có, nhóm lỗi đã khái quát, lịch sử thay đổi lược đồ và mã |

Ở tác vụ nền, nhiều lần thử không được gộp thành nhiều người dùng bị ảnh hưởng. Ở ứng dụng CLI, thành công của một lần chạy không đại diện cho mọi loại đầu vào. Với phụ thuộc, cần phân biệt phiên bản được khai báo, bộ phụ thuộc đã khóa, artifact đã dựng và phiên bản được ghi nhận trong hồ sơ lần chạy. Chỉ biết nội dung tệp khai báo chưa đủ để biết chính xác tổ hợp thực tế.

Các nguyên tắc này không yêu cầu kiểm tra máy chủ hoặc kết nối cơ sở dữ liệu trong bài. Nếu hồ sơ chưa đủ định danh tổ hợp đang gặp lỗi, hãy ghi thiếu bằng chứng và chuyển cho người sở hữu cung cấp bản xuất được phép.

## Lỗi thường gặp và cách sửa

| Lập luận dễ sai | Vấn đề | Cách viết có căn cứ hơn |
| --- | --- | --- |
| “Gói vừa nâng nên gói chắc chắn lỗi” | Hai thay đổi đang bị trộn | “Phụ thuộc là ứng viên; thay đổi parser có cơ chế trực tiếp hơn”; nối snapshot parser với cấu hình hiệu lực trước khi quy lỗi riêng cho gói |
| “p95 vẫn 218 ms nên dịch vụ ổn” | Bỏ qua tỷ lệ lỗi 12% của nhóm | “Độ trễ và tỷ lệ lỗi đo hai khía cạnh khác nhau”; ghi cả 218 ms và 120/1.000 lỗi cho đúng nhóm trong cùng cửa sổ |
| “Có 240 dòng ERROR tức 240 yêu cầu lỗi” | Có thể lặp sự kiện hoặc lặp handler | “Dùng số yêu cầu duy nhất từ nguồn có định nghĩa rõ” |
| “Cấu hình không đổi nên loại trừ cấu hình” | Mã đọc cấu hình có thể đổi nghĩa | “So cả giá trị thô, kiểu, quy tắc đọc và giá trị hiệu lực” |
| “Không có log thì không có lỗi” | Có thể thiếu thu thập hoặc lấy mẫu | “Không đủ quan sát để kết luận”; ghi cửa sổ hoặc nguồn còn thiếu và đề nghị bản xuất phù hợp trước khi so sánh |
| “Quay về bản cũ luôn an toàn” | Bỏ qua lược đồ, tác vụ và tương thích | “Chỉ đề nghị sau khi kiểm tra điều kiện qua hồ sơ và được duyệt” |
| “Đã tìm ra nguyên nhân nên đã xong” | Chưa có bằng chứng giảm ảnh hưởng | “Chẩn đoán, thực hiện và xác nhận kết quả là các trạng thái riêng”; chỉ ghi đóng khi có bản xuất sau thay đổi đáp ứng tiêu chí ở mục 6.3 |

## Bài thực hành

Chỉ dùng dữ liệu trong bài, không tạo dữ liệu đo mới và không chạy bất kỳ mã hay lệnh nào.

### Đề bài

1. Viết hai câu mô tả triệu chứng, có thời gian, phạm vi và mẫu số. Không nêu nguyên nhân như một sự thật đã xác nhận.
2. Tính tỷ lệ lỗi của toàn bộ hai chức năng trước và sau phát hành. Nêu vì sao tỷ lệ toàn bộ không đủ để quyết định `preview/r42` có đáng lo hay không.
3. Phân loại các câu sau thành **quan sát**, **suy luận có căn cứ** hoặc **chưa được chứng minh**:
   - a. `r42` ghi nhận cờ `compact_enabled=true` dù chuỗi thô là `"false"`.
   - b. Cách đọc cờ mới là lời giải thích dẫn đầu cho việc chọn nhánh ngoài ý định.
   - c. `layout-helper 1.7` chắc chắn có lỗi.
   - d. Hệ thống đã phục hồi sau `10:10Z`.
4. Giả sử một ghi chú chỉ nói “hạ riêng gói phụ thuộc thì hết lỗi” nhưng không có thời gian, số mẫu, nhãn phiên bản hoặc trạng thái cấu hình. Có thể coi đây là chứng minh nhân quả không? Cần ghi lại điều gì trước khi dựa vào ghi chú?
5. Với ba giả thuyết parser, phụ thuộc và đầu vào không hợp lệ, chọn giả thuyết dẫn đầu; nêu một giới hạn còn lại. Đề nghị một quyết định an toàn và một bằng chứng cần bổ sung, không đưa hướng dẫn thao tác trên hệ thống.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

### Gợi ý tự đối chiếu

1. Một câu tốt chứa `10:00–10:10 UTC`, `preview`, `124/5.000` và phân nhóm `r42: 120/1.000` so với `r41: 4/4.000`. Câu thứ hai nên nói dữ liệu chốt đến `10:10Z`, chưa xác nhận nguyên nhân cuối cùng hoặc phục hồi. Không gọi mọi người dùng bị ảnh hưởng.
2. Trước: `(5 + 3) / (5.000 + 3.000) = 0,10%`. Sau: `(4 + 120 + 2 + 1) / (4.000 + 1.000 + 2.400 + 600) ≈ 1,59%`. Nhóm `preview/r42` có 12%, bị pha loãng trong tổng thể.
3. a là quan sát từ log; b là suy luận được hỗ trợ bởi ngữ nghĩa kiểu dữ liệu, snapshot mã và đường lỗi; c và d chưa được chứng minh. Không biến mức tin cậy cao của b thành bằng chứng phục hồi.
4. Chưa đủ. Cần biết trước/sau là cửa sổ nào, số lỗi/tổng mẫu, nhóm đầu vào, bản mã, cấu hình hiệu lực, bộ phụ thuộc, các thay đổi đồng thời và nguồn xác nhận. Sự cải thiện sau một thao tác có thể là bằng chứng bổ sung, nhưng không tự tách được mọi yếu tố gây nhiễu.
5. Parser dẫn đầu vì giải thích được giá trị hiệu lực sai và đường lỗi. Giới hạn: mã và phụ thuộc cùng đổi, chưa có đối chiếu tách biến. Có thể đề nghị người phụ trách xem xét giữ mở rộng, đồng thời yêu cầu báo cáo đối chiếu đã được chuẩn bị cho đúng tổ hợp thay đổi.

</details>

## Câu hỏi tự kiểm tra

1. p95 của `preview/r42` là 218 ms. Vì sao không thể chỉ dùng số đó để kết luận chức năng đang ổn?
2. Phân biệt thời gian sự kiện và thời gian thu thập. Cảnh báo ghi lúc `10:04Z` có tự chứng minh lỗi bắt đầu lúc đó không?
3. Trong ca minh họa, `request_id` và `runtime_ref` đóng hai vai trò liên kết bằng chứng khác nhau thế nào?
4. Vì sao cùng nhãn `cfg17` chưa bảo đảm hai bản ứng dụng có cùng cấu hình hiệu lực?
5. Một đề nghị giữ mở rộng bản phát hành khác một biện pháp đã thực hiện và một kết quả đã được xác nhận ở điểm nào?

<details>
<summary>Đáp án gợi ý cho 5 câu hỏi tự kiểm tra</summary>

1. p95 mô tả phân vị của thời lượng, không phải tỷ lệ thành công. Ở đây nó tính cả yêu cầu thất bại; lỗi kết thúc sớm vẫn có thể giữ p95 gần nền trong khi 120/1.000 yêu cầu trả 5xx.
2. Thời gian sự kiện là lúc sự việc được ghi nhận tại nguồn; thời gian thu thập là lúc hệ thống nhận bản ghi và có thể đến trễ. `10:04Z` chỉ là mốc cảnh báo trong hồ sơ, trong khi metric đã lệch từ `10:02Z`; cả hai đều không xác lập chính xác lỗi đầu tiên tuyệt đối.
3. `request_id` nối các sự kiện trong cùng một yêu cầu; `runtime_ref` nối yêu cầu đó với bản ghi khởi tạo, cấu hình và bộ phụ thuộc của tiến trình tương ứng. Chỉ biết mã yêu cầu chưa đủ để gán đúng cấu hình hiệu lực nếu ứng dụng đang có nhiều bản cùng hoạt động.
4. Nhãn cấu hình nhận diện đầu vào thô nhưng không cố định cách mã diễn giải nó. `bool("false")` cho true vì đó là chuỗi không rỗng, nên thay parser có thể đổi nhánh được chọn mà không đổi `cfg17`.
5. Đề nghị là đầu vào cho quyết định của người có thẩm quyền, chưa chứng minh đã có thay đổi nào. Biện pháp đã thực hiện cần bằng chứng trạng thái thực hiện; kết quả đã xác nhận còn cần dữ liệu sau đó, đúng nhóm và đủ mẫu theo tiêu chí đã thống nhất. Tách ba trạng thái ngăn việc ghi nhận phục hồi sớm.

</details>

## Checklist nghiệm thu

- [ ] Ghi chức năng bị ảnh hưởng và cửa sổ UTC; không dùng mốc cảnh báo làm mốc lỗi đầu tiên khi chưa có bằng chứng.
- [ ] Ghi số lỗi cùng mẫu số và đơn vị; không đổi số yêu cầu thành số người dùng.
- [ ] Xác nhận số liệu là số đếm trong cửa sổ, không nhầm với bộ đếm tích lũy hoặc dữ liệu bị thiếu.
- [ ] Tính tỷ lệ gộp từ tổng số đếm; giữ phân nhóm `preview/r41` và `preview/r42` để không che hồi quy.
- [ ] Ghi rõ tập yêu cầu được dùng tính p95 và không dùng p95 thay bằng chứng về thành công.
- [ ] Nối sự kiện bằng `request_id`, `runtime_ref`, bản mã, cấu hình và bộ phụ thuộc trong hồ sơ được phép.
- [ ] Phân biệt cấu hình thô với hiệu lực; đánh giá `subtitle` vắng giá trị theo hợp đồng thay vì đổ lỗi cho đầu vào hợp lệ.
- [ ] Tách quan sát, giả thuyết dẫn đầu, giả thuyết cạnh tranh và phần chưa biết; ghi một dữ kiện có thể làm thay đổi nhận định.
- [ ] Ghi đề nghị giữ mở rộng hoặc phục hồi là chờ người có thẩm quyền; nêu điều kiện tương thích và bằng chứng còn thiếu.
- [ ] Chưa ghi đã phục hồi hoặc đã đóng khi thiếu bản xuất sau thay đổi; giữ đúng giới hạn chốt `10:12Z`, đủ số đếm đến `10:10Z` của ca này.
- [ ] Chỉ dùng hồ sơ tĩnh tổng hợp; không thực thi mã, thử dịch vụ, tạo tải, kiểm tra máy chủ hay đưa thông tin xác thực vào ghi chú.

## Tóm tắt

Bắt đầu từ tác động lên chức năng, chuẩn hóa số đo rồi nối log với đúng phiên bản và thay đổi. Dùng cơ chế cụ thể để xếp hạng giả thuyết, nhưng giữ rõ phần chưa biết. Trong ca này, thay đổi parser có lời giải thích mạnh hơn việc quy lỗi cho một phụ thuộc chỉ vì nó cùng được phát hành.

Đầu ra tốt của triage là một nhận định có bằng chứng, một giới hạn trung thực và một đề nghị quyết định an toàn. Nó không phải chuỗi thao tác thử trên hệ thống, cũng không phải tuyên bố đã phục hồi khi chưa có dữ liệu xác nhận.

## Tài liệu tham khảo

- [Python 3.13: Logger.exception](https://docs.python.org/3.13/library/logging.html#logging.Logger.exception): tra mức log và cách ghi thông tin exception để đọc đúng bằng chứng lỗi trong ứng dụng Python.
- [Python 3.13: Logger.propagate](https://docs.python.org/3.13/library/logging.html#logging.Logger.propagate): tra cơ chế truyền bản ghi lên logger tổ tiên, giải thích vì sao số dòng log có thể lớn hơn số yêu cầu lỗi.
- [Python 3.13: Truth Value Testing](https://docs.python.org/3.13/library/stdtypes.html#truth-value-testing): tra giá trị đúng/sai của chuỗi để phân biệt ép kiểu `bool` với diễn giải cờ cấu hình dạng văn bản.
- [Prometheus: Histograms and summaries](https://prometheus.io/docs/practices/histograms/): tra cách hiểu phân vị, histogram và summary, đặc biệt giới hạn khi tổng hợp các giá trị p95 đã tính sẵn.
