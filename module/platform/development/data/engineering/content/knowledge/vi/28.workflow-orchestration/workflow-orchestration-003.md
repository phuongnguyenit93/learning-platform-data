# Phân biệt thời gian lịch, khoảng dữ liệu và thời điểm thực thi

Một workflow mang nhãn “ngày 10” có thể bắt đầu vào ngày 11 và được chạy lại vào ngày 15. Nó vẫn phải xử lý dữ liệu của ngày 10 nếu đó là khoảng dữ liệu được yêu cầu. Nếu task lấy ngày hiện tại của máy để chọn phân vùng, lần chạy lại có thể tạo một báo cáo khác mà không báo lỗi.

Đối với hệ thống dữ liệu, cần trả lời riêng ba câu hỏi: **khi nào được lên lịch**, **xử lý dữ liệu thuộc khoảng nào**, và **thực sự chạy lúc nào**. Ba câu trả lời giúp xây luồng thu thập, biến đổi và xuất bản có thể chạy bù, theo dõi độ trễ và tái lập kết quả.

Bài dùng các ngày, mốc giờ và số liệu **giả định để học**, không mô tả một lịch vận hành có thật. Các ví dụ API đối chiếu với Airflow 2.10.5, không phải khuyến nghị chọn phiên bản mới nhất. Không có đoạn mã hay workflow nào được thực thi trong bài.

## 1. Từ vựng cần thống nhất trước khi thiết kế lịch

| Khái niệm | Ý nghĩa trong bài | Không nên suy ra |
|---|---|---|
| Quy tắc lịch — schedule | Cách xác định các lần chạy, chẳng hạn mỗi ngày theo một múi giờ | Mọi task bắt đầu đúng giây lịch |
| Mốc đủ điều kiện theo lịch | Thời điểm bộ lập lịch được phép tạo hoặc đưa lần chạy đó vào xử lý theo quy tắc đã chọn | Đầu vào chắc chắn đầy đủ |
| Khoảng dữ liệu — data interval | Khoảng [S,E) mà phép xử lý được giao phụ trách | Task tự động lọc nguồn theo S,E |
| Nhãn logic của lần chạy | Giá trị dùng để gắn danh tính logic trong hệ điều phối | Thời điểm worker bắt đầu chạy |
| Thời điểm thực thi | Những mốc task thật sự xếp hàng, bắt đầu, kết thúc hoặc thử lại | Ngày nghiệp vụ cần xử lý |
| Thời điểm xuất bản | Lúc kết quả đã đạt điều kiện sử dụng và được công bố | Lúc task đầu tiên bắt đầu |

Cụm “thời gian lịch” thường bị dùng cho cả biểu thức cron và giờ dự kiến. Khi trao đổi, nên nói đầy đủ “cron theo múi giờ nào”, “mốc lịch của lần chạy nào”, “khoảng dữ liệu nào” thay vì chỉ nói “ngày chạy”.

