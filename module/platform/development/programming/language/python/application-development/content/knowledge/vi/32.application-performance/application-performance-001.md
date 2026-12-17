# Đặt mục tiêu và đo hiệu năng trước khi tối ưu

> **Trọng tâm bài học:** Chốt mục tiêu hiệu năng, đường cơ sở và hợp đồng đo đủ rõ để biết hai kết quả có thể so sánh hay không. **Nguyên tắc cốt lõi:** Chỉ kết luận trong phạm vi bằng chứng, giữ tính đúng và các điều kiện bảo vệ thay vì chọn con số đẹp nhất sau khi xem kết quả.

## Mục tiêu học tập

- Viết mục tiêu có thao tác, dữ liệu, điều kiện, chỉ số, ngưỡng và điều kiện bảo vệ cụ thể.
- Phân biệt thời gian trôi qua, thời gian CPU và phạm vi bộ nhớ được theo dõi khi đọc một báo cáo.
- Thiết kế hợp đồng đo với ranh giới công việc, danh tính fixture, chính sách mẫu và quy tắc xử lý lỗi rõ ràng.
- Tính p50, p95 theo nearest-rank và mức thay đổi p95 từ các tập thời gian tổng hợp cho sẵn.
- Kiểm chứng khả năng so sánh với đường cơ sở và tách kết luận đạt ngưỡng thời gian khỏi kết luận đạt toàn hợp đồng.

Một thay đổi làm chương trình Python ngắn hơn chưa chắc giúp người dùng chờ ít hơn. Một hàm nhanh hơn cũng chưa chắc làm ứng dụng nhanh hơn nếu phần lớn thời gian nằm ở bước khác. Trước khi sửa mã, cần trả lời ba câu hỏi: thao tác nào đang cần cải thiện, tốt đến mức nào là đủ, và bằng chứng nào cho thấy đã tốt hơn?

Bài này xây dựng cách trả lời cho ứng dụng Python, từ công cụ dòng lệnh đến phần xử lý trong dịch vụ web và tác vụ nền. Trọng tâm là **mục tiêu hiệu năng, đường cơ sở và hợp đồng đo**, chưa phải kỹ thuật tối ưu, lựa chọn máy chủ WSGI/ASGI hay cấu hình triển khai.

Người học cần biết hàm, vòng lặp, tuple và ngoại lệ cơ bản. Sau bài học, người học có thể viết một mục tiêu có đơn vị và phạm vi rõ ràng; phân biệt thời gian chờ với thời gian CPU; đọc một tập mẫu mà không chỉ nhìn trung bình; và quyết định kết quả nào đủ điều kiện đem so sánh.

> Phạm vi ví dụ: phép cộng nhóm trên 1.000 bản ghi giả lập trong bộ nhớ do người học sở hữu. Tất cả số thời gian trong bài là **dữ liệu tổng hợp cho sẵn**, không phải kết quả đo trên máy thật và không dự báo tốc độ của đoạn mã minh họa. Các đoạn mã chỉ dùng để đọc thiết kế. Bài không yêu cầu thực thi chúng, gọi mạng, khởi động dịch vụ, tạo tải hay tìm giới hạn tài nguyên.

## 1. Bắt đầu bằng một quyết định, không bằng một công cụ

“Ứng dụng phải nhanh” chưa đủ để quyết định nên sửa gì. Hãy chuyển câu đó thành một tình huống và một quyết định cụ thể.

Ví dụ giả định: một ứng dụng tạo báo cáo nội bộ có ngân sách tổng 50 ms cho một thao tác nhỏ. Nhóm tạm dành tối đa 25 ms ở phân vị 95 cho bước tính tổng trong bộ nhớ. Phần đọc đầu vào, định dạng và xuất kết quả có ngân sách riêng chưa được xét ở đây. Câu hỏi của bài là: **bước tính tổng đã đạt ngân sách thành phần chưa?**

Hai giới hạn cần giữ rõ:

- Mốc 25 ms là lựa chọn minh họa của nhóm, không phải chuẩn chung cho Python hoặc báo cáo.
- Đạt ngân sách thành phần không chứng minh toàn bộ thao tác đạt 50 ms. Không được cộng các p95 của từng bước rồi coi tổng đó là p95 toàn thao tác.

Mục tiêu tốt thường có dạng:

> Với thao tác **X**, đầu vào **D**, trong điều kiện **E**, chỉ số **M** phải thỏa **ngưỡng T**, đồng thời giữ **các điều kiện bảo vệ G**.

Nếu không biết người dùng đang bị ảnh hưởng ở thao tác nào, ưu tiên làm rõ vấn đề thay vì chọn sẵn một hàm trông có vẻ chậm. Tối ưu chỉ đáng làm khi nó giải quyết một quyết định thật: đáp ứng thời gian chờ, hoàn thành công việc đúng hạn, giảm tài nguyên hoặc tránh hồi quy của bản phát hành.

## 2. Chọn chỉ số trả lời đúng câu hỏi

### Thời gian trôi qua và thời gian CPU

