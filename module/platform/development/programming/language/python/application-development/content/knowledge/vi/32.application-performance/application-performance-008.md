# Điều chỉnh worker, thread và giới hạn tài nguyên theo số liệu

> **Trọng tâm bài học:** Chọn worker, thread và giới hạn tài nguyên từ hồ sơ chất lượng cùng ngân sách của toàn ứng dụng, thay vì chỉ dựa vào số lõi CPU. **Nguyên tắc cốt lõi:** Mỗi phép tính phải ghi đúng đơn vị, phạm vi và mọi chủ sở hữu tài nguyên cùng tồn tại khi phát hành; chỉ giữ phương án đồng thời đạt chất lượng và không vượt ngân sách.

## Mục tiêu học tập

- Phân biệt worker tiến trình, thread xử lý yêu cầu và task bất đồng bộ.
- Đọc bảng kết quả mà không đánh đồng CPU thấp với thiếu worker.
- Tính ngân sách bộ nhớ, kết nối cơ sở dữ liệu và mức đồng thời theo đúng phạm vi.
- Loại một cấu hình vượt giới hạn dù độ trễ của nó trông tốt.
- Ghi quyết định cấu hình có giả định, điều kiện chấp nhận và phương án quay lui.

Một ứng dụng Python có thể chậm dù CPU chưa cao, hoặc hết bộ nhớ dù mỗi yêu cầu chỉ dùng ít dữ liệu. Nguyên nhân thường nằm ở cách nhân tài nguyên: thêm worker tạo thêm tiến trình, thêm pool kết nối và thêm bộ nhớ riêng; thêm thread tạo thêm công việc đồng thời nhưng không tạo thêm năng lực của cơ sở dữ liệu.

Mục tiêu của bài này không phải tìm số worker lớn nhất. Mục tiêu là chọn cấu hình nhỏ, đủ đáp ứng yêu cầu chất lượng và nằm trong ngân sách của toàn hệ thống, kể cả lúc phát hành phiên bản mới.

Trong phạm vi xây dựng và phát hành ứng dụng Python, cách lập luận này áp dụng cho dịch vụ WSGI/ASGI, công cụ dòng lệnh có xử lý song song và tác vụ nền. Tuy nhiên, các con số và tên tùy chọn của từng loại bộ thực thi không được dùng thay thế cho nhau.

> **Phạm vi thực hành:** Chỉ phân tích phòng vệ cho ứng dụng do mình sở hữu hoặc được giao quản lý. Toàn bộ số liệu dưới đây là dữ liệu tổng hợp định sẵn để học trên giấy. Bài không yêu cầu chạy ứng dụng, tạo lưu lượng, thăm dò điểm nghẽn, mở kết nối hay làm cạn tài nguyên của bất kỳ hệ thống nào. Mã minh họa chỉ kiểm tra ngân sách tĩnh.

## 1. Bối cảnh và kiến thức cần có

Bạn nên biết tiến trình là gì, cách ứng dụng dùng pool kết nối, sự khác nhau giữa thời gian CPU và thời gian chờ I/O, cùng ý nghĩa của HTTP và phân vị độ trễ. Không cần một máy chủ đang chạy để làm bài.

## 2. Ba đơn vị đồng thời không giống nhau

### 2.1. Worker tiến trình

Trong bài này, `W` là số tiến trình worker phục vụ yêu cầu **trong một replica**. Một replica là một bản chạy ứng dụng độc lập, chẳng hạn một container. Tiến trình quản lý worker không tính vào `W`, nhưng bộ nhớ của nó vẫn phải được tính.