Trong một hệ điều phối cụ thể, tên trường có thể khác. Airflow có data_interval_start, data_interval_end và logical_date; tài liệu template khuyên dùng hai giới hạn khoảng dữ liệu để chọn lát dữ liệu thay vì suy ngữ nghĩa từ nhãn logical_date. [Tham chiếu biến ngữ cảnh Airflow 2.10.5](https://airflow.apache.org/docs/apache-airflow/2.10.5/templates-ref.html).

### Một lần chạy có nhiều mốc thực thi

~~~text
Khoảng dữ liệu:  S ============================== E

Sau khi đủ điều kiện:
mốc lịch -> tạo run -> xếp hàng -> bắt đầu task
                                  |
                                  v
                              lỗi -> chờ retry -> thử lại
                                                   |
                                                   v
                                      kiểm tra -> xuất bản
~~~

Hàng đầu mô tả dữ liệu, hàng sau mô tả vận hành. Không kéo S hoặc E đi theo worker chỉ vì hệ thống bị chậm.

Một DAG có thể gồm nhiều task với giờ bắt đầu và kết thúc riêng. Muốn nói “workflow chạy trong bao lâu”, phải định nghĩa đang đo từ lúc tạo run, lúc task đầu tiên bắt đầu hay lúc bắt đầu lần thử thành công.

## 2. Tình huống giả định: báo cáo đơn hàng theo ngày UTC

Định nghĩa sản phẩm:

- Dataset đích là sales_daily.
- Kỳ ngày D dùng ngày lịch UTC, từ 00:00 của D đến 00:00 ngày tiếp theo.
- Chọn đơn hàng theo cột order_event_at, biểu diễn thời điểm nghiệp vụ.
- Giới hạn đầu được bao gồm, giới hạn cuối bị loại: S ≤ order_event_at < E.
- Bản báo cáo chỉ được công bố sau khi dữ liệu ứng viên đã được kiểm tra.
- Nguồn đầu vào dùng một snapshot hoặc manifest được chọn cho lần xây; phiên bản đó được ghi lại.
- Retry không thay đổi S,E hoặc tự chuyển sang ngày của đồng hồ máy.

Lần chạy đang xét phụ trách **D=2030-04-10**, nên:

~~~text
S = 2030-04-10T00:00:00Z
E = 2030-04-11T00:00:00Z

Khoảng dữ liệu = [S,E)
Phân vùng đầu ra = ngày UTC 2030-04-10
~~~

Giả sử dùng một timetable theo khoảng dữ liệu hằng ngày, có biên lúc 00:00 UTC. Mốc đủ điều kiện cho khoảng này là E. Nhãn logical date của loại lịch đang xét gắn với S; nó không phải 00:47 của lần thực thi bên dưới.

Trong Airflow, DAG run theo lịch khoảng dữ liệu thường được lên lịch sau khi khoảng kết thúc; start_date đặt mốc đầu khoảng đầu tiên, không phải lệnh bắt đầu task ngay tại giá trị đó. [DAG run và data interval trong Airflow 2.10.5](https://airflow.apache.org/docs/apache-airflow/2.10.5/core-concepts/dag-run.html#data-interval).

### Trace vận hành được cho

Mọi mốc dưới đây thuộc **2030-04-11 UTC**. Bản nguồn được chọn đã sẵn sàng lúc 00:02. Thời điểm tạo run, xếp hàng và thực thi là dữ kiện giả định, không phải bảo đảm độ trễ của Airflow.

| Mốc | Thời điểm | Ý nghĩa |
|---|---|---|
| Kết thúc khoảng dữ liệu, đủ điều kiện theo lịch | 00:00 | E |
| Manifest nguồn sẵn sàng | 00:02 | Có thể kiểm tra phiên bản đầu vào cần dùng |
| Run được tạo | 00:03 | Bộ điều phối đã ghi nhận lần chạy |
| Task trích xuất vào hàng đợi lần đầu | 00:05 | Chưa có worker thực thi |
| Lần thử đầu bắt đầu | 00:47 | Worker bắt đầu trích xuất |
| Lần thử đầu thất bại | 00:52 | Chạy được 5 phút |
| Hết khoảng chờ retry | 01:02 | Đủ điều kiện thử lại sau 10 phút |
| Lần thử thứ hai bắt đầu | 01:09 | Chờ thêm 7 phút để thực thi |
| Trích xuất lần hai hoàn tất | 01:16 | Lần thử này chạy 7 phút |
| Kiểm tra hoàn tất | 01:19 | Kiểm tra mất 3 phút |
| Công bố hoàn tất | 01:24 | Bước xuất bản mất 5 phút |

Từ trace này, chưa thể kết luận task trích xuất “mất 84 phút”. Có 84 phút từ E đến công bố, nhưng thời gian ấy gồm lập lịch, xếp hàng, retry, kiểm tra và xuất bản.

## 3. Đề tính tay trước khi xem phần tự đối chiếu

Hãy trả lời bằng chính dữ kiện ở phần 2:

1. Nhãn ngày của phân vùng đầu ra là 2030-04-10 hay 2030-04-11?
2. Khoảng dữ liệu có đổi khi lần thử đầu bắt đầu trễ 47 phút so với E không?
3. Lần thử thứ hai phải tiếp tục dùng S,E nào?
4. Tính thời gian chờ hàng đợi lần đầu, thời gian chạy của từng lần thử và thời gian từ tạo run đến công bố.
5. Nếu yêu cầu công bố trước 01:00 ngày 11 UTC, lần chạy này trễ bao lâu?
6. Nếu chạy lại cùng kỳ vào ngày 15, dùng “ngày hiện tại trừ một ngày” có còn chọn đúng kỳ không?

Phần tiếp theo giải các câu hỏi này và mở rộng sang cấu hình lịch, múi giờ và dữ liệu đến muộn.

## 4. Tự đối chiếu: nhãn dữ liệu không đi theo ngày thực thi

Phân vùng đúng là 2030-04-10. Khoảng dữ liệu giữ nguyên:

~~~text
[2030-04-10T00:00:00Z, 2030-04-11T00:00:00Z)
~~~

Cả hai lần thử đều xử lý khoảng đó. Bắt đầu lúc 00:47 hoặc 01:09 ngày 11 không chuyển dữ liệu sang kỳ ngày 11.

Các phép đo từ trace:

| Phép đo được định nghĩa trong bài | Cách tính | Kết quả |
|---|---|---:|
| Độ trễ tạo run sau mốc lịch | 00:03 − 00:00 | 3 phút |
| Chờ trước khi vào hàng đợi đầu tiên | 00:05 − 00:03 | 2 phút |
| Chờ hàng đợi lần đầu | 00:47 − 00:05 | 42 phút |
| Thời gian chạy lần thử đầu | 00:52 − 00:47 | 5 phút |
| Khoảng chờ retry được quy định | 01:02 − 00:52 | 10 phút |
| Chờ sau khi đủ điều kiện retry | 01:09 − 01:02 | 7 phút |
| Thời gian chạy lần thử thành công | 01:16 − 01:09 | 7 phút |
| Từ task đầu bắt đầu đến công bố | 01:24 − 00:47 | 37 phút |
| Từ tạo run đến công bố | 01:24 − 00:03 | 81 phút |
| Từ cuối khoảng dữ liệu đến công bố | 01:24 − 00:00 | 84 phút |

Các task có tổng thời gian thực thi giả định là 5+7+3+5=20 phút. Nó khác 37 phút của khoảng từ task đầu tới công bố, vì khoảng đó còn chứa chờ retry và chờ lần thực thi kế tiếp.

Nếu hạn công bố là 01:00, kết quả xuất bản lúc 01:24 trễ 24 phút. Không đổi hạn sang “một giờ sau lúc task bắt đầu” nếu hợp đồng nghiệp vụ quy định hạn theo cuối kỳ dữ liệu.

Đây là các phép đo được định nghĩa cho bài, không khẳng định mọi trường duration hay scheduler delay của mọi công cụ có cùng công thức. Khi làm dashboard, cần ghi rõ mốc bắt đầu và kết thúc của từng chỉ số.

### Không chỉ nhìn một thời lượng chung

Trace cho thấy chờ hàng đợi lần đầu đã chiếm 42 phút, lớn hơn tổng 20 phút thực thi của các task. Chỉ tối ưu câu SQL chưa giải quyết được toàn bộ độ trễ công bố.

Tuy nhiên, trace không tự giải thích **vì sao** chờ 42 phút. Có thể thiếu worker, bị giới hạn tài nguyên hoặc còn nguyên nhân khác. Cần log scheduler, executor và hệ tính toán để xác định, không đoán nguyên nhân chỉ từ hai timestamp.

## 5. Lọc dữ liệu bằng khoảng tường minh

Một truy vấn tham số hóa cho định nghĩa của ví dụ:

~~~sql
SELECT
    order_id,
    customer_id,
    order_event_at,
    amount
FROM source_orders_snapshot
WHERE order_event_at >= :interval_start
  AND order_event_at <  :interval_end;
~~~

Hai tham số được lấy từ hợp đồng lần chạy, không phải từ đồng hồ máy. Cần truyền timestamp có múi giờ hoặc chuẩn UTC phù hợp kiểu dữ liệu của hệ quản trị; cú pháp bind cụ thể tùy driver. source_orders_snapshot trong ví dụ là nguồn đã được chọn phiên bản, không phải tên bảng bắt buộc của một sản phẩm.

| order_event_at | Thuộc kỳ ngày 2030-04-10 UTC? | Giải thích |
|---|---|---|
| 2030-04-09T23:59:59Z | Không | Trước S |
| 2030-04-10T00:00:00Z | Có | Đúng biên đầu |
| 2030-04-10T12:30:00Z | Có | Nằm trong khoảng |
| 2030-04-10T23:59:59.999Z | Có nếu kiểu dữ liệu biểu diễn được độ chính xác đó | Trước E |
| 2030-04-11T00:00:00Z | Không | Đúng biên cuối, thuộc kỳ tiếp theo |

Dùng [S,E) giúp hai kỳ liền kề không cùng nhận bản ghi ở biên. Không cần tạo “23:59:59 cuối ngày” phụ thuộc độ chính xác giây, mili giây hoặc micro giây.

Điều kiện BETWEEN thường bao gồm cả hai đầu trong SQL. Nếu dùng BETWEEN S AND E cho hai kỳ liền kề, bản ghi đúng E có thể bị chọn hai lần. Cách viết >= S và < E làm rõ yêu cầu của bài.

### Chọn đúng cột thời gian

Data interval không tự quyết định cột cần lọc. Cần đặt câu hỏi nghiệp vụ trước:

| Cột thời gian dùng để chọn | Câu hỏi được trả lời |
|---|---|
| order_event_at | Đơn hàng phát sinh trong kỳ nào? |
| received_at | Hệ tiếp nhận đã nhận bản ghi trong kỳ nào? |
| updated_at hoặc vị trí CDC | Bản ghi thay đổi trong phạm vi đồng bộ nào? |
| snapshot_as_of | Hệ thống nguồn được quan sát ở phiên bản hoặc thời điểm nào? |

Một job CDC lấy các thay đổi mới có thể dùng cập nhật hoặc vị trí log, sau đó sửa các phân vùng event time cũ. Không gán cùng ý nghĩa cho khoảng trích xuất CDC và kỳ doanh thu mà nó tác động.

Trong bài, sales_daily được nhóm theo order_event_at. Nếu nguồn không hỗ trợ truy vấn lại theo thời điểm nghiệp vụ, cần một lớp lưu trữ lịch sử hoặc quy trình cập nhật phù hợp. Đổi sang received_at chỉ để truy vấn dễ hơn sẽ đổi định nghĩa báo cáo.

## 6. Lịch lúc 02:00 không mặc nhiên nghĩa là dữ liệu ngày trước

Giả sử quy tắc nghiệp vụ là:

~~~text
Mỗi ngày lúc 02:00 UTC:
    xử lý ngày UTC vừa kết thúc lúc 00:00
~~~

Quy tắc đó có hai phần: một **mốc kích hoạt 02:00** và một **khoảng mục tiêu 00:00–00:00**. Không nên gộp chúng thành một biểu thức cron rồi suy ngược phần còn lại.

Với timetable tạo khoảng giữa hai mốc cron 02:00 liên tiếp, một lần chạy đủ điều kiện lúc 2030-04-11 02:00 có thể mang khoảng:

~~~text
[2030-04-10T02:00:00Z, 2030-04-11T02:00:00Z)
~~~

Khoảng này khác ngày UTC:

~~~text
[2030-04-10T00:00:00Z, 2030-04-11T00:00:00Z)
~~~

Nó bỏ hai giờ đầu ngày 10 và thêm hai giờ đầu ngày 11 nếu dùng trực tiếp để lọc event time.

Airflow có các timetable khác nhau: CronDataIntervalTimetable tạo khoảng giữa các mốc cron và lên lịch ở cuối khoảng; CronTriggerTimetable tập trung vào mốc kích hoạt, có thể nhận khoảng tĩnh khi cấu hình. Vì vậy cùng cron chưa mô tả đủ ngữ nghĩa khoảng dữ liệu. [Timetables trong Airflow 2.10.5](https://airflow.apache.org/docs/apache-airflow/2.10.5/authoring-and-scheduling/timetable.html).

Có thể thiết kế một trong các cách sau, tùy yêu cầu và công cụ:

- Lịch khoảng dữ liệu ngày ở 00:00, sau đó chờ điều kiện nguồn sẵn sàng trước khi xử lý.
- Timetable tùy biến mô tả đúng khoảng ngày cùng độ trễ đủ điều kiện hai giờ.
- Một lịch kích hoạt riêng, kèm bộ phân giải khoảng nghiệp vụ tường minh; lưu cả khoảng của scheduler và khoảng mục tiêu nếu chúng khác nhau.

Nếu chọn cách cuối, các task phải thống nhất dùng một hợp đồng khoảng mục tiêu đã kiểm tra. Không để mỗi task tự “trừ ngày” theo cách riêng.

Chờ hai giờ cũng không chứng minh dữ liệu đã hoàn tất. Khoảng chờ là chính sách vận hành; tính đầy đủ cần dấu chốt nguồn hoặc điều kiện kiểm tra cụ thể.

## 7. Múi giờ của lịch, dữ liệu và giao diện là ba lựa chọn riêng

Nếu nghiệp vụ dùng ngày UTC, S và E ở phần 2 là đúng. Nếu nghiệp vụ dùng ngày theo một múi giờ khác, phải dựng hai biên trong múi giờ nghiệp vụ rồi chuyển sang timestamp dùng để truy vấn.

Xét một quy ước giả định khác: ngày nghiệp vụ theo **độ lệch cố định UTC+07:00**. Ngày 2030-04-10 có biên:

~~~text
Theo ngày nghiệp vụ:
S = 2030-04-10T00:00:00+07:00
E = 2030-04-11T00:00:00+07:00

Cùng hai thời điểm đó, biểu diễn bằng UTC:
S = 2030-04-09T17:00:00Z
E = 2030-04-10T17:00:00Z
~~~

Đây là một quy ước minh họa, không suy ra từ nơi người dùng đang sống. Nó cũng không thay đổi ví dụ UTC chính của bài; hai ca phải được tính độc lập.

Một bản ghi lúc 2030-04-10T18:00:00Z thuộc ngày 10 theo UTC nhưng đã là 01:00 ngày 11 theo UTC+07:00. Dùng DATE(timestamp) theo múi giờ mặc định của session có thể gán sai phân vùng nếu session khác quy ước nghiệp vụ.

| Cấu hình cần ghi rõ | Vai trò |
|---|---|
| Múi giờ nghiệp vụ | Xác định ngày, tuần hoặc kỳ báo cáo |
| Múi giờ lịch | Diễn giải các mốc cron/timetable |
| Kiểu và múi giờ của timestamp nguồn | Diễn giải dữ liệu để so sánh S,E |
| Múi giờ hiển thị | Giúp người vận hành đọc log và giao diện |
| Chuẩn lưu metadata | Giúp các hệ so sánh cùng một thời điểm |

Giao diện hiển thị một mốc bằng giờ địa phương không có nghĩa khoảng dữ liệu đã đổi. Khi chẩn đoán, đối chiếu timestamp đầy đủ có offset hoặc dạng UTC, không chỉ chụp một nhãn giờ.

Airflow dùng timestamp UTC trong cơ sở dữ liệu nội bộ và hỗ trợ DAG có múi giờ. Datetime không kèm múi giờ có thể bị diễn giải bằng múi giờ mặc định. [Tài liệu múi giờ Airflow 2.10.5](https://airflow.apache.org/docs/apache-airflow/2.10.5/authoring-and-scheduling/timezone.html).

### Ngày lịch và 24 giờ có thể khác nhau

Đối với múi giờ có đổi giờ mùa hè, một ngày địa phương có thể dài 23 hoặc 25 giờ. Giờ trên đồng hồ cũng có thể không tồn tại hoặc lặp lại ở thời điểm chuyển đổi. Bài không gắn một ngày chuyển đổi cụ thể; khi triển khai phải kiểm tra theo cơ sở dữ liệu múi giờ của môi trường.

Hai yêu cầu dưới đây cần được phân biệt:

~~~text
A. Mỗi ngày địa phương từ 00:00 đến 00:00 ngày kế tiếp.
B. Mỗi khoảng thời lượng đúng 24 giờ kể từ một mốc UTC.
~~~

Nếu chọn A, tính biên kế tiếp bằng lịch trong múi giờ đã định rồi đổi sang UTC. Không mặc nhiên đặt E=S+24 giờ UTC. Với lịch theo vùng địa lý, tên múi giờ cùng quy tắc của nó có ý nghĩa khác với một offset cố định.

Một phép thử lịch cần đi qua ranh giới đổi tháng, năm và các ngày chuyển đổi giờ có liên quan. Đừng chỉ thử một ngày giữa tháng rồi suy ra mọi khoảng đều dài 86.400 giây.

## 8. Retry, catchup và backfill giữ kỳ dữ liệu như thế nào?

Ba thao tác đều có thể làm một khoảng lịch sử được xử lý sau thời điểm ban đầu, nhưng mục đích khác nhau:

| Thao tác | Mục đích trong bài | Điều cần giữ hoặc xác định |
|---|---|---|
| Retry | Thử lại một task vừa thất bại trong cùng công việc | Khoảng mục tiêu, phiên bản đầu vào và tác động ghi |
| Catchup | Tạo công việc theo các khoảng lịch chưa được lập/xử lý như chính sách scheduler quy định | Chuỗi khoảng do lịch tạo, trạng thái lịch sử và cấu hình catchup |
| Backfill | Chủ động xử lý một tập khoảng lịch sử | Phạm vi cụ thể, input/code version và chính sách xuất bản |

Airflow có tham số catchup để chọn hành vi lập các khoảng lịch còn tồn hoặc chỉ khoảng gần nhất theo lịch. Cần cấu hình và kiểm tra rõ, không dựa vào một mặc định được nhớ từ môi trường khác. [Tham số DAG Airflow 2.10.5](https://airflow.apache.org/docs/apache-airflow/2.10.5/_api/airflow/models/dag/index.html).

Catchup không tự đồng nghĩa “thử lại mọi task lịch sử đang failed”. Một run đã tồn tại nhưng lỗi có thể cần retry hoặc thao tác chạy lại thích hợp. Phải đối chiếu cả lịch các khoảng lẫn trạng thái những lần chạy đã có.

### Ví dụ khoảng lịch sử

Giả sử đến 2030-04-15T00:00:00Z, bốn khoảng ngày UTC dưới đây đã kết thúc và chưa được tạo lần chạy. Đây là lịch sử giả định riêng cho phép so sánh, không cộng thêm vào trace ở phần 2.

| Kỳ dữ liệu | S | E |
|---|---|---|
| Ngày 11 | 2030-04-11 00:00Z | 2030-04-12 00:00Z |
| Ngày 12 | 2030-04-12 00:00Z | 2030-04-13 00:00Z |
| Ngày 13 | 2030-04-13 00:00Z | 2030-04-14 00:00Z |
| Ngày 14 | 2030-04-14 00:00Z | 2030-04-15 00:00Z |

Với chính sách yêu cầu bù đủ các khoảng này, cần bốn công việc có bốn cặp S,E khác nhau. Dù chúng cùng được thực thi trong ngày 15, không công việc nào được tự chuyển sang lọc “ngày 14” chỉ vì dùng ngày hôm qua của máy.

Cho chạy đồng thời hay lần lượt là quyết định tài nguyên và phụ thuộc. Nếu mỗi ngày độc lập, có thể xử lý song song trong giới hạn thích hợp. Nếu ngày sau cần số dư cuối ngày trước, phải giữ quan hệ đó; chạy nhiều worker hơn không loại bỏ được phụ thuộc dữ liệu.

### Ngày hiện tại chỉ phù hợp cho một số mục đích

Đồng hồ hiện tại có thể dùng để ghi log “bắt đầu thực thi lúc nào”, đo timeout hoặc đánh giá thời hạn xuất bản. Nó không nên tự chọn S,E cho một lần chạy lịch sử đã có hợp đồng.

Airflow khuyến nghị task chạy lại dùng phân vùng cụ thể và tránh chọn input bằng “latest” hoặc now() cho phép tính trọng yếu. [Thực hành tạo task Airflow 2.10.5](https://airflow.apache.org/docs/apache-airflow/2.10.5/best-practices.html#creating-a-task).

Giả sử ngày 15 chạy lại kỳ ngày 10. CURRENT_DATE − 1 sẽ trỏ về ngày 14 trong múi giờ tương ứng, không phải ngày 10. Retry cách ngày hoặc backfill là cách nhanh để làm lộ lỗi vốn có thể bị che ở lịch chạy đều.

## 9. Cùng khoảng dữ liệu chưa đủ để tái lập cùng kết quả

S,E chỉ định miền thời gian nghiệp vụ. Kết quả còn phụ thuộc dữ liệu và logic đã được quan sát.

Giả sử đơn hàng L có:

~~~text
order_event_at = 2030-04-10T23:55:00Z
received_at    = 2030-04-11T03:10:00Z
~~~

L thuộc ngày 10 theo event time, nhưng tới sau lúc báo cáo của ví dụ đã được công bố 01:24. Snapshot v1 sẵn sàng 00:02 có thể chưa chứa L. Snapshot v2 lấy sau 03:10 có thể chứa L.

| Lần xây | Khoảng mục tiêu | Phiên bản nguồn | Khả năng có L |
|---|---|---|---|
| Lần ban đầu | Ngày 10 UTC | v1 | Chưa có |
| Retry để tái lập cùng đầu vào | Ngày 10 UTC | v1 | Vẫn chưa có |
| Tái tính có chủ đích | Ngày 10 UTC | v2 | Có thể có, phải kiểm tra nguồn |

Kỳ dữ liệu không đổi nhưng kết quả có thể đổi. Đây không tự là lỗi lịch: cần xem chính sách có cho phép cập nhật lịch sử bằng dữ liệu đến muộn hay không.

Để tái lập, ghi lại ít nhất khoảng mục tiêu, snapshot/manifest hoặc vị trí nguồn phù hợp, phiên bản code, cấu hình nghiệp vụ và phiên bản đầu ra. Nếu nguồn không lưu trạng thái lịch sử, cùng SQL cùng S,E chạy lại về sau chưa chắc tái tạo được kết quả cũ.

Kết thúc ngày lịch không chứng minh mọi sự kiện của ngày đã đến. Lịch cũng không thay watermark của một pipeline streaming hoặc dấu hoàn tất của nguồn. Có thể dùng thời gian chờ, manifest, kiểm tra đối soát và chính sách cập nhật muộn, nhưng cần định nghĩa chúng riêng.

## 10. Minh họa Airflow: đọc ngữ cảnh thay vì đoán “hôm qua”

Đoạn mã dưới đây chỉ tạo task lấy metadata của một khoảng theo lịch ngày UTC. Nó **không trích xuất dữ liệu, không kiểm tra nguồn và không công bố báo cáo**. Ngày bắt đầu 2030-04-10 thuộc tình huống giả định của bài.

~~~python
import pendulum

from airflow import DAG
from airflow.decorators import task
from airflow.operators.python import get_current_context
from airflow.timetables.interval import CronDataIntervalTimetable

with DAG(
    dag_id="daily_sales_interval_example",
    start_date=pendulum.datetime(2030, 4, 10, tz="UTC"),
    schedule=CronDataIntervalTimetable(
        "0 0 * * *",
        timezone="UTC",
    ),
    catchup=True,
    max_active_runs=1,
) as dag:

    @task
    def capture_request():
        context = get_current_context()
        start = context["data_interval_start"]
        end = context["data_interval_end"]

        if start >= end:
            raise ValueError("Expected a non-empty data interval")

        return {
            "run_id": context["run_id"],
            "interval_start": start.isoformat(),
            "interval_end_exclusive": end.isoformat(),
            "business_timezone": "UTC",
            "selection_time_column": "order_event_at",
        }

    capture_request()
~~~

CronDataIntervalTimetable nhận biểu thức cron và múi giờ để tạo các khoảng dữ liệu. [API timetable theo khoảng Airflow 2.10.5](https://airflow.apache.org/docs/apache-airflow/2.10.5/_api/airflow/timetables/interval/index.html).

get_current_context được dùng bên trong lúc task thực thi để đọc ngữ cảnh. Không gọi hàm này ở phần khai báo DAG rồi mong nhận metadata của một lần chạy chưa tồn tại. [TaskFlow và execution context Airflow 2.10.5](https://airflow.apache.org/docs/apache-airflow/2.10.5/tutorial/taskflow.html).

Với một scheduled run của lịch này phụ trách ngày 10, hai giới hạn cần nhận là S,E đã nêu. Task chưa nhận được phiên bản nguồn chỉ vì đã có khoảng dữ liệu; bước phân giải input vẫn phải chọn và lưu manifest/snapshot trước khi tính.

catchup=True trong đoạn mã là lựa chọn minh họa có chủ đích. max_active_runs=1 giới hạn số lần chạy hoạt động đồng thời của DAG, không sửa S,E thành một khoảng mới. Nếu đem ví dụ vào môi trường thật, cần cấu hình lại chính sách tạo run và tài nguyên theo yêu cầu vận hành.

### Truyền cùng một yêu cầu tới mọi bước

Khi mở rộng DAG, có thể dùng một đối tượng yêu cầu nhỏ:

~~~text
resolve_interval
        |
        v
resolve_input_versions
        |
        v
extract -> transform -> validate -> publish
~~~

Mọi bước nhận cùng interval_start và interval_end_exclusive từ yêu cầu đã xác minh. Bước chọn phiên bản nguồn thêm manifest/snapshot, phiên bản schema và tham số cần thiết. Kết quả đầu ra lưu tham chiếu ngược tới yêu cầu đó.

Task transform không tự lấy ngày theo đồng hồ máy trong khi task extract dùng ngữ cảnh. Task publish cũng không tự chọn phân vùng bằng ngày nhận được kết quả. Chênh một ngày giữa các bước có thể làm cả workflow xanh nhưng ghi sai vị trí.

Một metadata minh họa cho bản kết quả:

~~~yaml
# Schema thiết kế của ví dụ, không phải cấu hình chuẩn của Airflow.
dataset: sales_daily
business_partition: "2030-04-10"
target_interval:
  start: "2030-04-10T00:00:00Z"
  end_exclusive: "2030-04-11T00:00:00Z"
business_timezone: UTC
selection_time_column: order_event_at
source_manifest: source_manifest_v1
code_version: example_code_revision
output_version: sales_daily_version_v1
published_at: "2030-04-11T01:24:00Z"
~~~

source_manifest_v1, example_code_revision và sales_daily_version_v1 là nhãn giả định cần được thay bằng danh tính thực tế. published_at mô tả xuất bản; nó không thay business_partition.

## 11. Lần chạy thủ công hoặc theo sự kiện cần hợp đồng riêng

Không phải mọi lần chạy đều đến từ cron. Một người có thể yêu cầu tái tính ngày 10 vào ngày 15, hoặc nguồn gửi thông báo một phân vùng mới đã có dữ liệu.

Đối với yêu cầu thủ công, cần truyền hoặc chọn rõ:

~~~text
dataset cần tính
khoảng mục tiêu hoặc khóa kỳ nghiệp vụ
múi giờ nghiệp vụ
phiên bản đầu vào hoặc chính sách chọn input
mục đích: tái lập / sửa lịch sử / xây phiên bản mới
chính sách xuất bản
~~~

Không kết luận một run được bấm lúc 09:00 có khoảng mục tiêu là “hôm qua” nếu chưa biết timetable và tham số. Trong Airflow, timetable có phần xử lý suy ra khoảng cho manual run; một nút Trigger không tự giải thích ý định nghiệp vụ của người gọi.

Các giá trị đầu vào cần được kiểm tra, chẳng hạn S<E, timezone hợp lệ theo hợp đồng và giới hạn có đúng biên kỳ yêu cầu không. Nếu workflow chỉ hỗ trợ ngày trọn vẹn mà nhận S lúc 12:00, nó nên báo rõ yêu cầu sai hoặc chuyển sang chế độ hỗ trợ khoảng tùy ý, không âm thầm cắt ngày.

### Sự kiện dataset mang hai loại thời gian

Giả sử lúc 04:00 ngày 11 có thông báo “orders đã cập nhật”. Mốc 04:00 là thời điểm thông báo, chưa cho biết các dòng cập nhật thuộc ngày nào. Chúng có thể thuộc ngày 10, ngày 11 hoặc cả lịch sử.

Airflow hỗ trợ lên lịch consumer từ cập nhật Dataset sau task producer thành công. URI dataset là danh tính logic, còn nội dung và phiên bản dữ liệu vẫn cần hợp đồng ứng dụng. [Data-aware scheduling Airflow 2.10.5](https://airflow.apache.org/docs/apache-airflow/2.10.5/authoring-and-scheduling/datasets.html).

Consumer nên dùng thông báo để phân giải các manifest/phân vùng cần xử lý. Đối với nhiều nguồn, phải xác nhận chúng cùng thuộc khoảng mục tiêu hoặc có ánh xạ kỳ phù hợp. “Hai nguồn đều vừa cập nhật” chưa chứng minh có thể join chúng cho cùng D.

Thông báo gửi lại cũng không nên tạo thêm một bản doanh thu cộng nối. Khóa đầu ra theo sản phẩm và kỳ dữ liệu cùng chính sách phiên bản giúp tác động xuất bản có thể xác nhận lại.

## 12. Khoảng xử lý và phạm vi ghi có thể khác nhau

Đôi khi job đọc lại một vùng thời gian rộng để sửa dữ liệu đến muộn:

~~~text
Khoảng mục tiêu cần công bố: ngày D
Khoảng đọc bổ sung: D−2 đến hết D
~~~

Đây là một thiết kế khác với đọc đúng một ngày. Cần đặt tên riêng cho read interval và publish scope, đồng thời định nghĩa phép tính tạo ra dữ liệu nào.

Nếu một lịch mỗi ngày đọc “ba ngày gần nhất” nhưng ghi nối toàn bộ vào bảng đích, bản ghi cũ có thể bị nhân đôi. Cần merge/upsert hoặc thay phân vùng trong phạm vi được định nghĩa, kèm định danh dữ liệu và quy tắc sửa đổi thích hợp.

Ngược lại, chỉ lấy từ “cuối lần chạy thành công trước tới now” có thể phù hợp với một con trỏ đồng bộ đã được thiết kế, nhưng nó khác các kỳ báo cáo ngày bất biến. Phải xử lý lần đầu, khoảng trống sau lỗi, cập nhật muộn và khôi phục con trỏ; không thay thế bằng một phép trừ thời gian tùy tiện.

Các khoảng chồng lấn không tự là lỗi nếu đó là cửa sổ tính toán có chủ đích, chẳng hạn báo cáo cuốn bảy ngày. Điều cần rõ là khóa kết quả, phép ghi và ý nghĩa mỗi bản công bố; không cộng các tổng cửa sổ chồng lấn như những tập sự kiện rời nhau.

## 13. Những lỗi có thể phát hiện từ metadata thời gian

| Biểu hiện | Nguyên nhân cần kiểm tra | Bằng chứng nên đọc |
|---|---|---|
| Báo cáo ngày 10 chứa đơn hàng đầu ngày 11 | Khoảng cron 02:00–02:00 bị dùng như ngày 00:00–00:00 | S,E thực tế và tham số SQL |
| Retry hôm sau ghi sang phân vùng khác | Task chọn kỳ bằng đồng hồ máy | Giá trị ngày được tính trong từng lần thử |
| Một bản ghi ở 00:00 xuất hiện ở hai kỳ | Cả hai kỳ dùng biên cuối bao gồm | Điều kiện lọc ở hai truy vấn liên tiếp |
| UI ghi ngày 11 nhưng thư mục đích ngày 10 | Có thể hoàn toàn đúng: ngày thực thi khác kỳ dữ liệu | logical date, data interval và published_at |
| Cùng S,E nhưng tổng khác khi chạy lại | Input hoặc code/config thay đổi | Snapshot/manifest, code revision và quy tắc nghiệp vụ |
| Task chạy ngắn nhưng báo cáo trễ | Chờ nguồn, lịch, hàng đợi hoặc retry dài | Các mốc thực thi và dấu sẵn sàng của nguồn |
| Workflow thành công nhưng báo cáo chưa sử dụng được | Thành công kỹ thuật chưa bao gồm quality gate hoặc publish | Trạng thái kiểm tra, phiên bản hiện hành và commit |
| Backfill cả tháng chỉ tạo cùng một ngày nhiều lần | Mọi run dùng “hôm qua” | Yêu cầu khoảng mục tiêu của từng run |
| Múi giờ hiển thị đổi làm người vận hành tưởng lệch kỳ | Đọc nhãn giờ mà không xem offset và khoảng gốc | Timestamp đầy đủ trong metadata |
| Có dữ liệu đến sau khi công bố | Nguồn chưa đầy đủ tại snapshot ban đầu | Event time, received_at, snapshot và chính sách cập nhật |

Không sửa một lỗi hiển thị bằng cách đổi S,E nếu S,E đang đúng. Cũng không đổi nhãn phân vùng để “khớp ngày UI” trước khi biết UI đang hiển thị giờ tạo run, logical date hay timestamp theo timezone nào.

### Ba góc đo độ trễ sản phẩm dữ liệu

Có thể theo dõi riêng:

~~~text
Độ trễ nguồn sẵn sàng    = source_ready_at − interval_end
Độ trễ công bố theo kỳ   = published_at − interval_end
Chậm công bố so với hạn  = max(0, published_at − due_at)
~~~

Với ví dụ: nguồn sẵn sàng sau E hai phút; công bố sau E 84 phút; chậm so với hạn 01:00 là 24 phút.

Các phép đo này hữu ích cho báo cáo ngày đã kết thúc. Với pipeline liên tục hoặc output tạm, cần định nghĩa khác phù hợp; không đưa mọi sản phẩm vào cùng công thức mà bỏ qua ngữ nghĩa.

Nếu muốn đo “tuổi dữ liệu”, cần chỉ rõ timestamp nào đại diện cho dữ liệu. MAX(order_event_at) có thể thấp vào một ngày ít đơn hàng dù pipeline hoạt động đúng. Một timestamp công bố mới cũng không chứng minh dữ liệu mới nếu job vừa tái tính lịch sử.

## 14. Tự thiết kế phép kiểm tra trước khi triển khai

Bài chưa chạy bộ kiểm thử. Khi hiện thực hóa, các ca sau giúp kiểm tra ngữ nghĩa thời gian, thay vì chỉ xác nhận DAG không có lỗi cú pháp.

| Ca | Điều kiện thay đổi | Kỳ vọng |
|---|---|---|
| T1 — Biên đầu | Một đơn hàng đúng S | Được chọn |
| T2 — Biên cuối | Một đơn hàng đúng E | Không được chọn ở kỳ hiện tại; thuộc kỳ sau |
| T3 — Bắt đầu trễ | Worker bắt đầu muộn vài giờ | S,E và kỳ đầu ra giữ nguyên |
| T4 — Retry khác ngày | Cùng công việc thử lại sau nửa đêm | Vẫn chọn khoảng và input đã cam kết |
| T5 — Backfill | Chạy kỳ lịch sử vào ngày hiện tại | Không dùng ngày hiện tại để đổi kỳ |
| T6 — Cron khác biên nghiệp vụ | Cron 02:00, báo cáo yêu cầu ngày UTC | Phát hiện khoảng 02:00–02:00 không đúng hoặc dùng ánh xạ đã khai báo |
| T7 — Múi giờ khác | Cùng thời điểm biểu diễn bằng UTC và +07:00 | So sánh cùng một instant; gán kỳ theo timezone nghiệp vụ |
| T8 — Dữ liệu muộn | Input v2 có thêm đơn hàng event time trong kỳ cũ | Kết quả thay đổi chỉ theo chính sách tái tính đã định |
| T9 — Manual run | Yêu cầu khoảng thiếu hoặc sai biên | Báo lỗi hoặc xử lý theo chế độ tường minh, không đoán |
| T10 — Ngày lịch đặc biệt | Cuối tháng, năm hoặc chuyển đổi giờ phù hợp | Các biên liên tiếp đúng lịch, không có khoảng hở ngoài thiết kế |

Đối với lịch ngày không chồng lấn, có thể kiểm tra quan hệ E của kỳ trước bằng S của kỳ sau. Cần kiểm tra bằng timestamp thực sau khi áp dụng múi giờ, không chỉ bằng chuỗi ngày.

Đối với lịch chủ động có khoảng hở hoặc khoảng chồng lấn, kỳ vọng phải thay đổi theo hợp đồng. Một kiểm tra “mọi khoảng luôn liền nhau” khi đó không còn phù hợp.

Khi quan sát một lần chạy thử, lưu tập tham số cuối cùng đã được render hoặc bind. Chỉ nhìn biểu thức trong source code chưa chắc cho biết giá trị mà database thực sự nhận.

## 15. Bài tập củng cố

Mỗi câu là một ca độc lập trên mô hình của bài, trừ khi nói rõ dùng cùng trace.

1. Dùng lại trace phần 2: nếu dashboard đặt tên trường “thời gian xử lý” cho giá trị 84 phút, cần đổi tên hoặc bổ sung các mốc nào để người đọc hiểu?
2. Một scheduled run bắt đầu lúc 2030-04-15T09:00:00Z nhưng yêu cầu S=2030-04-10T00:00:00Z, E=2030-04-11T00:00:00Z. Phân vùng ghi đúng là ngày nào?
3. Giữ quy tắc ngày UTC. Đơn hàng tại đúng 2030-04-11T00:00:00Z thuộc kỳ ngày 10 hay ngày 11?
4. Với cron theo khoảng 02:00–02:00, run đủ điều kiện lúc 2030-04-11 02:00 UTC có thể được dùng trực tiếp để tạo ngày 10 UTC không? Nếu không, nó lệch ở hai đoạn nào?
5. Trong ca ngày nghiệp vụ UTC+07:00, chuyển S,E của ngày 2030-04-10 sang UTC.
6. Chạy lại ngày 10 bằng input v2 có thêm đơn hàng L. Tại sao việc tổng thay đổi chưa đủ chứng minh lỗi retry?
7. Một notification lúc 04:00 nói dataset orders đã cập nhật. Có thể chọn ngày 11 chỉ bằng ngày notification không?
8. Đặt lịch trễ hai giờ có bảo đảm dữ liệu của ngày trước đầy đủ không?

### Tự đối chiếu

1. 84 phút là từ cuối khoảng dữ liệu đến công bố. Cần tách độ trễ tạo run, hàng đợi, các lần thử, kiểm tra và xuất bản. Tổng thời gian task thực thi trong trace là 20 phút; khoảng từ task đầu bắt đầu đến công bố là 37 phút.
2. Ngày UTC 2030-04-10. Giờ thực thi ngày 15 không đổi khoảng mục tiêu.
3. Ngày 11. Kỳ ngày 10 loại biên cuối E.
4. Không. Khoảng [ngày 10 02:00, ngày 11 02:00) thiếu [ngày 10 00:00,02:00) và thêm [ngày 11 00:00,02:00) so với ngày 10 UTC.
5. S=2030-04-09T17:00:00Z và E=2030-04-10T17:00:00Z. Cần giữ nhãn ngày nghiệp vụ theo +07:00 cùng với hai instant đó.
6. Nếu đây là yêu cầu tái tính chủ động với input mới thì thay đổi có thể đúng. Nếu hợp đồng yêu cầu retry tái lập input v1 mà hệ thống âm thầm chuyển sang v2 thì đó là vi phạm. Cần xem manifest và mục đích lần chạy.
7. Không. Cần biết phân vùng/phiên bản hoặc khoảng nghiệp vụ mà sự kiện thông báo đang đại diện.
8. Không. Thời gian trôi qua không tự tạo bằng chứng hoàn tất; cần điều kiện nguồn sẵn sàng, kiểm tra và chính sách dữ liệu đến muộn.

Khi ghi nhận một lần chạy, lưu riêng khoảng dữ liệu, quy tắc lịch và các timestamp thực thi. Từ đó có thể giải thích một báo cáo thuộc kỳ nào, vì sao nó đến trễ và làm thế nào chạy lại đúng cùng công việc.