**Thời gian trôi qua** là khoảng từ mốc bắt đầu đến mốc kết thúc của thao tác. **Thời gian CPU** phản ánh CPU mà tiến trình tiêu thụ trong khoảng đo, không phải toàn bộ thời gian người dùng chờ. Trong Python 3.12, `perf_counter_ns()` cho số nguyên nanosecond để lấy chênh lệch thời gian trôi qua; `process_time_ns()` cho thời gian CPU của tiến trình và không tính thời gian ngủ. Chỉ hiệu giữa hai lần đọc cùng loại đồng hồ mới có ý nghĩa cho khoảng đo. [Tài liệu Python về các đồng hồ đo thời gian](https://docs.python.org/3.12/library/time.html#time.perf_counter_ns).

Ví dụ tổng hợp, không phải phép chẩn đoán đã thực hiện:

| Mẫu giả định | Thời gian trôi qua | Thời gian CPU | Diễn giải có thể xem xét |
|---|---:|---:|---|
| P | 20 ms | 18 ms | Phần tính toán có thể đáng xem xét thêm |
| Q | 20 ms | 3 ms | Có khoảng thời gian không được giải thích bởi CPU của tiến trình |

Không kết luận Q “chắc chắn chậm do cơ sở dữ liệu”. Chưa có bằng chứng về thành phần đó. Cũng không suy ra `thời gian trôi qua − CPU` là thời gian của riêng một phụ thuộc. Các khoảng đo, các luồng khác và điều kiện máy có thể khác nhau.

### Độ trễ, tốc độ xử lý và tài nguyên

| Chỉ số | Câu hỏi nó trả lời | Đơn vị cần ghi | Điều dễ nhầm |
|---|---|---|---|
| Độ trễ một thao tác | Một thao tác hoàn tất sau bao lâu? | ms/thao tác, kèm phân phối | Dùng trung bình để đại diện mọi lần gọi |
| Tốc độ xử lý một lô | Bao nhiêu bản ghi hoàn tất trong một khoảng? | bản ghi/giây | Đồng nhất với khả năng phục vụ của cả hệ thống |
| Thời gian CPU | Tiến trình tiêu thụ bao nhiêu CPU? | ms CPU/thao tác | Gọi nó là thời gian người dùng chờ |
| Bộ nhớ đỉnh | Mức bộ nhớ cao nhất trong phạm vi đã định là bao nhiêu? | byte, KiB hoặc MiB | Không ghi loại bộ nhớ đang quan sát |
| Tính đúng và lỗi | Kết quả có còn đúng không? | số đúng/tổng số, số lỗi | Bỏ các lần lỗi để số đo trông đẹp |

Nếu một lô 1.000 bản ghi mất **20 ms giả định**, tốc độ của riêng lô đó là `1.000 / 0,020 = 50.000 bản ghi/giây`. Đây không phải 50.000 yêu cầu web/giây. Lấy `20 / 1.000` cho chi phí chuẩn hóa theo bản ghi cũng không tạo ra phân phối độ trễ quan sát của từng bản ghi.

Với bộ nhớ, `tracemalloc.get_traced_memory()` trả kích thước hiện tại và đỉnh của các khối được nó theo dõi. Đó không phải cùng khái niệm với toàn bộ bộ nhớ cư trú của tiến trình. Cần ghi chính xác đang đo loại nào; không dùng kết quả theo dõi khối Python để khẳng định ứng dụng đáp ứng một giới hạn tổng bộ nhớ của hệ điều hành. [Tài liệu Python về `tracemalloc`](https://docs.python.org/3.12/library/tracemalloc.html#tracemalloc.get_traced_memory).

## 3. Viết mục tiêu cùng các điều kiện bảo vệ

Hãy cố định tiêu chí trước khi nhìn kết quả ứng viên. Nếu thay tiêu chí sau khi thấy số, người đánh giá rất dễ chọn tiêu chí có lợi cho thay đổi mình thích.

Mục tiêu minh họa cho bài:

| Thành phần quyết định | Quy định của tình huống |
|---|---|
| Đối tượng | Một lần gọi hàm tính tổng theo 5 nhóm |
| Đầu vào | Chính xác 1.000 cặp số trong bộ nhớ, phân bố như mục 4 |
| Chỉ số chính | p95 của thời gian trôi qua cho một lần gọi, đơn vị ms |
| Ngưỡng tuyệt đối | p95 không vượt 25 ms, dấu bằng được chấp nhận |
| Điều kiện đúng | Mỗi lần gọi trả đúng `(200, 200, 200, 200, 200)` |
| Điều kiện lỗi | Không có lần gọi lỗi hoặc thiếu kết quả trong bộ mẫu hợp lệ |
| Điều kiện bộ nhớ | Đỉnh khối Python được theo dõi không vượt 2 MiB trong phiên bộ nhớ riêng theo hợp đồng |
| Phạm vi quyết định | Chỉ đánh giá thành phần này với bộ dữ liệu này |

Ngưỡng bộ nhớ cũng chỉ là quy định minh họa. `2 MiB = 2 × 1.024 × 1.024 byte`; không đổi qua MB mà bỏ nhãn đơn vị. Nếu chưa có dữ liệu bộ nhớ, kết luận phải là **chưa đánh giá điều kiện bộ nhớ**, không mặc định đạt.

Tách hai câu hỏi:

1. **Đạt yêu cầu chưa?** So kết quả với mốc tuyệt đối 25 ms và các điều kiện bảo vệ.
2. **Có cải thiện không?** So với đường cơ sở trong cùng hợp đồng đo.

Một ứng viên có thể cải thiện rõ nhưng vẫn chưa đạt yêu cầu. Ngược lại, một ứng viên đạt yêu cầu nhưng thay đổi quá ít hoặc làm mã khó bảo trì có thể không đáng đưa vào. Đạt ngưỡng trên bộ mẫu học tập cũng không phải cam kết chất lượng cho mọi người dùng.

## 4. Xác định chính xác công việc đang được đo

Trong tình huống này, bản ghi là một cặp `(mã_nhóm, số_lượng)`. Có 5 nhóm từ 0 đến 4. Dữ liệu giả lập có 1.000 bản ghi; mã nhóm lặp tuần tự 0, 1, 2, 3, 4; số lượng luôn bằng 1. Mỗi nhóm xuất hiện 200 lần.

Đoạn mã sau biểu diễn phép tính cục bộ, hữu hạn. Không có thao tác mạng, đọc cơ sở dữ liệu hoặc ghi tệp. Mã nhóm của fixture đã được bảo đảm hợp lệ; đây không phải hàm nhận dữ liệu không tin cậy từ bên ngoài.

```python
Rows = tuple[tuple[int, int], ...]


def make_fixture() -> Rows:
    return tuple((i % 5, 1) for i in range(1_000))


def summarize(rows: Rows) -> tuple[int, ...]:
    totals = [0, 0, 0, 0, 0]
    for group_id, units in rows:
        totals[group_id] += units
    return tuple(totals)
```

Đầu ra kỳ vọng được suy ra từ dữ kiện, không suy ra từ kết quả của chính ứng viên: 1.000 bản ghi chia đều cho 5 nhóm, mỗi bản ghi đóng góp 1, nên mỗi tổng phải bằng 200.

Vùng đo bắt đầu ngay trước lời gọi `summarize(rows)` và kết thúc ngay sau khi lời gọi trả về. Nó bao gồm tạo danh sách tổng và tuple kết quả bên trong hàm. Nó không bao gồm import, tạo fixture, đối chiếu kết quả, tính thống kê hoặc trình bày báo cáo.

```text
Ngoài vùng đo                  Trong vùng đo                  Ngoài vùng đo
Tạo fixture đã biết  ────────>  summarize(rows)  ────────────>  Đối chiếu kết quả
Ghi mô tả môi trường           tạo tổng, duyệt, trả tuple      tổng hợp số liệu
```

Sơ đồ sau diễn tả cùng ranh giới và nhánh kết quả không hợp lệ, không phải yêu cầu thực thi phép đo:

```mermaid
flowchart TD
    A["Ngoài vùng đo: tạo fixture"] --> B["Mốc bắt đầu"]
    B --> C["Trong vùng đo: summarize(rows)"]
    C --> D["Mốc kết thúc"]
    D --> E["Ngoài vùng đo: đối chiếu kết quả"]
    E --> F{"Kết quả đúng?"}
    F -->|Có| G["Giữ quan sát và tổng hợp theo hợp đồng"]
    F -->|Không| H["Ghi sai hoặc lỗi, đánh dấu phiên không đạt"]
    C -->|Ngoại lệ| H
    G --> I["Đối chiếu ngưỡng và điều kiện bảo vệ"]
    H --> I
```

Việc đặt ranh giới là một phần của định nghĩa chỉ số. Nếu chuyển tạo fixture vào vùng đo ở bản B nhưng để ngoài ở bản A, hai số không còn trả lời cùng một câu hỏi.

### Ranh giới thành phần khác ranh giới ứng dụng

| Loại ứng dụng Python | Một câu hỏi đầu-cuối có thể có | Điều phép đo trong bài chưa bao phủ |
|---|---|---|
| CLI | Người dùng đợi từ lúc khởi động lệnh đến lúc nhận kết quả bao lâu? | Khởi động trình thông dịch, import, đọc và xuất dữ liệu |
| API qua WSGI hoặc ASGI | Một thao tác của người dùng hoàn tất sau bao lâu? | Máy chủ, hàng chờ, middleware, truyền dữ liệu, phụ thuộc |
| Tác vụ nền | Từ lúc công việc được ghi nhận đến lúc hoàn tất là bao lâu? | Thời gian đợi được nhận việc, chuẩn bị và lưu kết quả |

Bảng này chỉ phân biệt phạm vi, không hướng dẫn chạy phép thử trên một dịch vụ. Không suy ra đổi WSGI sang ASGI, đổi thư viện hay thêm tiến trình sẽ làm phép tính này nhanh hơn. Những quyết định đó cần bằng chứng của đúng vấn đề tương ứng.

## 5. Lập hợp đồng đo trước khi có đường cơ sở

**Hợp đồng đo** là bản mô tả đủ rõ để hai người hiểu cùng một con số theo cùng một cách. Nó trả lời đo gì, bỏ gì, bằng gì, trong điều kiện nào, và khi nào một mẫu không dùng được.

Hợp đồng học tập `local-summary-v1`:

| Trường | Giá trị hoặc quy tắc |
|---|---|
| Nguồn kết quả trong bài | Tổng hợp do đề bài cung cấp; không có phiên đo thật |
| Danh tính phép tính | Hàm cộng nhóm ở mục 4; A là đường cơ sở, B/C là ứng viên giả định |
| Danh tính dữ liệu | `fixture-v1`: 1.000 cặp `(i % 5, 1)` với `i` từ 0 đến 999 |
| Đơn vị quan sát | Một lần gọi hoàn tất của `summarize(rows)` |
| Tình trạng tiến trình | Đã import và tạo fixture trước vùng đo |
| Chính sách chuẩn bị | Quy ước dành 2 lần gọi chuẩn bị, tách khỏi 20 mẫu báo cáo; đây là thiết kế, không phải hoạt động đã chạy |
| Khối lượng tối đa theo thiết kế | 22 lần gọi hữu hạn cho một phiên thời gian; không đồng thời, không tăng quy mô để tìm giới hạn |
| Bộ mẫu báo cáo | 20 quan sát giả định cho mỗi A/B/C; không cộng dồn các tập hoặc coi là mẫu ghép cặp |
| Đồng hồ dự kiến | Chênh lệch `perf_counter_ns()`, lưu ns rồi đổi sang ms khi trình bày |
| Trạng thái GC | Giữ trạng thái đã ghi nhận giống nhau giữa các bản; không âm thầm thay đổi |
| Công cụ chẩn đoán | Không bật profiler hoặc theo dõi bộ nhớ trong phiên đánh giá thời gian |
| Ngoại lệ, kết quả sai | Ghi nhận số lần và đánh dấu phiên không đạt; không chỉ tính thời gian các lần thành công rồi kết luận đạt |
| Quan sát bất thường | Giữ mẫu gốc; chỉ loại theo lý do kỹ thuật đã định trước và có dấu vết, không vì nó chậm |
| Cách tính phân vị | Nearest-rank: sắp tăng dần, lấy vị trí `ceil(p × n)`, đếm từ 1 |
| Phiên bộ nhớ riêng | Cùng mã và fixture; theo dõi bắt đầu trước tạo fixture, giữ fixture trong phạm vi, reset đỉnh trước lời gọi, đọc đỉnh ngay sau lời gọi; so với 2 MiB; hiện chưa có số liệu |
| Quy tắc kết luận | Đạt khi đủ bộ mẫu hợp lệ, qua ngưỡng thời gian, đúng kết quả, không lỗi và có bằng chứng đạt điều kiện bộ nhớ |

Đỉnh bộ nhớ theo hợp đồng này vẫn bao gồm những khối của fixture còn sống được theo dõi sau khi reset đỉnh, không phải chỉ phần tăng thêm do hàm. Các bản phải giữ cùng phạm vi. `reset_peak()` đặt đỉnh về kích thước hiện tại của các khối đang theo dõi; nó không xóa dấu vết cấp phát. [Tài liệu Python về reset đỉnh](https://docs.python.org/3.12/library/tracemalloc.html#tracemalloc.reset_peak).

### Những thông tin phải đi kèm khi áp dụng ngoài bộ số tổng hợp

Một hồ sơ đo thật còn cần danh tính phiên bản mã, bản Python đầy đủ và implementation, phụ thuộc đã khóa, hệ điều hành, CPU, hạn mức tài nguyên và điều kiện máy. Ghi cả cấu hình logging, chế độ chạy, chính sách chuẩn bị và công cụ quan sát. Không ghi “Python 3” hoặc “máy cá nhân” rồi coi như đã đủ tái lập.

Trong bài này các trường môi trường thật đều là **chưa thu thập**. Không điền một model CPU, commit hay phiên bản vá giả để hồ sơ trông hoàn chỉnh. Bộ số tổng hợp chỉ hỗ trợ học cách diễn giải, không tạo ra bằng chứng thực nghiệm.

Một phiên “cold” có thể định nghĩa là bắt đầu từ tiến trình mới, còn phiên đã chuẩn bị chỉ quan sát phần việc sau chuẩn bị. Không trộn hai loại vào một phân phối mà không gắn nhãn. Hai lần chuẩn bị trong hợp đồng chỉ là quy ước minh họa, không bảo đảm mọi ứng dụng đã ổn định sau đúng hai lần.

## 6. Hiểu cách đặt đồng hồ mà chưa cần chạy phép đo

Mã minh họa dưới đây cho thấy ranh giới thời gian của một lần gọi. Không có vòng lặp đo, không có lệnh thực thi, và không dùng nó để tạo ra các số ở mục 7.

```python
from time import perf_counter_ns


def observe_once(rows: Rows) -> dict[str, int | bool]:
    start_ns = perf_counter_ns()
    result = summarize(rows)
    elapsed_ns = perf_counter_ns() - start_ns

    # Đối chiếu nằm ngoài khoảng thời gian đã chốt.
    correct = result == (200, 200, 200, 200, 200)
    return {"elapsed_ns": elapsed_ns, "correct": correct}
```

Nếu hàm phát sinh ngoại lệ, `observe_once` truyền ngoại lệ ra ngoài và không trả một quan sát thành công. Một bộ thu thập hoàn chỉnh phải ghi riêng lần thử bị lỗi; không được diễn giải việc thiếu bản ghi trả về thành “không có lỗi”. Đoạn minh họa chưa phải bộ chạy benchmark hoàn chỉnh.

Tên `_ns` là đơn vị biểu diễn, không hứa hẹn độ chính xác một nanosecond. Với thời gian rất ngắn, chi phí quan sát cũng cần được cân nhắc. Đổi đơn vị khi trình bày bằng `elapsed_ms = elapsed_ns / 1_000_000`; không chia cho 1.000 rồi gắn nhãn ms.

Phân biệt vai trò của ba công cụ trước khi chọn:

- **`timeit`** dành cho các đoạn mã nhỏ. Trong Python 3.12, nó loại thời gian `setup` khỏi vùng đo và mặc định tạm tắt garbage collection trong khoảng đo. Vì vậy kết quả của nó không tự động tương đương hợp đồng đang giữ trạng thái GC của ứng dụng. [Tài liệu Python về `timeit`](https://docs.python.org/3.12/library/timeit.html#timeit.Timer.timeit).
- **`cProfile`** giúp tìm nơi thời gian được phân bổ theo lời gọi hàm. Profiler có chi phí quan sát; tài liệu Python phân biệt profiling với benchmarking. Dùng nó để hình thành giả thuyết, không dùng trực tiếp số đo có profiler làm bằng chứng ứng viên nhanh hơn bao nhiêu. [Tài liệu Python về profiler](https://docs.python.org/3.12/library/profile.html#introduction-to-the-profilers).
- **`tracemalloc`** giúp xem các khối cấp phát được theo dõi. Trong thiết kế này, quan sát bộ nhớ là phiên riêng để không trộn điều kiện công cụ với phiên thời gian.

Không cần bật tất cả công cụ ngay từ đầu. Hợp đồng phải cho biết câu hỏi nào đang được trả lời trước khi công cụ cho ra một con số.

## 7. Đọc bộ kết quả tổng hợp trước khi nghĩ đến tối ưu

Dưới đây là ba bộ dữ liệu **giả lập cố định**, đơn vị **ms cho một lần gọi**. Chúng đã được sắp tăng dần để dễ tính. Đây không phải thứ tự thu thập theo thời gian, không chứa thông tin ghép cặp A/B, và không phải đầu ra của đoạn mã ở mục 6.

```text
A, đường cơ sở:
18, 19, 19, 20, 20, 20, 21, 21, 21, 22,
22, 22, 23, 23, 24, 24, 25, 27, 30, 50

B, ứng viên giả định:
16, 17, 17, 18, 18, 18, 19, 19, 19, 20,
20, 20, 21, 21, 22, 22, 23, 24, 25, 27

C, ứng viên giả định:
10, 10, 10, 10, 11, 11, 11, 11, 12, 12,
12, 12, 13, 13, 13, 13, 14, 14, 40, 45
```

Dữ kiện bổ sung của tình huống: cả A, B và C có 20/20 kết quả được đánh dấu đúng, không có lần lỗi hoặc thiếu mẫu trong bộ dữ liệu tổng hợp. **Không có kết quả bộ nhớ cho cả ba bản.** Đây cũng là dữ kiện cho sẵn, không phải tuyên bố đã chạy kiểm thử.

### Tính thống kê theo đúng quy ước

Với nearest-rank và `n = 20`:

- p50 lấy vị trí `ceil(0,50 × 20) = 10`.
- p95 lấy vị trí `ceil(0,95 × 20) = 19`.
- Trung bình bằng tổng 20 giá trị chia 20.

Ở bài này p50 được tính bằng quy ước nearest-rank đã khai báo. Không lặng lẽ đổi sang cách lấy trung bình hai phần tử giữa khi số mẫu chẵn. Các phương pháp nội suy phân vị khác có thể cho kết quả khác.

| Tập tổng hợp | n | Tổng thời gian (ms) | Trung bình (ms) | p50 (ms) | p95 (ms) | Lớn nhất (ms) |
|---|---:|---:|---:|---:|---:|---:|
| A | 20 | 471 | 23,55 | 22 | 30 | 50 |
| B | 20 | 406 | 20,30 | 20 | 25 | 27 |
| C | 20 | 297 | 14,85 | 12 | 40 | 45 |

Đoạn mã tham khảo để đọc cách định nghĩa phân vị, không cần thực thi cho bài tập:

```python
from math import ceil, isfinite


def nearest_rank_ms(values: list[float], p: float) -> float:
    if not values or not (0 < p <= 1):
        raise ValueError("Can mau va phan vi trong (0, 1]")
    if any(not isfinite(x) or x < 0 for x in values):
        raise ValueError("Thoi gian phai huu han va khong am")
    ordered = sorted(values)
    return ordered[ceil(p * len(ordered)) - 1]
```

### Đạt ngưỡng không giống được chấp nhận toàn bộ

- **A chưa đạt ngưỡng thời gian:** p95 = 30 ms, vượt 25 ms.
- **B đạt ngưỡng thời gian trên tập mẫu:** p95 = 25 ms, bằng mốc cho phép. Tuy nhiên chưa thể kết luận đạt toàn hợp đồng vì thiếu bằng chứng bộ nhớ.
- **C không đạt ngưỡng thời gian:** trung bình thấp nhất nhưng p95 = 40 ms. Cải thiện các lần nhanh không bù được việc tiêu chí đã chọn bị vi phạm.

Với B so A, mức giảm p95 là `(30 − 25) / 30 × 100% ≈ 16,7%`. Tỷ số `30 / 25 = 1,2` là tỷ số của hai p95, không nên viết thành “mọi lần gọi nhanh hơn 20%”. Với C, p95 tăng `(40 − 30) / 30 × 100% ≈ 33,3%` dù trung bình giảm.

Không lấy giá trị nhỏ nhất của bộ này để đại diện p95. Hướng dẫn xem giá trị nhỏ nhất trong `timeit` phục vụ việc khảo sát chi phí đoạn mã nhỏ trong các lần lặp, không thay thế tiêu chí phân phối độ trễ của hợp đồng này. [Lưu ý của tài liệu Python về diễn giải `timeit.repeat`](https://docs.python.org/3.12/library/timeit.html#timeit.Timer.repeat).

### Giới hạn của 20 mẫu

Trong bộ 20 giá trị, p95 là phần tử lớn thứ hai. Một thay đổi ở vài giá trị có thể làm kết luận đổi đáng kể. Mẫu lớn nhất của A là 50 ms dù p95 chỉ 30 ms; báo cáo p95 không được che giấu giá trị này nếu nó quan trọng với quyết định.

Hai mươi kết quả đúng cũng không chứng minh tỷ lệ đúng của ứng dụng là 100% ở mọi đầu vào. Bộ dữ liệu cân bằng này không đại diện cho mọi kích thước hoặc phân bố nhóm. Vì chỉ có các vector tổng hợp đã sắp xếp, cũng không thể đánh giá xu hướng theo thời gian, nhiễu máy hoặc ý nghĩa thống kê của chênh lệch thực nghiệm.

Kết luận vừa đủ là: **theo bộ số tổng hợp và quy tắc đã định, B qua cổng thời gian; A/C không qua; chưa bản nào có đủ bằng chứng qua toàn hợp đồng.**

## 8. Giữ đường cơ sở có thể so sánh

Đường cơ sở là hồ sơ của phiên bản tham chiếu trong một hợp đồng cụ thể, không chỉ một số “30 ms”. Hồ sơ tối thiểu liên kết:

```text
Phiên bản mã + dữ liệu + môi trường + ranh giới đo + chính sách quan sát
                                  ↓
                         mẫu gốc và tình trạng lỗi
                                  ↓
                    thống kê theo quy ước đã khai báo
                                  ↓
                        quyết định trong phạm vi đó
```

Trong bài, A là đường cơ sở **tổng hợp**. Khi viết báo cáo, phải giữ nhãn này; không gọi A là kết quả đo của một máy hoặc một bản phát hành có thật.

Các thay đổi sau làm mất khả năng so trực tiếp nếu không được xử lý rõ:

| Thay đổi giữa A và B | Vì sao có vấn đề | Cách ghi nhận đúng |
|---|---|---|
| 1.000 bản ghi thành 100 bản ghi | Công việc đã nhỏ hơn | Tạo kịch bản riêng, không nhận là tối ưu cùng bài toán |
| A tính cả tạo fixture, B không | Ranh giới khác nhau | Đồng nhất ranh giới hoặc đặt tên chỉ số khác |
| A là lần khởi động, B là sau chuẩn bị | Trạng thái ban đầu khác | Tách báo cáo cold và đã chuẩn bị |
| A có profiler, B không | Điều kiện quan sát khác | Không dùng cặp đó để định lượng cải thiện |
| A và B dùng runtime hoặc tài nguyên khác | Không biết phần chênh lệch do đâu | Gắn nhãn môi trường riêng; không quy hết cho mã |
| B bỏ một lần lỗi | Số mẫu thành công không phản ánh toàn bộ lần thử | Ghi lỗi và đánh giá lại tính hợp lệ của phiên |

Trong một kế hoạch đo thật hữu hạn, thứ tự xem xét các phiên bản và điều kiện máy cần được ghi trước để phát hiện lệch theo thời gian. Không tự xóa những lần chậm, không lặp đến khi có một lần đẹp, không đổi ngưỡng sau khi xem dữ liệu. Bài học này chỉ đánh giá hồ sơ và số liệu cho sẵn, không tổ chức phiên chạy đó.

## 9. Từ số đo đến giả thuyết tối ưu

Số đo xác nhận khoảng cách với mục tiêu; nó chưa tự giải thích nguyên nhân. Sau khi một đường cơ sở thật hợp lệ cho thấy thiếu hụt, bước tiếp theo là xây dựng một giả thuyết có thể bác bỏ.

Ví dụ cách viết, chưa phải kết luận về đoạn mã ở bài:

> Nếu một bước duyệt dữ liệu lặp lại chiếm phần đáng kể thời gian trong đúng thao tác cần cải thiện, loại bỏ lần duyệt thừa có thể giảm thời gian thành phần. Kết quả phải được so lại với cùng fixture, đầu ra và hợp đồng; thay đổi không được vượt điều kiện bộ nhớ.

Ngược lại, “dùng async cho nhanh” không chỉ ra phần nào chậm, chi phí nào giảm hoặc bằng chứng nào sẽ bác bỏ giả thuyết. Nếu chưa biết thời gian nằm ở đâu, thay đổi kiến trúc dễ làm tăng độ phức tạp mà chưa giúp mục tiêu.

Có thể ước lượng giới hạn lợi ích bằng một phân rã **cộng được, tuần tự, giả định**: thao tác có tổng 100 đơn vị thời gian, phần định sửa chỉ chiếm 10. Dù làm phần đó không tốn thời gian, tổng vẫn còn 90, nên mức giảm tối đa là 10%. Nếu phần đó nhanh gấp đôi thì tổng còn `90 + 10/2 = 95`, giảm 5%. Không dùng phép cộng này với các phân vị lấy độc lập hoặc các bước chồng lấp.

Một vòng ra quyết định hợp lý:

1. Chốt mục tiêu và điều kiện bảo vệ.
2. Chốt hợp đồng, kiểm tra tính đúng và lưu đường cơ sở.
3. Nếu thiếu hụt, tìm bằng chứng để ưu tiên một giả thuyết.
4. Thay đổi có phạm vi nhỏ, giữ nguyên ý nghĩa kết quả.
5. So sánh lại trong cùng hợp đồng và xem toàn bộ điều kiện bảo vệ.
6. Dừng khi đáp ứng nhu cầu với mức phức tạp chấp nhận được, hoặc khi bằng chứng chưa đủ để kết luận.

Với dữ liệu tổng hợp hiện tại, không được tuyên bố đã tìm thấy điểm nghẽn, đã tối ưu hàm hay đã sẵn sàng phát hành B. Phần việc đang làm là đánh giá chất lượng lập luận và hồ sơ đo.

## 10. Sản phẩm mẫu: báo cáo quyết định từ hồ sơ tổng hợp

### Đầu vào và đầu ra

Người rà soát nhận bảng thống kê A/B/C ở mục 7, hợp đồng `local-summary-v1` và yêu cầu xuất một báo cáo ngắn: bản nào qua cổng thời gian, bản nào đủ điều kiện kết luận đạt toàn hợp đồng? Đầu vào vẫn là 20 kết quả đúng, không lỗi cho mỗi bản và chưa có số bộ nhớ. Không thêm số đo hoặc dữ kiện môi trường thật.

Dưới đây là toàn bộ mã của sản phẩm minh họa `render_decision.py`, chỉ để đọc thiết kế. Nó nhận số thống kê đã cho, không đặt đồng hồ, không gọi `summarize`, không đọc tệp hay gọi mạng; bài không yêu cầu tạo tệp hoặc thực thi mã. Mã này chỉ trình bày quyết định, không thay thế việc lưu mẫu gốc và tính thống kê ở mục 7.

```python
CONTRACT = "local-summary-v1"
EXPECTED_COUNT = 20
P95_LIMIT_MS = 25
MEMORY_LIMIT_BYTES = 2 * 1024 * 1024

RECORDS = (
    {"name": "A", "count": 20, "correct": 20, "errors": 0,
     "p95_ms": 30, "peak_bytes": None},
    {"name": "B", "count": 20, "correct": 20, "errors": 0,
     "p95_ms": 25, "peak_bytes": None},
    {"name": "C", "count": 20, "correct": 20, "errors": 0,
     "p95_ms": 40, "peak_bytes": None},
)


def classify(item: dict) -> tuple[str, str]:
    if (item["count"] != EXPECTED_COUNT
            or item["correct"] != EXPECTED_COUNT
            or item["errors"] != 0):
        return "KHONG_HOP_LE", "KHONG_DAT"
    if item["p95_ms"] > P95_LIMIT_MS:
        return "KHONG_DAT", "KHONG_DAT"
    if item["peak_bytes"] is None:
        return "DAT", "CHUA_DU_BANG_CHUNG"
    if item["peak_bytes"] > MEMORY_LIMIT_BYTES:
        return "DAT", "KHONG_DAT"
    return "DAT", "DAT"


def render_report(records: tuple[dict, ...]) -> str:
    lines = [
        f"hop_dong={CONTRACT}",
        "nguon=so_lieu_tong_hop; moi_truong_that=chua_thu_thap",
        "ban | p95_ms | cong_thoi_gian | toan_hop_dong",
    ]
    for item in records:
        time_state, overall_state = classify(item)
        lines.append(
            f"{item['name']} | {item['p95_ms']} | "
            f"{time_state} | {overall_state}"
        )
    return "\n".join(lines)


if __name__ == "__main__":
    print(render_report(RECORDS))
```

Đầu ra suy ra từ dữ kiện và các nhánh điều kiện, **không phải kết quả đã chạy**:

```text
hop_dong=local-summary-v1
nguon=so_lieu_tong_hop; moi_truong_that=chua_thu_thap
ban | p95_ms | cong_thoi_gian | toan_hop_dong
A | 30 | KHONG_DAT | KHONG_DAT
B | 25 | DAT | CHUA_DU_BANG_CHUNG
C | 40 | KHONG_DAT | KHONG_DAT
```

### Phân tích thiết kế và trường hợp biên

1. **Tách hai cổng quyết định:** `cong_thoi_gian` chỉ xét bộ mẫu hợp lệ và ngưỡng p95; `toan_hop_dong` còn cần bộ nhớ. Cách này giữ lại thông tin B qua thời gian mà không biến nó thành ứng viên đã được nghiệm thu.
2. **Biểu diễn thiếu bằng chứng bằng `None`:** không dùng số 0 thay số bộ nhớ chưa có, vì 0 sẽ tạo một lần đạt giả. Báo cáo cũng giữ nhãn tổng hợp và môi trường chưa thu thập để không bị hiểu là đo thực nghiệm.
3. **Kiểm tra số mẫu, tính đúng và lỗi trước:** bản có 19 mẫu hoặc 1 kết quả sai không được qua cổng thời gian chỉ nhờ p95 thấp. Đây là điều kiện bảo vệ độc lập với tốc độ.
4. **Ngưỡng nằm trong hằng số có tên:** người rà soát đối chiếu trực tiếp 25 ms và 2 MiB với hợp đồng. Không đổi ngưỡng riêng cho B để làm báo cáo trông thuận lợi.

Trường hợp biên đã thể hiện ở B: **25 ms bằng ngưỡng vẫn đạt cổng thời gian**, nhưng thiếu bộ nhớ giữ kết luận ở `CHUA_DU_BANG_CHUNG`. Với A/C, vi phạm thời gian đã đủ kết luận không đạt hợp đồng, dù điều kiện bộ nhớ vẫn chưa được đánh giá. Nếu đầu vào bị thiếu trường hoặc không đúng kiểu, đây là lỗi hồ sơ: phải yêu cầu sửa hồ sơ thay vì diễn giải như một lần đạt; mã minh họa chỉ nhận các bản ghi nội bộ theo cấu trúc trên, không phải bộ kiểm định dữ liệu bên ngoài.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Chọn C vì trung bình 14,85 ms là nhỏ nhất | Đổi chỉ số quyết định sau khi xem kết quả; bỏ qua p95 40 ms vượt ngưỡng | Giữ tiêu chí p95 đã chốt: ghi C không đạt thời gian, đồng thời vẫn báo trung bình như thông tin bổ sung |
| So D có 100 bản ghi với A có 1.000 bản ghi rồi gọi là tối ưu | Hai bản thực hiện lượng công việc khác nhau nên chênh lệch không chỉ do mã | Gắn D thành kịch bản riêng; chỉ so cải thiện của kịch bản ban đầu khi cùng fixture 1.000 bản ghi và cùng ranh giới |
| Xóa 50 ms của A vì nó khác các mẫu còn lại | Chọn lọc kết quả làm báo cáo đẹp hơn mà không có bằng chứng mẫu vô hiệu | Giữ mẫu và giá trị lớn nhất; chỉ loại theo quy tắc kỹ thuật đã định trước, có lý do và dấu vết |
| Gọi 3 ms CPU của Q là thời gian chờ của người dùng | Nhầm loại đồng hồ; khoảng không dùng CPU không tự chỉ ra phụ thuộc gây chậm | Ghi riêng thời gian trôi qua 20 ms và CPU 3 ms; chưa quy nguyên nhân khi chưa có bằng chứng bổ sung |
| Chỉ lưu các lần thành công rồi ghi “không lỗi” | Lần thử lỗi hoặc thiếu kết quả biến mất khỏi mẫu, làm sai điều kiện bảo vệ | Ghi tổng lần thử, kết quả đúng, lỗi và thiếu mẫu riêng; đánh dấu phiên không đạt khi có lỗi hoặc thiếu kết quả |
| Ghi “1 MB” rồi coi là đạt giới hạn 2 MiB | Thiếu loại bộ nhớ, đơn vị và phạm vi; có thể nhầm hiện tại với đỉnh hoặc khối Python với toàn tiến trình | Yêu cầu số byte của đỉnh khối được theo dõi theo phiên riêng đã quy định; giữ trạng thái chưa đánh giá khi thiếu dữ kiện |
| Bật profiler cho A nhưng không bật cho B rồi tính phần trăm cải thiện | Chi phí công cụ khác nhau khiến hai số không còn cùng hợp đồng | Dùng profiler cho giả thuyết riêng; không định lượng cải thiện từ cặp điều kiện quan sát không đồng nhất |

## Bài thực hành

### Đề bài

Chỉ dùng dữ kiện trong bài. Không thực thi mã, không bổ sung số đo tự tạo. Mỗi bài dưới đây độc lập, dùng lại đúng bảng A/B/C và hợp đồng đã cho; đầu ra là câu trả lời hoặc phép tính có giải thích. Các bài đi từ đặt mục tiêu và tính toán đến xử lý hồ sơ thiếu hoặc không so sánh được.

1. Viết lại “báo cáo phải nhanh hơn” thành một mục tiêu có thao tác, dữ liệu, chỉ số, ngưỡng và điều kiện bảo vệ. Phân biệt ngân sách thành phần với ngân sách tổng.
2. Với tập A, xác định vị trí lấy p95, giá trị p95 và khoảng vượt ngưỡng theo ms. Vì sao trung bình A nhỏ hơn 25 ms mà A vẫn không đạt?
3. Tính mức giảm p95 của B so A và giải thích vì sao không được viết “ứng dụng nhanh hơn 16,7%” mà bỏ phạm vi.
4. Một người đề xuất C vì trung bình thấp nhất. Dùng hai con số để phản hồi theo mục tiêu đã chốt.
5. Có thể chấp nhận B theo toàn hợp đồng không? Nêu đúng dữ kiện còn thiếu, thay vì suy đoán nó đạt.
6. Bản D có số thời gian thấp hơn A nhưng chỉ dùng 100 bản ghi. Có thể gọi đó là cải thiện hiệu năng của cùng kịch bản không?
7. Một báo cáo bỏ giá trị 50 ms của A chỉ vì “khác các giá trị còn lại”. Quyết định đó sai ở đâu? Nêu cách xử lý đúng trong phạm vi dữ liệu cho sẵn.
8. Một hồ sơ chỉ ghi “bộ nhớ 1 MB” có đủ để xét điều kiện 2 MiB không? Nêu ít nhất hai thông tin phải làm rõ.

<details>
<summary>Đáp án gợi ý cho 8 bài thực hành</summary>

1. Mục tiêu phải nhắc một lần tính tổng trên fixture 1.000 bản ghi, p95 thời gian trôi qua không vượt 25 ms, đúng đầu ra, không lỗi và điều kiện đỉnh khối Python 2 MiB. Ngân sách tổng 50 ms chưa được xác nhận bằng phép đo thành phần.
2. Vị trí 19, p95 = 30 ms, vượt 5 ms. Trung bình 23,55 ms không phải chỉ số quyết định đã chọn.
3. Khoảng 16,7% trên p95 của thành phần và fixture này, từ `(30 − 25) / 30 × 100%`. Không có số đo toàn ứng dụng, bằng chứng thực nghiệm hoặc tính đại diện cho các đầu vào khác.
4. C có trung bình 14,85 ms nhưng p95 = 40 ms, lớn hơn ngưỡng 25 ms. Ưu tiên trung bình lúc này là đổi tiêu chí sau khi xem kết quả.
5. Chưa. B qua cổng thời gian với p95 = 25 ms và có dữ kiện đúng/không lỗi cho sẵn; chưa có dữ liệu phiên bộ nhớ riêng.
6. Không. Kích thước công việc thay đổi; đó là kịch bản khác. Cần cùng 1.000 bản ghi để trả lời câu hỏi ban đầu.
7. Chậm không tự làm một quan sát vô hiệu. Giữ nguyên 50 ms vì đề không cung cấp bằng chứng lỗi thu thập hoặc quy tắc loại hợp lệ. Ghi rõ giá trị lớn nhất trong báo cáo.
8. Chưa đủ. Cần loại bộ nhớ, đơn vị chính xác, ranh giới quan sát, trạng thái fixture/công cụ và đó là hiện tại hay đỉnh. Không chuyển một số không rõ nghĩa thành kết luận đạt.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao chênh lệch giữa thời gian trôi qua và thời gian CPU không đủ để kết luận một cơ sở dữ liệu đang chậm?
2. Hậu tố `_ns` có bảo đảm đồng hồ chính xác đến một nanosecond không?
3. Vì sao không nên trộn quan sát “cold” và quan sát đã chuẩn bị vào một phân phối không gắn nhãn?
4. Tổng p95 của các bước có luôn bằng p95 của toàn thao tác không? Phép cộng nào ở mục 9 mới được cho phép?
5. Báo cáo từ `cProfile` và báo cáo so sánh tốc độ có trả lời cùng một câu hỏi không?
6. Các vector thời gian tổng hợp đã sắp tăng dần có đủ để kết luận chênh lệch A/B có ý nghĩa thống kê trên máy thật không?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Không có dấu vết quy thời gian cho cơ sở dữ liệu; CPU của tiến trình không mô tả riêng từng phụ thuộc. Khoảng chênh lệch chỉ gợi ý cần thêm bằng chứng đúng thành phần, không xác nhận nguyên nhân.
2. Không. `_ns` cho biết đơn vị số nguyên được biểu diễn; độ phân giải và độ chính xác thực tế còn phụ thuộc đồng hồ và môi trường. Không biến đơn vị lưu trữ thành bảo đảm độ chính xác.
3. Hai nhóm có trạng thái ban đầu khác nhau, ví dụ có hoặc không gồm chi phí khởi động. Trộn chúng mà mất nhãn làm chỉ số không còn trả lời rõ một tình huống sử dụng cụ thể.
4. Không. Các phân vị độc lập không có tính cộng như vậy. Mục 9 chỉ cộng những phần thời gian tuần tự, không chồng lấp trong một phân rã giả định cộng được, nên mới dùng được phép tính `90 + 10/2`.
5. Không. Profiler giúp xác định nơi thời gian được phân bổ và hình thành giả thuyết; chính nó có chi phí quan sát. Định lượng thay đổi tốc độ cần hai bộ kết quả trong cùng hợp đồng, không lấy trực tiếp số có profiler làm bằng chứng cải thiện.
6. Không. Đây không phải quan sát thực nghiệm và thứ tự thu thập đã không tồn tại trong dữ kiện. Chỉ được áp dụng quy tắc tính và quyết định của bài, không suy ra nhiễu máy, xu hướng hay độ chắc chắn thống kê cho một hệ thống thật.

</details>

## Checklist nghiệm thu

- [ ] Mục tiêu nêu rõ một lần tính tổng, fixture 1.000 bản ghi, p95 thời gian trôi qua và ngưỡng 25 ms đã chốt trước.
- [ ] Ranh giới bao gồm lời gọi `summarize` nhưng không gồm tạo fixture, đối chiếu kết quả hay trình bày báo cáo ở cả các bản so sánh.
- [ ] Hồ sơ gắn đúng `local-summary-v1`, `fixture-v1` và nhãn dữ liệu tổng hợp; thông tin môi trường thật chưa thu thập không bị điền giả.
- [ ] Bộ mẫu được giữ nguyên 20 giá trị cho mỗi A/B/C, có ghi tình trạng đúng, lỗi và thiếu kết quả; không xóa một mẫu chỉ vì chậm.
- [ ] p50/p95 dùng nearest-rank với vị trí tương ứng 10/19 cho n = 20, không đổi sang phép nội suy khác khi so sánh.
- [ ] Các số thời gian giữ đúng đơn vị ns hoặc ms; thời gian CPU không bị gọi nhầm là thời gian chờ.
- [ ] Phiên thời gian và phiên theo dõi bộ nhớ được tách trong hợp đồng; cặp so sánh không khác nhau về profiler, GC hoặc trạng thái chuẩn bị.
- [ ] Điều kiện bộ nhớ ghi rõ đỉnh khối Python được theo dõi, phạm vi fixture và ngưỡng 2 MiB; chưa có số liệu vẫn ghi chưa đánh giá.
- [ ] Kết luận tách cổng thời gian khỏi toàn hợp đồng: A/C không qua thời gian, B qua thời gian nhưng chưa đủ bằng chứng bộ nhớ.
- [ ] Báo cáo không suy từ thành phần sang toàn ứng dụng, từ fixture sang mọi đầu vào hoặc từ số tổng hợp sang hiệu năng đã đo thật.
- [ ] Phần thực hành chỉ yêu cầu phân tích dữ kiện cho sẵn, không yêu cầu chạy mã, gọi mạng, tạo tải hay tìm giới hạn tài nguyên.

## 11. Mẫu kết luận có thể kiểm chứng

Một kết luận tốt giữ cả bằng chứng và giới hạn của nó:

> Với `local-summary-v1`, dữ liệu tổng hợp A có p95 30 ms, chưa đạt ngưỡng 25 ms. B có p95 25 ms, giảm khoảng 16,7% so với A trên cùng chỉ số; C có p95 40 ms nên không đạt dù trung bình thấp hơn. Các bộ dữ liệu đều được đề bài đánh dấu 20/20 kết quả đúng và không lỗi. Chưa có dữ liệu bộ nhớ nên chưa ứng viên nào được xác nhận qua toàn hợp đồng. Đây là phân tích số liệu học tập, không phải bằng chứng tốc độ hoặc khả năng phát hành của ứng dụng thật.

Trước khi dùng một báo cáo để quyết định thay đổi mã, kiểm tra: có mục tiêu chốt trước không; ranh giới có trùng nhau không; dữ liệu và môi trường có danh tính không; mẫu gốc và lỗi có được giữ không; phương pháp thống kê có công khai không; và kết luận có vượt quá bằng chứng không.

Điểm cần mang sang các bài tối ưu tiếp theo là: **định nghĩa thế nào là đủ tốt trước, giữ một đường cơ sở có thể so sánh, rồi mới sửa phần việc có bằng chứng là đáng sửa**.

## Tài liệu tham khảo

Các hành vi API trong bài được đối chiếu với tài liệu nhánh Python 3.12. Không coi nhánh này là tuyên bố về phiên bản mới nhất; khi đổi runtime, ghi lại phiên bản thực tế và đối chiếu tài liệu tương ứng.

- [Python 3.12: `time`, đồng hồ và đơn vị](https://docs.python.org/3.12/library/time.html)  
  Tra cứu ý nghĩa của `perf_counter_ns()` và `process_time_ns()` để chọn đúng loại thời gian và đơn vị.
- [Python 3.12: `timeit`, ranh giới setup và chính sách GC](https://docs.python.org/3.12/library/timeit.html)  
  Đối chiếu phần việc bị loại khỏi vùng đo, hành vi GC và giới hạn khi diễn giải kết quả lặp.
- [Python 3.12: profiler, vai trò và chi phí quan sát](https://docs.python.org/3.12/library/profile.html)  
  Tra cứu sự khác nhau giữa profiling và benchmarking khi chọn bằng chứng cho giả thuyết tối ưu.
- [Python 3.12: `tracemalloc`, kích thước hiện tại và đỉnh các khối được theo dõi](https://docs.python.org/3.12/library/tracemalloc.html)  
  Đối chiếu `get_traced_memory()` và `reset_peak()` để xác định đúng loại bộ nhớ, phạm vi và ý nghĩa của đỉnh.