Gunicorn dùng mô hình pre-fork với tiến trình quản lý và các worker. Loại worker quyết định cách xử lý đồng thời; worker `sync` xử lý một yêu cầu tại một thời điểm. Không thể nhìn một mình số `workers` để suy ra toàn bộ năng lực phục vụ. Xem [mô hình worker của Gunicorn](https://gunicorn.org/design/).

Thêm tiến trình có thể giúp phân bố công việc CPU hoặc tách biệt trạng thái, nhưng cũng có thể nhân bản bộ nhớ ứng dụng, cache cục bộ, pool và công việc khởi tạo. Không mặc định rằng bộ nhớ của các worker được chia sẻ hoàn toàn. Một lịch chạy nền đặt trong bước khởi động cũng có nguy cơ chạy nhiều bản nếu thiết kế không tách vai trò.

### 2.2. Thread trong worker

`T` là số thread xử lý yêu cầu trong mỗi worker dạng threaded. Với mô hình `gthread` đơn giản và mỗi thread xử lý một yêu cầu, số vị trí xử lý danh nghĩa trong một replica là:

```text
C_slots = W × T
```

Đây là số vị trí xử lý, không phải số yêu cầu/giây và cũng không phải giới hạn mọi socket đang mở. Một thread đang chờ lấy kết nối cơ sở dữ liệu vẫn chiếm vị trí dù chưa làm được công việc hữu ích.

Theo tài liệu Gunicorn, tham số `threads` áp dụng cho `gthread`; đặt `threads > 1` với loại `sync` làm Gunicorn dùng `gthread`. Vì vậy, tăng thread không nhất thiết chỉ thay một con số trong cùng mô hình. Xem [tham số threads](https://gunicorn.org/reference/settings/#threads).

Với CPython có GIL, thread có thể hữu ích khi chờ I/O, nhưng nhiều thread không đồng nghĩa nhiều đoạn mã Python thuần chạy CPU song song trong cùng tiến trình. Python 3.13 có bản dựng free-threaded thử nghiệm; không suy rộng hành vi của bản dựng đó sang mọi môi trường Python. Xem [threading của Python 3.13](https://docs.python.org/3.13/library/threading.html#gil-and-performance-considerations).

Một thư viện native có thể có cách dùng CPU riêng. Vì thế, hồ sơ phát hành cần ghi cả bản dựng Python và những thư viện ảnh hưởng đến mô hình thực thi, không chỉ tên framework.

### 2.3. Task của ASGI và event loop

Một worker ASGI có thể quản lý nhiều task chờ I/O. Task không tương đương với thread của hệ điều hành. Task chờ vẫn giữ dữ liệu yêu cầu, trạng thái nghiệp vụ và có thể giữ kết nối.

Không dùng `W × T` để tính năng lực ASGI nếu `T` chỉ là một thread pool hỗ trợ. Cần tách:

- Task đang hoạt động trên event loop.
- Công việc đồng bộ được chuyển sang thread pool của framework hoặc ứng dụng.
- Kết nối đang mở, kể cả kết nối nhàn rỗi.
- Kết nối cơ sở dữ liệu đang được mượn.

Một hàm khai báo `async` nhưng thực hiện thao tác chặn trực tiếp vẫn có thể giữ event loop. Thêm worker không chứng minh rằng lỗi thiết kế đó đã được sửa.

Uvicorn có `--limit-concurrency` để giới hạn kết nối hoặc task đồng thời, và có thể trả HTTP 503 khi chạm ngưỡng. Đây không phải tên khác của số thread hay tốc độ yêu cầu. Xem [giới hạn tài nguyên của Uvicorn](https://uvicorn.dev/settings/#resource-limits).

## 3. Bắt đầu từ mục tiêu chất lượng, không từ công thức số lõi

Một yêu cầu cấu hình cần trả lời bốn câu:

1. Người dùng cần chất lượng nào: độ trễ, tỷ lệ lỗi và công việc hữu ích hoàn tất?
2. Đơn vị nào đang chờ: CPU, DB, pool, I/O hay hàng đợi của ứng dụng?
3. Giới hạn nào thuộc một worker, một replica và toàn bộ đội replica?
4. Trong lúc phát hành, tối đa có bao nhiêu bản chạy cùng tồn tại?

Không áp dụng máy móc công thức kiểu “số worker bằng một bội số của số lõi”. Số lõi của máy chủ vật lý có thể khác phần CPU mà container được phép sử dụng. Docker phân biệt hạn mức CPU với trọng số phân chia CPU; một giới hạn CPU không có nghĩa là được cấp độc quyền các lõi vật lý. Xem [ràng buộc CPU và bộ nhớ của Docker](https://docs.docker.com/engine/containers/resource_constraints/).

Ví dụ, một công cụ CLI chuyển đổi dữ liệu cần cân nhắc bộ nhớ của mỗi tiến trình và kích thước phần dữ liệu đang giữ. Một API cần thêm ngân sách kết nối và thời gian chờ. Một worker tác vụ nền cần tính công việc đang giữ và hành vi xử lý lại. Tên chung “worker” không làm các loại công việc có cùng giới hạn.

## 4. Đọc số liệu theo đúng mẫu số và phạm vi

### 4.1. Bộ chỉ số tối thiểu

| Nhóm | Cần phân biệt | Sai lầm thường gặp |
|---|---|---|
| Nhu cầu | Yêu cầu vào, yêu cầu được nhận, yêu cầu kết thúc | Chỉ xem số phản hồi thành công |
| Chất lượng | Tỷ lệ lỗi, timeout, p50/p95, công việc hữu ích/giây | Coi nhiều phản hồi lỗi là thông lượng tốt |
| CPU | CPU trung bình, phân vị, quota và thời gian bị hạn chế CPU | Thấy CPU máy chủ thấp rồi tăng worker |
| Bộ nhớ | Mức dùng cả replica, đỉnh khởi động, xu hướng qua thời gian | Lấy bộ nhớ một worker nhân mà bỏ chi phí chung |
| Hàng đợi | Số việc chờ, tuổi việc chờ, nơi chờ | Gộp mọi thời gian chờ thành “DB chậm” |
| Phụ thuộc | Thời gian lấy kết nối, thời gian truy vấn, số kết nối được mượn | Tăng pool trước khi biết đang chờ ở đâu |
| Vòng đời | Khởi động lại, lỗi cấp tài nguyên, thời gian đóng công việc | Chỉ nhìn giai đoạn chạy ổn định |

Các chỉ số này là nội dung cần có trong một hồ sơ quan sát được cấp sẵn, không phải yêu cầu truy cập hệ thống trong bài học này.

### 4.2. Phân vị không cộng trực tiếp được

p95 bằng 180 ms nghĩa là khoảng 95% mẫu trong tập tương ứng không vượt 180 ms, tùy quy tắc tính phân vị. Nó không có nghĩa mọi yêu cầu đều mất 180 ms.

Không cộng p95 lấy kết nối với p95 truy vấn và p95 phản hồi để suy ra p95 toàn tuyến: các mẫu chậm nhất của từng bước có thể thuộc các yêu cầu khác nhau. Tương tự, không lấy trung bình hai p95 của hai replica để gọi đó là p95 của toàn dịch vụ. Cần mẫu hoặc histogram có thể tổng hợp đúng cách.

Nếu p95 chỉ tính trên phản hồi thành công, phải đặt tỷ lệ lỗi cạnh nó. Một cấu hình từ chối nhiều yêu cầu có thể có p95 của phần thành công rất đẹp mà vẫn không đáp ứng mục tiêu.

### 4.3. Số đồng thời trung bình không phải số vị trí cần đặt

Với một ranh giới hệ thống ổn định và mẫu số nhất quán, quan hệ trung bình có dạng:

```text
L = λ × E[W_time]

L: số yêu cầu trung bình đang ở trong ranh giới đó
λ: số yêu cầu hoàn tất mỗi giây qua cùng ranh giới
E[W_time]: thời gian trung bình ở trong ranh giới, đơn vị giây
```

Ví dụ tổng hợp riêng: một replica kết thúc 10 yêu cầu/giây, thời gian trung bình trong ứng dụng là 0,12 giây, có tính đủ các loại kết quả và hàng đợi bên trong ranh giới. Khi đó `L = 1,2` yêu cầu.

Không suy ra rằng hai vị trí luôn đủ. Đây là trung bình, không phản ánh đầy đủ đuôi phân phối, công việc có thời gian dài hay lệch phân bố giữa worker. Cũng không thay thời gian trung bình bằng p95 rồi gọi kết quả là định luật về đồng thời cực đại.

## 5. Mô hình ngân sách tĩnh

Ký hiệu dùng trong phần còn lại:

| Ký hiệu | Ý nghĩa | Phạm vi |
|---|---|---|
| `R` | Số replica ở trạng thái thông thường | Toàn ứng dụng |
| `R_peak` | Số replica cùng tồn tại tối đa theo kế hoạch phát hành | Toàn ứng dụng |
| `W` | Worker tiến trình | Mỗi replica |
| `T` | Thread xử lý yêu cầu | Mỗi worker threaded |
| `P`, `O` | Kích thước pool DB và phần kết nối vượt pool được phép | Mỗi pool trong mỗi worker |
| `C_slots` | Vị trí xử lý danh nghĩa | Mỗi replica |
| `M_plan` | Bộ nhớ dự toán đã gồm dự phòng | Mỗi replica |

Sơ đồ dưới đây mô tả luồng xét hồ sơ tĩnh, không phải quy trình tạo lưu lượng hay thay đổi hệ thống:

```mermaid
flowchart TD
    A["Hồ sơ tổng hợp đã cấp"] --> B["Xác định đơn vị và phạm vi"]
    B --> C["Liệt kê nhóm tiến trình và pool cùng tồn tại"]
    C --> D["Tính RAM, DB và các giới hạn liên quan"]
    D --> E{"Đủ dữ kiện và trong ngân sách?"}
    E -->|Không| F["Loại phương án hoặc ghi rõ dữ kiện thiếu"]
    E -->|Có| G{"Đạt p95 và tỷ lệ lỗi?"}
    G -->|Không| F
    G -->|Có| H["Ghi lựa chọn và điều kiện phải tính lại"]
```

### 5.1. Bộ nhớ: luôn để phần dự phòng có tên

Với mô hình threaded đơn giản, dùng một dự toán bảo thủ:

```text
M_plan = M_common
       + W × M_worker
       + W × T × M_thread_increment
       + C_slots × M_request
       + M_reserve

Điều kiện: M_plan ≤ M_limit
```

- `M_common`: phần chung trong replica, kể cả tiến trình quản lý theo cách phân rã của mô hình.
- `M_worker`: phần riêng của mỗi worker sau khởi tạo.
- `M_thread_increment`: phần tăng thêm dự toán cho mỗi thread xử lý.
- `M_request`: phần dữ liệu bổ sung cho một yêu cầu đang xử lý.
- `M_reserve`: dự phòng cho biến động đã xác định, không phân bổ lại cho việc thường xuyên.

Các thành phần phải không trùng nhau. Nếu số đo bộ nhớ worker đã bao gồm thread và dữ liệu yêu cầu, không cộng nguyên những khoản đó lần thứ hai. Tổng RSS của các tiến trình cũng có thể đếm lặp trang dùng chung; cần phân biệt nó với số đo được dùng để thực thi giới hạn container.

Công thức là dự toán có giả định, không phải chứng minh rằng ứng dụng không thể hết bộ nhớ. Payload lớn hơn, cache tăng, nhiều việc nền hay hai thế hệ worker cùng tồn tại có thể làm giả định mất hiệu lực. Bài này dùng các khoản tăng thêm cố định để phân tích, không dùng kích thước stack ảo làm số bộ nhớ thực tế của mọi thread.

### 5.2. Pool DB: nhân theo tất cả chủ sở hữu

Giả sử mỗi worker có đúng một pool hữu hạn, không có DB proxy ghép kênh và không có pool ẩn:

```text
DB_web_peak = R_peak × W × (P + O)
DB_web_peak ≤ DB_budget_web
```

Với `QueuePool` của SQLAlchemy 2.0 và các giá trị hữu hạn phù hợp, số kết nối đồng thời tối đa là `pool_size + max_overflow`. Pool tạo kết nối khi cần, nên đây là trần dự toán, không phải số kết nối luôn mở. Kết nối pool không được dùng chung qua tiến trình fork. Xem [SQLAlchemy: Connection Pooling](https://docs.sqlalchemy.org/en/20/core/pooling.html).

Từ các đặc tính đó, bài học suy ra quy tắc lập ngân sách: mỗi chủ sở hữu pool độc lập phải có một dòng trong phép cộng. Nếu có nhiều engine, nhiều DB hoặc tác vụ nền, tính từng pool đúng đích rồi cộng theo tài nguyên thực sự dùng chung. Không cộng kết nối của hai DB độc lập vào một hạn mức mà không giải thích.

Khi số worker cũ và mới khác nhau, thay phép nhân đồng nhất bằng:

```text
DB_web_peak = tổng (số tiến trình từng nhóm × trần pool của nhóm đó)
```

Một kế hoạch phát hành có ba replica không tự động mô tả đúng việc thay worker tại chỗ bên trong từng replica. Nếu tồn tại đồng thời worker cũ và mới ở đó, phải cộng cả chúng hoặc ghi rõ kế hoạch không cho phép sự chồng lấp ấy.

Giới hạn kết nối không phải năng lực xử lý truy vấn. Mười kết nối vẫn có thể cùng chờ một khóa. Tăng pool trong tình huống đó có thể chỉ chuyển hàng đợi từ ứng dụng xuống DB.

### 5.3. CPU, file descriptor và số tác vụ hệ điều hành

CPU cần được nhìn theo lượng công việc thực sự. Trong một mô hình trung bình đơn giản:

```text
CPU_demand = λ_replica × CPU_seconds_per_request
```

Nếu mỗi replica xử lý 10 yêu cầu/giây và mỗi yêu cầu dùng 0,06 CPU-giây, nhu cầu trung bình ước tính là `0,6` đơn vị CPU. Với quota tương đương 2 CPU, tỷ lệ trung bình lý tưởng là `0,6 / 2 = 30%`, chưa kể phần việc khác. Đây không phải dự báo p95 CPU và không khẳng định bộ lập lịch cung cấp CPU ngay ở mọi thời điểm.

Ngoài CPU và RAM, cần phân bổ các giới hạn sau ở đúng cấp:

- **File descriptor:** socket vào, socket DB, HTTP client, file, log và phần nền của runtime. Kiểm tra giới hạn mỗi tiến trình, không chỉ tổng toàn replica.
- **Số task của hệ điều hành:** các tiến trình, thread yêu cầu và thread phụ trợ. Không coi số coroutine là số thread hệ điều hành.
- **Hàng đợi và dữ liệu tạm:** số phần tử, kích thước mỗi phần tử, thời gian giữ và nơi lưu. Một hàng đợi chứa tham chiếu không giống hàng đợi sao chép toàn payload.

Ví dụ dự toán riêng cho một worker: 24 descriptor nền, tối đa 16 kết nối vào theo giả định của hồ sơ, 3 kết nối DB, 4 kết nối ra và 5 file là `52` descriptor. Với dự phòng 16, nhu cầu là `68`, nhỏ hơn giới hạn giả định `96`. Con số 16 kết nối vào là dữ kiện ngân sách độc lập, không được suy ra từ `T = 4`.

## 6. Sản phẩm mẫu: chọn cấu hình cho API báo cáo

### 6.1. Đề bài và các giả định cố định

Đội phát triển sở hữu một API WSGI phục vụ báo cáo nhỏ, dùng worker threaded. Không có xử lý streaming hay WebSocket. Một thread chỉ xử lý một yêu cầu tại một thời điểm. Mỗi worker có một pool DB, không tạo thread pool lồng nhau và không chạy tác vụ nền trong tiến trình web.

Ngân sách định sẵn:

| Dữ kiện | Giá trị |
|---|---:|
| Replica thông thường `R` | 2 |
| Replica tối đa trong kế hoạch phát hành `R_peak` | 3 |
| CPU quota mỗi replica | Tương đương tối đa 2 CPU |
| Bộ nhớ giới hạn mỗi replica `M_limit` | 768 MiB |
| `M_common` | 120 MiB |
| `M_worker` | 140 MiB |
| `M_thread_increment` | 8 MiB |
| `M_request` | 3 MiB |
| `M_reserve` | 96 MiB |
| Trần kết nối DB dùng chung | 36 |
| Phần đã cấp cho ứng dụng khác và tác vụ nền | 12 |
| Phần riêng cho vận hành, không cấp cho web | 6 |
| Ngân sách web `DB_budget_web = 36 - 12 - 6` | 18 |
| Pool mỗi worker của mọi phương án `P`, `O` | 3, 0 |

Ngân sách DB 18 là phần được cấp cho dịch vụ web, không phải toàn bộ cấu hình trần của DB. Phần 6 kết nối vận hành vẫn nằm ngoài phép phân bổ đó.

Trong tình huống này, kế hoạch phát hành chỉ thay replica, không chồng hai thế hệ worker trong cùng replica. Bảng so sánh trần phát hành của mỗi phương án giả định tối đa ba replica đều dùng số worker của phương án đó. Nếu đổi kế hoạch, phải tính lại.

Tiêu chí chấp nhận của bài:

- p95 phản hồi thành công không quá 220 ms.
- Tỷ lệ kết quả lỗi không quá 1% trên tổng yêu cầu kết thúc.
- Không vượt ngân sách RAM và DB đã gồm các khoản dự phòng nêu trên.
- Không suy diễn rằng đạt các tiêu chí này đủ bảo đảm mọi mục tiêu vận hành khác.

### 6.2. Bảng kết quả được cung cấp

Mỗi dòng dưới đây là **một hồ sơ tổng hợp độc lập**, không phải lệnh thực nghiệm. Các hồ sơ dùng cùng hỗn hợp nghiệp vụ và cùng mức nhu cầu thông thường giả định. Mỗi hồ sơ có 6.000 yêu cầu vào, đều kết thúc trong cửa sổ hạch toán 300 giây, không có việc tồn đầu/cuối cửa sổ. “Lỗi” bao gồm mọi kết quả không được coi là thành công nghiệp vụ trong hồ sơ.

| Phương án | `W` | `T` | Thành công | Lỗi | p95 thành công | p95 CPU/replica, theo quota | Đỉnh RAM/replica |
|---|---:|---:|---:|---:|---:|---:|---:|
| A | 2 | 2 | 5.820 | 180 | 280 ms | 45% | 418 MiB |
| B | 2 | 4 | 5.970 | 30 | 180 ms | 52% | 462 MiB |
| C | 3 | 4 | 5.970 | 30 | 190 ms | 61% | 620 MiB |
| D | 4 | 2 | 5.880 | 120 | 240 ms | 78% | 711 MiB |

Các phân vị CPU là của từng replica theo hồ sơ đã quy đổi cùng mẫu số quota; chúng không phải CPU toàn máy chủ. Đỉnh RAM là giá trị tổng hợp trong cửa sổ, không thay thế dự toán khởi động hay cam kết về tương lai.

Tính công việc hữu ích hoàn tất mỗi giây:

```text
A: 5.820 / 300 = 19,4 thành công/giây; 180 / 6.000 = 3%
B: 5.970 / 300 = 19,9 thành công/giây;  30 / 6.000 = 0,5%
C: 5.970 / 300 = 19,9 thành công/giây;  30 / 6.000 = 0,5%
D: 5.880 / 300 = 19,6 thành công/giây; 120 / 6.000 = 2%
```

Tổng kết quả kết thúc của mỗi dòng đều là 20/giây. Nếu chỉ xem con số đó, cả bốn phương án có vẻ giống nhau; công việc hữu ích và tỷ lệ lỗi cho thấy điều ngược lại.

### 6.3. Tính trần cấu hình trước khi chọn

Với số liệu đề bài:

```text
C_slots = W × T
M_plan = 120 + 140 × W + (8 + 3) × W × T + 96  [MiB]
DB_web_peak = 3 × W × (3 + 0)                  [kết nối]
```

| Phương án | `C_slots` mỗi replica | `M_plan` | So với 768 MiB | `DB_web_peak` | So với ngân sách 18 |
|---|---:|---:|---|---:|---|
| A | 4 | 540 MiB | Trong ngân sách | 18 | Trong ngân sách |
| B | 8 | 584 MiB | Trong ngân sách | 18 | Trong ngân sách |
| C | 12 | 768 MiB | Chạm đúng trần dự toán | 27 | Vượt 9 |
| D | 8 | 864 MiB | Vượt 96 MiB | 36 | Vượt 18 |

Ví dụ B:

```text
M_plan = 120 + 2 × 140 + 2 × 4 × 8 + 8 × 3 + 96
       = 120 + 280 + 64 + 24 + 96
       = 584 MiB

Dư địa ngoài dự phòng đã tính = 768 - 584 = 184 MiB
DB_web_peak = 3 × 2 × 3 = 18 kết nối
```

C đạt RAM theo phép kiểm tra `≤`, vì 96 MiB dự phòng đã nằm trong tổng. Tuy nhiên, C không còn dư địa ngoài phần dự phòng ấy và vẫn bị loại do vượt ngân sách DB. Không đổi bất đẳng thức giữa chừng để khiến C trượt RAM nếu đề bài chưa đặt thêm tiêu chí.

D có RAM quan sát 711 MiB, thấp hơn 768 MiB, nhưng dự toán 864 MiB đã vượt giới hạn. Một cửa sổ không chạm trần không làm mất nhu cầu dự phòng hay chi phí đã được phân bổ.

### 6.4. Quyết định có thể rút ra

**Chọn B trong phạm vi dữ kiện của bài.** B đạt p95 và tỷ lệ lỗi, không vượt RAM và giữ trần DB trong phần được cấp.

- A đủ ngân sách nhưng không đạt chất lượng: 280 ms và 3% lỗi.
- B đạt các tiêu chí đã nêu; chưa có lý do chọn cấu hình lớn hơn.
- C không tăng công việc hữu ích so với B và vượt trần kết nối khi phát hành.
- D vừa không đạt chất lượng vừa vượt dự toán RAM và DB.

A và B chỉ khác số thread trong hồ sơ cấu hình đang xét; pool và số worker giữ nguyên. Điều đó giúp so sánh rõ hơn, nhưng bảng vẫn không chứng minh nguyên nhân mọi lỗi của A. Không gán nhãn “DB chậm” hay “thiếu thread” nếu hồ sơ không cung cấp thời gian chờ tương ứng.

Với B, mỗi worker có 4 vị trí xử lý nhưng pool chỉ cho 3 kết nối. Nếu cả 4 yêu cầu cùng cần DB, có thể có yêu cầu phải chờ. Điều đó không tự động là lỗi cấu hình: thời gian giữ kết nối và mục tiêu chờ mới quyết định. Bảng không cho phép kết luận pool 3 chắc chắn đủ cho mọi hỗn hợp nghiệp vụ.

Ba điểm thiết kế của sản phẩm mẫu:

1. **Tách chất lượng khỏi ngân sách:** Hàm ở mục 7 chỉ tính RAM và DB; quyết định B còn dùng p95 và tỷ lệ lỗi từ hồ sơ. Cách tách này tránh coi A là đạt chỉ vì thành phần `fits` trong kết quả là `True`.
2. **Tính theo vòng đời phát hành:** Dùng ba replica cho trần DB, không lấy hai replica thường trực làm đại diện. Nhờ vậy bản ghi ở mục 10 thể hiện đúng cam kết `18/18` kết nối thay vì giấu phần tăng trong lúc phát hành.
3. **Giữ dự phòng có tên:** B có dự toán 584 MiB đã gồm 96 MiB dự phòng; 184 MiB còn lại là dư địa ngoài khoản đó. Không cấp lại dự phòng cho công việc thường xuyên chỉ vì đỉnh RAM quan sát thấp hơn dự toán.

**Nhánh biên:** C chạm đúng 768 MiB nên vẫn qua phép kiểm RAM `≤`, nhưng không qua DB. Nếu kế hoạch đổi sang các nhóm worker cũ/mới khác nhau, kết quả B không được kế thừa tự động: ghi quyết định là chưa đủ cơ sở cho kế hoạch mới và tính tổng theo từng nhóm như mục 5.2. Đầu ra đầu-cuối của ca là lựa chọn B có giới hạn kết luận, mã kiểm tra thuần dữ liệu ở mục 7 và bản ghi bàn giao đầy đủ ở mục 10; không có bước thực thi hay phát hành trong bài.

## 7. Kiểm tra ngân sách bằng mã thuần dữ liệu

Đoạn Python sau minh họa cách diễn đạt lại phép tính trên. Đây là mã để đọc và đối chiếu, không phải yêu cầu thực thi bài học. Nó chỉ dùng bốn dòng dữ liệu cố định; không tạo worker, thread, request, kết nối hoặc tiến trình con, và không đọc cấu hình của hệ thống.

```python
REPLICAS_PEAK = 3
MEMORY_LIMIT_MIB = 768
DB_BUDGET = 18
POOL_SIZE = 3
POOL_OVERFLOW = 0

CANDIDATES = (
    ("A", 2, 2),
    ("B", 2, 4),
    ("C", 3, 4),
    ("D", 4, 2),
)


def static_budget(workers, threads):
    slots = workers * threads
    memory_mib = 120 + workers * 140 + slots * (8 + 3) + 96
    db_peak = REPLICAS_PEAK * workers * (POOL_SIZE + POOL_OVERFLOW)
    fits = memory_mib <= MEMORY_LIMIT_MIB and db_peak <= DB_BUDGET
    return slots, memory_mib, db_peak, fits


results = {
    name: static_budget(workers, threads)
    for name, workers, threads in CANDIDATES
}
```

Giá trị dự kiến khi diễn giải mã:

```text
A -> (4, 540, 18, True)
B -> (8, 584, 18, True)
C -> (12, 768, 27, False)
D -> (8, 864, 36, False)
```

`True` chỉ có nghĩa là qua hai kiểm tra ngân sách trong hàm. Nó không phải kết quả kiểm thử hiệu năng, kiểm thử thread-safety, kiểm tra DB hay phê duyệt phát hành. A là ví dụ rõ nhất: qua ngân sách nhưng trượt tiêu chí chất lượng.

Trong một bộ kiểm tra cấu hình hoàn chỉnh, còn phải kiểm tra kiểu dữ liệu, miền giá trị, nhiều pool, nhiều thế hệ worker và các khoản tài nguyên khác. Mã ở đây cố ý chỉ biểu diễn dữ kiện hữu hạn của đề bài, không tiếp nhận đầu vào từ bên ngoài.

## 8. Phân loại dấu hiệu trước khi đề xuất thay đổi

| Dấu hiệu trong hồ sơ được cung cấp | Giả thuyết cần phân biệt | Kết luận không được vội đưa ra |
|---|---|---|
| CPU theo quota cao, thời gian CPU/yêu cầu lớn | Công việc CPU, quota hạn chế, tác vụ nền cùng tài nguyên | “Thêm thread sẽ tăng tốc mã Python thuần” |
| CPU thấp, thời gian lấy kết nối dài | Pool bận, kết nối giữ quá lâu, DB chậm, phân bố lệch | “Tăng worker là đủ” |
| DB chưa bận nhưng một worker có hàng đợi dài | Phân bố công việc, khóa trong ứng dụng, tác vụ chặn | “DB còn kết nối nên dịch vụ còn nhiều năng lực” |
| RAM tăng theo số worker | Bộ nhớ riêng, cache, khởi tạo lặp | “Thêm replica không có chi phí phụ” |
| RAM tăng dần theo thời gian trong cùng cấu hình | Dữ liệu giữ lại, cache không chặn kích thước, rò rỉ | “Đặt khởi động lại thường xuyên là sửa xong” |
| ASGI có độ trễ event loop cao | Công việc chặn hoặc CPU kéo dài trong loop | “Tăng số task đồng thời sẽ chữa được” |
| p95 thành công giảm nhưng lỗi tăng | Từ chối sớm, timeout, bỏ việc | “Chất lượng tổng thể đã tốt hơn” |

Mỗi dòng là hướng phân biệt bằng bằng chứng đã có, không phải chỉ dẫn tạo thêm áp lực lên ứng dụng. Nếu thiếu dữ liệu, ghi “chưa xác định” thay vì tự điền nguyên nhân.

Trong bài toán thật, một giải pháp có thể là rút ngắn thời gian giữ kết nối, giới hạn dữ liệu mỗi yêu cầu hoặc tách vai trò tác vụ nền. Các thay đổi đó cần công việc thiết kế và kiểm thử riêng; không coi chúng là một phép chỉnh worker đơn thuần.

## 9. Giới hạn bảo vệ không phải nút tăng thông lượng

### 9.1. Giới hạn đồng thời khác hàng đợi

Một giới hạn đồng thời đặt biên cho công việc được giữ cùng lúc. Hàng đợi giữ công việc chưa được xử lý và cũng cần ngân sách bộ nhớ cùng thời gian chờ. Tăng hàng đợi có thể làm người dùng chờ lâu hơn mà không tăng năng lực hoàn tất.

Trong Uvicorn, `--backlog` thuộc hàng đợi chấp nhận kết nối TCP; nó độc lập với `--limit-concurrency`. Không coi backlog là nơi bảo đảm xếp lại mọi yêu cầu bị từ chối do giới hạn đồng thời. Xem [Uvicorn: concurrency và backlog](https://uvicorn.dev/server-behavior/#concurrency-and-backlog).

Giới hạn tại một worker cũng không phải giới hạn toàn ứng dụng. Khi lập ngân sách cho nhiều worker, phải tính các chủ sở hữu độc lập và khả năng phân bố không đều, không biến tổng lý thuyết thành lời hứa rằng mọi yêu cầu đều có một vị trí trống phù hợp.

### 9.2. Timeout phải có ý nghĩa theo lớp

Tách ít nhất các khoản: thời gian lấy kết nối, thời gian thao tác phụ thuộc, thời gian xử lý nghiệp vụ, thời hạn toàn yêu cầu và thời gian đóng ứng dụng có trật tự. Mỗi khoản cần chừa phần thời gian cho việc hủy, giải phóng tài nguyên và trả kết quả.

Không dùng một bất đẳng thức đơn giản cho mọi đường đi khi còn retry hoặc thao tác song song. Đặc biệt, timeout phía gọi không chứng minh thao tác phía nhận đã dừng hoặc giao dịch đã được hoàn tác.

`timeout` của Gunicorn liên quan đến worker im lặng và việc khởi động lại; không phải cơ chế thời hạn nghiệp vụ chính xác cho mọi loại worker. Tăng nó không tự làm truy vấn nhanh hơn. Xem [Gunicorn: timeout](https://gunicorn.org/reference/settings/#timeout).

### 9.3. Tái khởi động có kiểm soát không thay sửa nguyên nhân

Gunicorn có `max_requests` để tái khởi động worker sau số yêu cầu nhất định và `max_requests_jitter` để phân tán thời điểm đó. Đây có thể là biện pháp giảm tác động tích lũy bộ nhớ, không phải chứng minh đã hết rò rỉ. Xem [Gunicorn: max_requests và jitter](https://gunicorn.org/reference/settings/#max-requests).

Mọi dự toán cần tính cả chi phí khởi tạo và khoảng thời gian năng lực giảm do thay worker. Không khuyến khích khởi động lại dồn dập để che đi xu hướng bộ nhớ.

## 10. Ghi lại quyết định trước khi chuyển sang phát hành

Một bản ghi ngắn cho phương án B có thể là:

```text
Phạm vi: API báo cáo do đội sở hữu, mô hình WSGI threaded.
Đầu vào: hồ sơ tổng hợp A–D trong bài, không phải dữ liệu hệ thống thật.
Phương án chọn trên giấy: W=2, T=4, P=3, O=0 mỗi worker.
Replica: thường 2, tối đa đồng thời 3 theo giả định phát hành.
RAM dự toán: 584/768 MiB mỗi replica, đã gồm dự phòng 96 MiB.
DB tối đa của web khi phát hành: 18/18 kết nối được cấp.
Chất lượng trong hồ sơ: p95 thành công 180 ms, lỗi 0,5%.
Lý do không chọn lớn hơn: C vượt DB; D vượt RAM/DB và trượt chất lượng.
Giới hạn kết luận: chưa chứng minh thread-safety, mọi payload hay mọi phụ thuộc.
Điều kiện phải tính lại: đổi replica, pool, bộ nhớ ứng dụng hoặc vòng đời worker.
```

Đây là bản ghi quyết định, không phải tệp cấu hình có thể đưa thẳng vào máy chủ.

Một hồ sơ bàn giao cho quy trình phát hành thực tế còn cần:

- Phiên bản Python, bản dựng có/không GIL, phiên bản máy chủ và worker class chính xác.
- Phụ thuộc đã khóa phiên bản, dấu vết bản đóng gói và cấu hình hiệu lực sau các lớp ghi đè.
- Các kiểm thử đúng đắn, an toàn đồng thời và giải phóng tài nguyên đã hoàn tất theo quy trình riêng.
- Hạn mức cả ở trạng thái thông thường lẫn giai đoạn có bản cũ và mới cùng tồn tại.
- Ngưỡng chất lượng dùng để dừng hoặc quay lui, cùng người chịu trách nhiệm quyết định.
- Cấu hình nền có thể phục hồi. Nếu phiên bản nền có thiếu sót như A, không mô tả quay về nó là tự động đạt chất lượng; chỉ xem đó là phương án có đánh giá đánh đổi.

Trong bài học này, không thực hiện bất kỳ bước phát hành hay kết nối nào. Phân tích tĩnh kết thúc ở bản ghi và các giả định cần được xác minh trong quy trình có thẩm quyền.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Thấy CPU thấp rồi kết luận phải tăng worker | Bỏ qua thời gian chờ pool hoặc phụ thuộc; thêm worker có thể chỉ nhân pool và RAM | Ghi nguyên nhân là chưa xác định nếu hồ sơ thiếu thời gian chờ; phân biệt thời gian lấy kết nối và thời gian truy vấn trước khi đề xuất thay đổi |
| Ghi `W × T = 8` thành 8 yêu cầu/giây | Nhầm số vị trí với tốc độ; quyết định sẽ bỏ qua thời gian xử lý và chất lượng | Ghi B có 8 vị trí mỗi replica; công việc hữu ích trong hồ sơ là `5.970 / 300 = 19,9` thành công/giây cho toàn ứng dụng |
| Chỉ tính một pool cho mọi worker | Pool thuộc từng chủ sở hữu độc lập; bỏ hệ số worker làm thiếu ngân sách DB | Với B, tính `3 × 2 × (3 + 0) = 18` kết nối lúc phát hành; khi có nhiều nhóm thì cộng riêng từng nhóm |
| Dùng hai replica thường trực để duyệt mọi kế hoạch phát hành | Không tính các bản cùng tồn tại; trần thông thường không bao phủ trần phát hành | Với B, phân biệt `2 × 2 × 3 = 12` ở trạng thái thường với `3 × 2 × 3 = 18` khi phát hành; đổi kế hoạch phải tính lại |
| Duyệt D vì đỉnh RAM 711 MiB thấp hơn 768 MiB | Nhầm một cửa sổ quan sát với dự toán đã gồm các khoản phân bổ; có nguy cơ thiếu RAM ngoài cửa sổ đó | So sánh dự toán D là 864 MiB với giới hạn 768 MiB và loại theo ngân sách; không xóa dự phòng để làm đẹp kết quả |
| Lấy trung bình p95 các replica hoặc cộng p95 các bước | Các tập mẫu đuôi không trùng nhau; kết quả không phải p95 toàn tuyến | Dùng mẫu hoặc histogram có thể tổng hợp đúng phạm vi; nếu hồ sơ không có thì ghi chưa tính được p95 gộp |
| Gọi trường `fits=True` trong kết quả `static_budget` là đã đủ điều kiện phát hành | Hàm không xét p95, lỗi hay tính đúng đắn; A vẫn qua hàm nhưng trượt chất lượng | Ghi rõ kết quả hàm chỉ qua RAM/DB, rồi đối chiếu tiêu chí chất lượng riêng; hồ sơ bàn giao vẫn phải nêu các kiểm chứng còn thiếu |

## Bài thực hành

Làm trên giấy từ dữ kiện tổng hợp đã có; bốn bài là các tình huống độc lập, không cộng dồn thay đổi. Không chạy mã minh họa, mở kết nối hoặc tạo yêu cầu. Các bài đi từ phép tính đơn giản đến xử lý biên, thẩm định kết luận và lập kết luận cho kế hoạch nhiều nhóm.

### Bài 1: phần overflow không phải miễn phí

Giữ nguyên B và `R_peak = 3`. Một đề xuất tăng `O` từ 0 lên 1, còn `P = 3`.

1. Trần kết nối web khi phát hành là bao nhiêu?
2. Có còn trong ngân sách web 18 không?
3. Vì sao không thể viện lý do “bình thường chỉ có hai replica” để bỏ qua kết quả?

### Bài 2: mở rộng replica cần tính lại gì?

Giữ B, `P = 3`, `O = 0`, nhưng kế hoạch mới có `R_peak = 4`. Không thay đổi trần DB và phần cấp cho dịch vụ khác.

1. Tính trần kết nối web mới và phần vượt ngân sách.
2. Tại sao RAM mỗi replica không đổi nhưng quyết định vẫn phải xét lại?
3. Có thể tự kết luận rằng giảm pool là đủ để giữ chất lượng không?

### Bài 3: chọn câu kết luận hợp lệ

Đánh giá các câu sau. Với mỗi câu, ghi Đúng/Sai và một lý do dựa trên hồ sơ, không suy diễn nguyên nhân ngoài dữ kiện:

- “C có p95 190 ms, nên được phát hành bất kể DB.”
- “D chưa chạm trần RAM trong bảng, nên dự phòng có thể xóa.”
- “B là lựa chọn phù hợp nhất trong bốn hồ sơ với các giả định đã cho.”
- “Qua hàm `static_budget` nghĩa là ứng dụng đã được kiểm thử hiệu năng.”

### Bài 4: phát hành có hai nhóm tiến trình

Một kế hoạch thay đổi có 2 replica cũ, mỗi replica 2 worker, pool 3; đồng thời có 1 replica mới với 3 worker, pool 3. Mọi pool có `O = 0`, ngân sách web vẫn là 18. Không cộng thêm trường hợp nào khác vào kế hoạch này.

Tính trần kết nối theo từng nhóm rồi cho biết kế hoạch có qua ngân sách không.

Viết thêm kết luận hai câu cho bản ghi quyết định: trạng thái ngân sách của kế hoạch mới và lý do không thể kế thừa nguyên kết luận B từ kế hoạch ban đầu.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1:** `3 × 2 × (3 + 1) = 24` kết nối, vượt ngân sách 6. Ở hai replica thường trực, trần là 16; con số đó không đại diện giai đoạn ba replica cùng tồn tại. Việc pool chưa sử dụng hết không làm trần cam kết bằng không.

**Bài 2:** `4 × 2 × 3 = 24`, vượt 6 kết nối. RAM mỗi replica vẫn theo mô hình B, nhưng tổng bộ nhớ toàn nhóm và số chủ sở hữu pool tăng. Một pool nhỏ hơn có thể qua ngân sách kết nối nhưng làm thay đổi thời gian chờ; chưa có dữ kiện để khẳng định vẫn đạt chất lượng.

**Bài 3:** Chỉ câu về B phù hợp với bằng chứng. Theo thứ tự bốn câu: (1) Sai, C vi phạm DB dù p95 đạt; (2) Sai, đỉnh RAM quan sát của D không có cơ sở thay thế dự toán hoặc bỏ dự phòng; (3) Đúng trong phạm vi đề bài, B qua cả chất lượng lẫn ngân sách; (4) Sai, hàm tĩnh không đo hành vi ứng dụng và chỉ xét hai ngân sách.

**Bài 4:** Nhóm cũ dùng trần `2 × 2 × 3 = 12`; nhóm mới dùng `1 × 3 × 3 = 9`; tổng là `21`, vượt 3. Không dùng `3 replica × 2 worker × 3` vì số worker giữa các nhóm không đồng nhất.

Kết luận mẫu cho Bài 4: “Kế hoạch mới không qua ngân sách DB vì cần tối đa 21 kết nối trong phần web chỉ được cấp 18. Kết luận chọn B trước đó không còn bao phủ kế hoạch này vì replica mới có ba worker thay vì hai, nên phải xét lại ngân sách trước khi bàn tới các tiêu chí khác.”

</details>

## Câu hỏi tự kiểm tra

1. Vì sao tám vị trí xử lý danh nghĩa không có nghĩa tám yêu cầu hoàn tất mỗi giây, cũng không phải trần mọi socket đang mở?
2. Trong CPython có GIL, vì sao thêm thread có thể giúp công việc chờ I/O nhưng không đồng nghĩa mã Python thuần chạy CPU song song trong cùng tiến trình?
3. Với ASGI, vì sao không thể thay số task trên event loop bằng số thread của một pool hỗ trợ? `backlog` khác giới hạn đồng thời ở điểm nào?
4. Khi dùng `L = λ × E[W_time]`, vì sao phải dùng cùng ranh giới, cùng loại kết quả và thời gian trung bình thay vì p95?
5. Vì sao p95 đẹp hơn trên phần thành công chưa đủ để kết luận chất lượng tốt hơn? Có thể lấy trung bình p95 của các replica để bổ sung bằng chứng không?
6. Timeout phía gọi có chứng minh kết nối DB phía nhận đã được trả về pool không? Hồ sơ cần phân biệt những khoản thời gian nào?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Tám vị trí chỉ mô tả số yêu cầu có thể chiếm chỗ xử lý theo mô hình threaded của bài. Tốc độ còn phụ thuộc thời gian giữ chỗ và kết quả; socket nhàn rỗi hay đang chờ nhận có ngân sách riêng, không được suy ra từ số thread.
2. GIL giới hạn việc thực thi mã Python trong cùng tiến trình ở bản dựng đang xét; thread chờ I/O có thể nhường thời gian để thread khác tiến hành công việc. Không áp dụng kết luận này như nhau cho bản dựng free-threaded hoặc mọi thư viện native, nên hồ sơ phải ghi đúng bản dựng và phụ thuộc.
3. Task bất đồng bộ là đơn vị công việc trên event loop, không phải thread hệ điều hành. Pool hỗ trợ chỉ là một phần công việc; `backlog` thuộc hàng đợi chấp nhận TCP, còn giới hạn đồng thời đặt biên cho kết nối hoặc task đang được quản lý theo máy chủ, không bảo đảm xếp lại mọi yêu cầu bị từ chối.
4. Quan hệ này nối các đại lượng trung bình qua cùng ranh giới trong điều kiện ổn định. Đổi mẫu số hoặc thay trung bình bằng phân vị làm mất sự nhất quán của quan hệ; kết quả cũng không phải một cam kết về đồng thời cực đại.
5. Phản hồi lỗi hoặc bị từ chối có thể bị loại khỏi tập thành công nên p95 giảm trong khi người dùng nhận kết quả tệ hơn. Phải xem tỷ lệ lỗi trên mẫu số đã công bố; không lấy trung bình các p95 vì phân vị không tổng hợp bằng phép trung bình, cần mẫu hoặc histogram phù hợp.
6. Không: phía gọi dừng chờ không chứng minh thao tác phía nhận đã hủy, hoàn tác hoặc giải phóng kết nối. Phân biệt thời gian lấy kết nối, thao tác phụ thuộc, xử lý nghiệp vụ, thời hạn toàn yêu cầu và thời gian đóng có trật tự, kể cả phần dành cho hủy và giải phóng tài nguyên.

</details>

## Checklist trước khi xuất bản

- [ ] Ghi rõ worker class, mô hình WSGI/ASGI và bản dựng Python áp dụng; không dùng `W × T` thay mô hình task ASGI.
- [ ] Gắn đơn vị và phạm vi cho worker, thread, vị trí, replica và tốc độ; không gọi số vị trí là yêu cầu/giây.
- [ ] Đối chiếu tổng thành công và lỗi với 6.000 kết quả mỗi hồ sơ; tính tỷ lệ lỗi trên đúng mẫu số và tốc độ hữu ích trên 300 giây.
- [ ] Đặt p95 thành công cạnh tỷ lệ lỗi; không cộng hoặc lấy trung bình các p95 để làm chỉ số toàn tuyến.
- [ ] Tách các thành phần RAM không trùng nhau, giữ khoản dự phòng 96 MiB trong dự toán và so sánh với giới hạn 768 MiB.
- [ ] Liệt kê mọi chủ sở hữu pool cùng tồn tại, gồm `P + O`; nếu khác thế hệ hoặc số worker thì cộng từng nhóm.
- [ ] Dùng đúng `R_peak` và ngân sách web 18 kết nối; không lấy phần đã cấp cho vận hành hoặc ứng dụng khác để bù thiếu.
- [ ] Đối chiếu từng phương án với cả ngân sách lẫn chất lượng; giữ kết luận C qua RAM theo `≤` nhưng trượt DB, D trượt dự toán RAM.
- [ ] Ghi các giới hạn còn thiếu về file descriptor, task hệ điều hành, hàng đợi và vòng đời thay vì coi hàm tĩnh đã bao phủ chúng.
- [ ] Lưu lý do chọn B, giới hạn kết luận, điều kiện tính lại và đánh đổi của phương án quay lui trong bản ghi; không coi bài phân tích là phê duyệt phát hành.
- [ ] Hoàn tất đối chiếu trên giấy; không thêm bước chạy ứng dụng, phát sinh lưu lượng, mở kết nối hay thăm dò giới hạn hệ thống vào bài.

## Những điều cần nhớ

- Worker, thread, task và kết nối là các đơn vị khác nhau; luôn ghi phạm vi bên cạnh con số.
- Số vị trí đồng thời không phải số công việc hữu ích hoàn tất mỗi giây.
- Mọi chủ sở hữu pool và mọi thế hệ tiến trình cùng tồn tại đều phải có trong ngân sách.
- Bộ nhớ quan sát thấp trong một cửa sổ không cho phép xóa chi phí khởi tạo hoặc dự phòng đã xác định.
- Chọn phương án nhỏ đáp ứng tiêu chí và ràng buộc, không chọn phương án có nhiều worker nhất.
- Một phép kiểm tra ngân sách đạt không thay cho kiểm thử đúng đắn hoặc bằng chứng chất lượng.

## Tài liệu tham khảo

Các mô tả tên tùy chọn trong bài đã được đối chiếu với tài liệu chính thức dưới đây. Trang máy chủ có thể thay đổi theo phiên bản; khi áp dụng vào dự án, phải dùng tài liệu khớp phiên bản được khóa. Bài không coi bất kỳ giá trị mặc định nào là ngân sách phù hợp cho mọi ứng dụng.

- [Gunicorn: Design](https://gunicorn.org/design/) mô tả mô hình worker.
- [Gunicorn: Settings](https://gunicorn.org/reference/settings/) quy định ý nghĩa các tùy chọn worker, thread và vòng đời.
- [Uvicorn: Settings](https://uvicorn.dev/settings/) và [Server Behavior](https://uvicorn.dev/server-behavior/) phân biệt các giới hạn phục vụ.
- [Python 3.13: threading](https://docs.python.org/3.13/library/threading.html) giải thích GIL và mô hình thread trong phạm vi bản dựng tương ứng.
- [SQLAlchemy 2.0: Connection Pooling](https://docs.sqlalchemy.org/en/20/core/pooling.html) mô tả pool và ranh giới tiến trình.
- [Docker: Resource constraints](https://docs.docker.com/engine/containers/resource_constraints/) giải thích giới hạn CPU và bộ nhớ ở cấp container.

Các bảng số liệu, ngân sách, phép tính và lựa chọn B là tình huống học tập tự tạo trong bài, không phải khuyến nghị cấu hình do những dự án trên công bố.
