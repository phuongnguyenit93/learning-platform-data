# Lập kế hoạch năng lực, hỗ trợ consumer và cải tiến liên tục

## 1. Từ pipeline chạy được đến sản phẩm dữ liệu đáng tin cậy

Trong Data Engineering, một sản phẩm dữ liệu không chỉ là bảng đã xây bằng dbt, tác vụ Spark chạy thành công hay topic có sự kiện mới. Sản phẩm còn bao gồm cách người dùng hiểu dữ liệu, giới hạn phục vụ, cam kết vận hành, quyền truy cập và khả năng nhận hỗ trợ khi kết quả có vấn đề.

**Consumer** là người hoặc hệ thống sử dụng sản phẩm: nhóm phân tích, dashboard, mô hình học máy, ứng dụng nội bộ hoặc pipeline hạ nguồn. Họ có thể không quan tâm tác vụ nào thất bại, nhưng cần biết dữ liệu có sẵn lúc nào, ý nghĩa của từng trường và liệu có nên tiếp tục dùng dữ liệu hiện tại hay không.

Ba hoạt động phải gắn với nhau:

- **Lập kế hoạch năng lực:** bảo đảm đủ khả năng thu thập, biến đổi, lưu trữ và phục vụ dữ liệu theo nhu cầu, kể cả lúc cao điểm và phục hồi sự cố.
- **Hỗ trợ consumer:** giúp consumer tiếp nhận, sử dụng đúng và xử lý vấn đề mà không phụ thuộc vào các cuộc trao đổi riêng lẻ.
- **Cải tiến liên tục:** dùng bằng chứng từ vận hành và phản hồi để thay đổi sản phẩm, thay vì chỉ bổ sung tài nguyên sau mỗi sự cố.

Ví dụ xuyên suốt bài là sản phẩm dữ liệu đơn hàng có luồng sự kiện gần thời gian thực, dữ liệu ERP theo lô, các mô hình tổng hợp trong warehouse/lakehouse và dashboard doanh thu. Các con số bên dưới là giả định phục vụ tính toán, không phải định mức cho mọi hệ thống.

## 2. Bắt đầu bằng cam kết phục vụ và chủ sở hữu

### 2.1. Xác định ai cần điều gì

Không thể lập kế hoạch năng lực chỉ từ câu “dữ liệu sẽ tăng”. Trước hết cần một hồ sơ sử dụng có thể kiểm chứng.

| Nội dung cần biết | Câu hỏi thực tế |
| --- | --- |
| Consumer và quyết định | Dữ liệu phục vụ báo cáo tuần hay cảnh báo vận hành tức thời? |
| Giao diện | Consumer đọc bảng, view, API, tệp hay topic? |
| Thời gian | Múi giờ nào? Hạn giao dữ liệu nào? Có mùa cao điểm nào? |
| Khối lượng | Dung lượng, số bản ghi, tốc độ sự kiện, số truy vấn đồng thời? |
| Độ mới và chất lượng | Dữ liệu chậm hoặc sai bao lâu thì quyết định bị ảnh hưởng? |
| Tính nhạy cảm | Ai được xem dữ liệu gốc, dữ liệu đã che và dữ liệu tổng hợp? |
| Phụ thuộc | Nguồn nào có quota, lịch bảo trì hoặc cơ chế thay đổi schema riêng? |
| Hỗ trợ | Ai phản hồi, trong khung giờ nào, qua kênh nào? |

Không lấy số tài khoản được cấp quyền làm nhu cầu đồng thời. Một trăm người đăng ký có thể chỉ có năm truy vấn cùng lúc; ngược lại, mười dashboard tự làm mới đồng bộ có thể tạo đợt tải lớn.

### 2.2. Tách các khái niệm dễ bị nhập làm một

- **SLI** là chỉ số đo dịch vụ, chẳng hạn độ trễ từ lúc nguồn phát sinh sự kiện đến khi bản ghi hợp lệ có thể được truy vấn.
- **SLO** là mục tiêu cho SLI trong một cửa sổ xác định.
- **SLA** là thỏa thuận với các bên, có thể kèm trách nhiệm hoặc hệ quả khi không đạt. Không gọi mọi mục tiêu nội bộ là SLA.
- **Mục tiêu phản hồi hỗ trợ** là thời gian xác nhận và phân loại yêu cầu; nó không đồng nghĩa thời gian khắc phục.
- **Mục tiêu phục hồi** nói về việc khôi phục dịch vụ hoặc xử lý backlog sau gián đoạn; nó không thay thế cam kết về độ mới trong lúc hệ thống đang gián đoạn.

Một SLO đầy đủ phải ghi rõ tập dữ liệu, đối tượng consumer, cửa sổ đo, cách tính thành công và cách xử lý dữ liệu đến muộn hoặc thiếu quan sát. “Dữ liệu luôn mới” không phải SLO.

Ví dụ:

> Trong khung phục vụ đã công bố, ít nhất 99,5% lần kiểm tra theo lịch có bảng đơn hàng truy vấn được và đạt điều kiện độ mới. Kiểm tra bị thiếu do hệ thống giám sát lỗi được đánh dấu chưa xác minh, không tự động coi là thành công. Cách tính vi phạm và trách nhiệm xử lý khoảng trống giám sát được quy định trước.

Đối với luồng sự kiện, có thể bổ sung SLI độ trễ p95, nhưng phải theo dõi cả số sự kiện dự kiến, số sự kiện nhận được và số sự kiện bị loại. Một pipeline bỏ mất sự kiện chậm có thể có p95 đẹp một cách sai lệch.

### 2.3. Chỉ định người chịu trách nhiệm

Sản phẩm cần ít nhất các vai trò sau, dù một người có thể kiêm nhiều vai trò:

- **Product owner:** quyết định mục tiêu phục vụ, ưu tiên consumer và thay đổi phạm vi.
- **Data owner/steward:** xác nhận định nghĩa nghiệp vụ, quy tắc chất lượng và điều kiện sử dụng.
- **Nhóm kỹ thuật vận hành:** chịu trách nhiệm pipeline, triển khai, quan sát và phục hồi.
- **Nhóm nền tảng:** chịu trách nhiệm các dịch vụ dùng chung, quota, cô lập tải và khả năng mở rộng.
- **Đầu mối consumer:** xác nhận nhu cầu, kiểm thử đầu ra và phối hợp khi thay đổi giao diện.

Ghi tên nhóm cùng đầu mối thay thế trong hồ sơ sản phẩm. “Đội dữ liệu phụ trách” là quá rộng để dùng khi có sự cố.

## 3. Đo tải ở từng chặng của vòng đời dữ liệu

### 3.1. Xây đường cơ sở trước khi dự báo

Một đường cơ sở hữu ích bao phủ đủ chu kỳ nghiệp vụ, không chỉ vài giờ tải thấp. Với sản phẩm đơn hàng, cần thấy cả ngày thường, đợt khuyến mãi và kỳ chốt báo cáo nếu chúng làm thay đổi tải đáng kể.

| Chặng | Chỉ số tải | Chỉ số giới hạn hoặc ảnh hưởng |
| --- | --- | --- |
| Nguồn và ingestion | Sự kiện/giây, byte/giây, số kết nối, số request | Quota nguồn, lỗi giới hạn tốc độ, độ trễ CDC |
| Hàng đợi hoặc topic | Backlog, tuổi bản ghi cũ nhất, phân bố theo partition | Hot partition, thời gian lưu giữ, tốc độ đọc/ghi |
| Spark và biến đổi | Byte xử lý, thời lượng, số task, số shuffle | Tràn bộ nhớ, spill, GC, skew, thời gian chờ |
| Điều phối | Số tác vụ đến hạn, số lần retry, độ dài hàng đợi | Giới hạn slot, pool, phụ thuộc chéo |
| Warehouse/lakehouse | Số truy vấn đồng thời, byte quét, tần suất cập nhật | Hàng đợi truy vấn, p95 độ trễ, xung đột ghi |
| Lưu trữ | Dữ liệu mới, tăng trưởng bảng, snapshot, tệp nhỏ | Chi phí, quota, thời gian bảo trì, khả năng đọc |
| Consumer | Lượt sử dụng, truy vấn lỗi, yêu cầu hỗ trợ | Bỏ dùng sản phẩm, tự sao chép dữ liệu, cách hiểu sai |

Đừng chỉ lấy trung bình. Cần xem phân vị, giá trị đỉnh và thời gian đỉnh kéo dài. Đỉnh một giây có thể được hấp thụ bằng hàng đợi; đỉnh hai giờ có thể phá vỡ hạn giao dữ liệu dù trung bình ngày vẫn thấp.

### 3.2. Năng lực là giới hạn của chuỗi, không phải tổng cấu hình

Nếu ingestion nhận được 8.000 sự kiện/giây nhưng bước kiểm tra chất lượng chỉ xử lý 3.000, năng lực đầu cuối không phải 8.000. Với một chuỗi ổn định và không có nhánh lọc/làm phình dữ liệu, chặng chậm nhất thường quyết định thông lượng bền vững. Khi có join, fan-out hoặc deduplicate, phải quy đổi đơn vị và khối lượng từng chặng trước khi so sánh.

Ví dụ các giới hạn không được sửa bằng cách tăng CPU:

- API nguồn giới hạn request nên tăng số worker chỉ làm tăng lỗi và retry.
- Khóa join phân bố lệch khiến một Spark task chậm dù nhiều executor rảnh.
- Warehouse có hàng đợi vì quá nhiều truy vấn đồng thời, không phải vì mỗi truy vấn cần nhiều bộ nhớ.
- Topic có ít partition hoặc khóa quá tập trung nên tăng consumer không tăng song song hữu ích.
- Nhiều tệp nhỏ làm tăng chi phí lập kế hoạch và metadata dù tổng dung lượng không lớn.

Vì vậy, mỗi đề xuất mở rộng phải nêu **nút thắt đo được**, không chỉ nêu tài nguyên muốn mua.

## 4. Chuyển nhu cầu thành mô hình năng lực

### 4.1. Chuẩn hóa đơn vị và giả định

Trong các phép tính minh họa này:

- 1 KB = 1.000 byte; 1 GB = 1.000.000.000 byte.
- Kích thước sự kiện là kích thước trung bình trước nén.
- Năng suất worker là kết quả benchmark giả định trên workload đã mô tả.
- Hệ số sử dụng mục tiêu tạo khoảng trống vận hành, không phải xác suất hệ thống hoạt động.

Nếu dùng KiB/GiB hoặc dung lượng sau nén, phải ghi rõ để không trộn đơn vị.

Với tốc độ trung bình `r` sự kiện/giây và kích thước trung bình `s` byte:

```text
Dung lượng đầu vào mỗi ngày = r × s × 86.400
```

Luồng đơn hàng trung bình 1.000 sự kiện/giây, mỗi sự kiện 1 KB:

```text
1.000 × 1.000 × 86.400 = 86.400.000.000 byte/ngày
                            = 86,4 GB/ngày
```

Nếu lưu toàn bộ đầu vào này 7 ngày với 3 bản sao vật lý, ước lượng thô là:

```text
86,4 × 7 × 3 = 1.814,4 GB
```

Con số này chưa gồm chỉ mục, metadata, log, phiên bản, vùng tạm và dung lượng dự phòng. Nó cũng chưa áp dụng nén. Hệ số ba bản sao chỉ dùng cho lớp lưu trữ thực sự được cấu hình như vậy; không nhân lại một cách máy móc khi dịch vụ đã báo dung lượng tính phí sau cơ chế sao chép nội bộ.

Raw, bảng chuẩn hóa và bảng tổng hợp có các vòng đời riêng. Một bản ghi bị cập nhật nhiều lần có thể làm tăng dung lượng lịch sử dù số khóa nghiệp vụ không tăng.

### 4.2. Dự báo theo kịch bản

Dùng ít nhất ba kịch bản thay vì một đường tăng trưởng duy nhất:

| Kịch bản | Điều thay đổi | Mục đích |
| --- | --- | --- |
| Cơ sở | Tải và consumer tăng theo kế hoạch đã biết | Lập ngân sách và lịch mở rộng |
| Cao điểm | Chiến dịch, chốt sổ, tải truy vấn đồng thời | Kiểm tra SLO trong giờ quan trọng |
| Bất lợi | Mất worker, nguồn gián đoạn rồi phát bù, chạy backfill | Kiểm tra phục hồi và vùng dự phòng |

Với tăng trưởng lũy kế, có thể dùng `V(t) = V0 × (1 + g)^t`, trong đó `g` và `t` cùng đơn vị thời gian. Không áp dụng một tỷ lệ tăng cho cả số sự kiện, độ rộng bản ghi và số consumer nếu chưa có cơ sở. Một thay đổi schema làm bản ghi rộng gấp đôi cần được mô hình hóa riêng.

Dự báo nên có ngày xem xét lại và mức độ tin cậy. Không trình bày giả định như số đã đo.

### 4.3. Ước lượng tài nguyên cho batch

Giả sử một luồng batch ERP độc lập cần xử lý 240 GB dữ liệu trong cửa sổ 60 phút. Trong đó, 10 phút dành cho khởi động và hoàn tất, còn 50 phút xử lý hữu ích. Benchmark giả định cho thấy một đơn vị xử lý đạt 80 GB/giờ với workload hiện tại; chọn mức sử dụng mục tiêu 65%.

```text
N >= ceil(V / (q × T × u))

V = 240 GB
q = 80 GB/giờ/đơn vị
T = 50/60 giờ
u = 0,65

N >= ceil(240 / (80 × 50/60 × 0,65))
  = ceil(5,54)
  = 6 đơn vị
```

Đây chỉ là ước lượng ban đầu. Sáu đơn vị không bảo đảm nhanh gấp sáu lần một đơn vị. Cần benchmark lại ở quy mô gần thực tế vì shuffle, I/O dùng chung, tranh chấp và dữ liệu lệch có thể làm mất tính tuyến tính.

Dữ liệu ERP 240 GB là tải batch riêng trong ví dụ, không được coi là tổng của luồng sự kiện 86,4 GB/ngày. Nếu hai luồng cùng tạo bảng đích hoặc cùng dùng cụm tính toán, phải xét khoảng thời gian giao nhau và nguy cơ tính trùng dữ liệu nghiệp vụ.

### 4.4. Ước lượng tài nguyên cho streaming và phục hồi

Giả sử tốc độ cao điểm là 4.000 sự kiện/giây. Một đơn vị xử lý đạt 800 sự kiện/giây trong benchmark; nhóm chọn mức sử dụng mục tiêu 70%, nên dùng năng suất an toàn cho kế hoạch:

```text
q_an_toan = 800 × 0,70 = 560 sự kiện/giây/đơn vị
```

Để vẫn nhận kịp đỉnh khi mất một đơn vị:

```text
N >= ceil(4.000 / 560) + 1 = 9 đơn vị
```

Nhưng “nhận kịp tải mới” khác “phục hồi kịp backlog”. Nếu toàn bộ xử lý dừng 10 phút trong lúc đỉnh vẫn là 4.000 sự kiện/giây:

```text
Backlog = 4.000 × 10 × 60 = 2.400.000 sự kiện
```

Với chín đơn vị hoạt động, công suất an toàn là 5.040 sự kiện/giây, phần dành để rút backlog chỉ còn 1.040 sự kiện/giây:

```text
Thời gian rút backlog = 2.400.000 / (5.040 - 4.000)
                     ≈ 2.308 giây ≈ 38,5 phút
```

Nếu muốn rút hết backlog trong 20 phút và vẫn chịu được mất một đơn vị:

```text
Công suất cần sau khi mất một đơn vị
  >= 4.000 + 2.400.000 / 1.200
   = 6.000 sự kiện/giây

N >= ceil(6.000 / 560) + 1
  = 12 đơn vị
```

Mười một đơn vị còn lại cung cấp 6.160 sự kiện/giây, cho thời gian rút backlog lý thuyết khoảng 18,5 phút. Kế hoạch vẫn phải kiểm tra số partition, phân bố khóa, tốc độ nguồn phát bù, khả năng ghi đích, thời gian scale và checkpoint/rebalance. Mô hình giả định năng suất an toàn giữ nguyên trong lúc replay; cần kiểm chứng điều đó.

Các phép tính này không có nghĩa SLO độ mới vẫn đạt trong mười phút gián đoạn. Chúng chỉ ước lượng mục tiêu phục hồi sau khi xử lý hoạt động lại.

### 4.5. Lập kế hoạch khả năng phục vụ truy vấn

Với warehouse/lakehouse, không suy số tài nguyên chỉ từ dung lượng bảng. Cần một tập truy vấn đại diện:

- Truy vấn tương tác ngắn của nhà phân tích.
- Dashboard làm mới đồng bộ.
- Truy vấn quét lớn và xuất dữ liệu.
- dbt build, kiểm tra chất lượng và tác vụ bảo trì.
- Backfill hoặc truy vấn thử nghiệm chưa tối ưu.

Benchmark phải ghi số phiên đồng thời, tỷ lệ cache hit, dữ liệu đầu vào, chi phí và p95 độ trễ. Kết quả chạy tuần tự trên cache nóng không đại diện cho mười dashboard mở cùng lúc sau một đợt cập nhật lớn.

Cân nhắc tách pool phục vụ consumer khỏi pool biến đổi; đặt giới hạn cho truy vấn khám phá và backfill. Cô lập giúp một consumer không tiêu hết năng lực của các consumer khác, nhưng có thể tăng chi phí hoặc giảm hiệu quả dùng chung. Đánh đổi này cần được ghi rõ.

## 5. Chọn cách tăng năng lực trước khi tăng ngân sách

Không phải mọi thiếu hụt đều cần scale-out.

| Biện pháp | Khi phù hợp | Điều phải kiểm tra |
| --- | --- | --- |
| Tối ưu mô hình và truy vấn | Quét nhiều cột hoặc tính lại dữ liệu không đổi | Kết quả nghiệp vụ không thay đổi |
| Incremental và pruning | Dữ liệu có khóa và điều kiện cập nhật phù hợp | Bản ghi đến muộn, sửa quá khứ, xóa nguồn |
| Điều chỉnh partition/tệp | Skew, tệp nhỏ, quét quá nhiều vùng dữ liệu | Chi phí bảo trì và ảnh hưởng truy vấn |
| Dời lịch hoặc giới hạn đồng thời | Các tác vụ nặng đè lên cùng cửa sổ | Không làm trễ consumer khác |
| Tách workload | Backfill cạnh tranh với sản xuất | Quyền truy cập, ngân sách, điều phối |
| Scale-up hoặc scale-out | Nút thắt đúng là tài nguyên có thể mở rộng | Quota, thời gian khởi động, hiệu quả thực |
| Giảm phạm vi phục vụ có thỏa thuận | Consumer không cần độ mới hoặc lịch sử hiện tại | Owner và consumer chấp thuận thay đổi |

Với dbt, tăng số luồng chạy có thể tăng tải warehouse và số kết nối mà không giảm tổng thời gian nếu các model bị chặn bởi một nhánh phụ thuộc dài. Với Spark, tăng executor không giải quyết được một join bị lệch khóa nếu phần việc lớn vẫn dồn vào một task.

Các thay đổi về lịch sử giữ lại, độ mới, cột công bố hoặc giới hạn truy vấn là thay đổi sản phẩm. Không âm thầm hạ chất lượng để làm cho đồ thị tài nguyên đẹp hơn.

### Hồ sơ quyết định năng lực

Mỗi thay đổi quan trọng nên có một bản ghi ngắn:

```yaml
product: orders_analytics
decision: isolate_backfill_from_serving
reason: backfill làm tăng thời gian chờ của dashboard
baseline: bộ đo tải và truy vấn đại diện trước thay đổi
expected_outcome: giảm thời gian chờ mà không làm trễ batch thường ngày
validation: so sánh trên cùng workload và cùng tiêu chí chất lượng
owner: data_platform_team
review_trigger: tải tăng đáng kể hoặc consumer mới được đưa vào phục vụ
rollback: trả lịch chạy về cấu hình đã kiểm chứng trước đó
```

Đây là mẫu hồ sơ để thảo luận, không phải cấu hình triển khai.

## 6. Thiết kế hành trình hỗ trợ consumer

### 6.1. Hỗ trợ bắt đầu từ onboarding

Consumer mới cần có thể tự trả lời các câu hỏi cơ bản trước khi mở yêu cầu hỗ trợ:

1. Đây có phải dữ liệu phù hợp cho mục đích sử dụng của tôi?
2. Grain của bảng là gì: một đơn hàng, một dòng hàng hay một lần thay đổi trạng thái?
3. Cột nào là khóa, thời gian nào là thời gian nghiệp vụ, múi giờ nào được dùng?
4. Dữ liệu có thể được sửa lại sau khi công bố không?
5. Tôi phải chờ bao lâu để dữ liệu mới xuất hiện?
6. Tôi có quyền dùng dữ liệu này cho mục đích đang làm không?
7. Khi nghi ngờ sai dữ liệu, tôi báo ở đâu và cần gửi gì?

Một gói onboarding tối thiểu gồm catalog entry, mô tả schema, định nghĩa chỉ số, truy vấn mẫu, giới hạn đã biết, SLO, quy trình cấp quyền và kênh hỗ trợ. Nếu có lớp semantic hoặc bảng được chứng nhận cho phân tích, cần hướng consumer tới đó thay vì mặc định cho họ đọc raw.

Đối với dữ liệu đơn hàng, ví dụ phải làm rõ “doanh thu theo ngày đặt hàng” khác “doanh thu theo ngày thanh toán”, và đơn hủy có được tính hay không. Nhiều yêu cầu bị gắn nhãn “lỗi pipeline” thực ra là hiểu khác nhau về định nghĩa nghiệp vụ.

### 6.2. Chuẩn hóa đầu vào hỗ trợ

Một yêu cầu hỗ trợ nên chứa:

- Tên sản phẩm, bảng/view/topic và phiên bản giao diện nếu có.
- Consumer hoặc hệ thống bị ảnh hưởng.
- Thời điểm quan sát kèm múi giờ.
- Kết quả mong đợi và kết quả thực tế.
- Truy vấn tối giản, mã chạy hoặc correlation ID.
- Phạm vi ảnh hưởng và hạn nghiệp vụ.
- Cách đối chiếu mà consumer đã dùng.

Không yêu cầu consumer gửi dữ liệu cá nhân, token hay bản sao toàn bộ bảng vào kênh chung. Dùng ID đã che, kết quả tổng hợp hoặc nơi lưu bằng chứng có quyền truy cập phù hợp. Yêu cầu xem thêm dữ liệu phải theo nguyên tắc tối thiểu cần thiết.

### 6.3. Phân loại để chuyển đúng người

| Nhóm yêu cầu | Ví dụ | Đầu mối ban đầu |
| --- | --- | --- |
| Cách dùng | Chưa hiểu grain hoặc điều kiện join | Hỗ trợ sản phẩm, tài liệu |
| Quyền truy cập | Không đọc được view đã công bố | Quy trình cấp quyền và data owner |
| Định nghĩa nghiệp vụ | Hai báo cáo tính doanh thu khác nhau | Steward và owner chỉ số |
| Sự cố vận hành | Dữ liệu ngừng cập nhật, truy vấn thất bại | Nhóm trực vận hành |
| Lỗi chất lượng | Trùng khóa, thiếu đơn, giá trị bất thường | Nhóm sản phẩm dữ liệu và nguồn liên quan |
| Nhu cầu mới | Thêm cột, thêm lịch sử, tăng tần suất | Product owner và quy trình ưu tiên |

Độ ưu tiên dựa trên ảnh hưởng nghiệp vụ và phạm vi consumer, không dựa trên người gửi tin nhiều nhất. Một yêu cầu của một hệ thống thanh toán có thể quan trọng hơn lỗi định dạng trên một dashboard có nhiều người xem.

Có thể công bố mục tiêu phản hồi theo mức độ và khung giờ, nhưng phải phân biệt: xác nhận đã nhận, cập nhật tiến độ và phục hồi. Nếu không có trực ngoài giờ, phải nói rõ; không tạo cảm giác có hỗ trợ 24/7 khi thực tế không có.

## 7. Xử lý sự cố theo góc nhìn consumer

### 7.1. Quy trình vận hành tối thiểu

Khi một consumer báo dữ liệu đơn hàng chậm:

1. **Xác nhận phạm vi:** bảng nào, vùng thời gian nào, toàn bộ hay một nhóm khóa.
2. **Đối chiếu SLI đầu cuối:** thời gian nguồn, thời gian ingestion, checkpoint và thời gian dữ liệu sẵn sàng để đọc.
3. **Kiểm tra chất lượng:** bảng có dữ liệu mới nhưng bị thiếu hoặc trùng không?
4. **Tra lineage:** xác định nguồn và các consumer hạ nguồn có thể cùng bị ảnh hưởng.
5. **Chỉ định người điều phối:** một đầu mối cập nhật, tránh nhiều nhóm đưa thông tin mâu thuẫn.
6. **Giảm ảnh hưởng:** dừng công bố dữ liệu sai, gắn cảnh báo, hạn chế backfill hoặc dùng bản dữ liệu đã kiểm chứng theo chính sách.
7. **Phục hồi có kiểm tra:** xác nhận không nhân đôi dữ liệu khi replay và các kiểm tra chất lượng đạt.
8. **Thông báo kết thúc:** nêu dữ liệu đã phục hồi đến mốc nào, khoảng nào đã được sửa và consumer có cần làm mới lại không.

Không khuyến khích consumer tự bỏ điều kiện lọc chất lượng hoặc đọc bảng trung gian để “chạy tạm” nếu chưa đánh giá ý nghĩa và quyền truy cập. Một giải pháp tạm có thể lan thành nguồn báo cáo không được quản trị.

### 7.2. Nội dung cập nhật hữu ích

Ví dụ cập nhật tình trạng:

> Bảng tổng hợp đơn hàng đang chậm đối với dữ liệu sau 09:20, giờ Việt Nam. Các dữ liệu trước mốc này chưa ghi nhận ảnh hưởng trong các kiểm tra hiện tại. Nhóm vận hành đang xử lý backlog; dashboard có thể tiếp tục hiển thị số cũ. Lần cập nhật tiếp theo lúc 10:15. Chưa có thời điểm phục hồi đã xác nhận.

Nêu điều đã biết, điều chưa biết, ảnh hưởng và lần cập nhật tiếp theo. Không đưa một thời gian phục hồi thiếu căn cứ để tạo cảm giác chắc chắn.

Thông báo hết sự cố không chỉ là “pipeline đã xanh”. Cần xác nhận đường đọc của consumer, trạng thái chất lượng, backlog còn lại và tác động của việc sửa lịch sử. Nếu thay đổi dữ liệu quá khứ, thông báo rõ phạm vi để consumer làm mới cache hoặc báo cáo.

## 8. Biến phản hồi thành cải tiến có thể đo

### 8.1. Kết hợp ba nguồn bằng chứng

Một danh sách cải tiến đáng tin cậy xuất phát từ:

- **Bằng chứng vận hành:** vi phạm SLO, backlog, retry, chi phí, sự cố lặp lại.
- **Bằng chứng sử dụng:** truy vấn thực tế, consumer hoạt động, khả năng hoàn thành tác vụ.
- **Phản hồi trực tiếp:** yêu cầu hỗ trợ, phỏng vấn ngắn, khó khăn khi onboarding.

Không lấy “ít ticket” làm bằng chứng duy nhất rằng sản phẩm tốt. Consumer có thể đã bỏ dùng, tự sao chép dữ liệu hoặc không biết nơi báo lỗi.

Đo sự hài lòng hoặc thời gian xử lý hỗ trợ cần phân nhóm theo loại yêu cầu. Ticket cấp quyền nhanh có thể làm đẹp thời gian trung bình, trong khi lỗi dữ liệu nghiêm trọng vẫn tồn đọng.

### 8.2. Viết vấn đề trước khi viết giải pháp

So sánh hai mô tả backlog:

- Yếu: “Tăng worker streaming”.
- Tốt hơn: “Sau gián đoạn 10 phút ở tải đỉnh, backlog cần khoảng 38,5 phút để rút hết với cấu hình hiện tại, vượt mục tiêu phục hồi 20 phút. Cần kiểm chứng lựa chọn tăng năng lực, giảm chi phí xử lý hoặc kết hợp cả hai.”

Mỗi hạng mục nên ghi:

| Trường | Nội dung |
| --- | --- |
| Vấn đề | Consumer nào gặp khó khăn, ở hoàn cảnh nào |
| Bằng chứng | SLI, ticket, truy vấn hoặc kết quả kiểm thử |
| Ảnh hưởng | Quyết định bị chậm, rủi ro sai, chi phí phát sinh |
| Giả thuyết | Thay đổi nào có thể xử lý nguyên nhân |
| Tiêu chí thành công | Chỉ số đích và điều kiện kiểm chứng |
| Ràng buộc | Quyền riêng tư, ngân sách, tương thích, lịch triển khai |
| Chủ sở hữu | Ai thực hiện và ai xác nhận kết quả |
| Theo dõi | Khi nào đo lại và khi nào hủy/đổi hướng |

Ưu tiên có thể cân nhắc mức ảnh hưởng, tần suất, rủi ro và công sức. Không để một điểm số tự động che khuất nghĩa vụ tuân thủ hoặc rủi ro dữ liệu sai.

### 8.3. Dùng chu trình thử nghiệm nhỏ

Một vòng cải tiến gồm:

```text
Quan sát → Nêu giả thuyết → Đặt tiêu chí → Thử thay đổi
         → Đo lại → Giữ, điều chỉnh hoặc hoàn tác
```

Ví dụ, nhóm giả thuyết việc tách backfill sẽ giảm hàng đợi truy vấn tương tác:

1. Lưu đường cơ sở trên tập truy vấn và tải đã chọn.
2. Xác định tiêu chí cho độ trễ consumer, thời gian batch, độ đúng và chi phí.
3. Thử trên môi trường hoặc phạm vi được kiểm soát với dữ liệu được phép sử dụng.
4. So sánh ở cùng mức đồng thời và khối lượng.
5. Chỉ giữ thay đổi nếu lợi ích phù hợp với chi phí và không làm xấu chất lượng.
6. Cập nhật runbook, hồ sơ năng lực và tài liệu consumer sau khi chấp nhận.

Không dùng thay đổi đồng thời nhiều yếu tố rồi quy toàn bộ cải thiện cho việc tăng tài nguyên.

## 9. SLO, ngân sách lỗi và quyết định ưu tiên

Ngân sách lỗi là phần vi phạm mà mục tiêu phục vụ cho phép trong cửa sổ đo, không phải quyền bỏ qua sự cố.

Với SLO 99,5% trên 10.000 lần kiểm tra dự kiến, theo cách tính nhị phân đã thống nhất:

```text
Ngân sách lỗi = (1 - 0,995) × 10.000 = 50 lần kiểm tra không đạt
```

Cần quy định cách đối soát các lần kiểm tra thiếu. Không giảm mẫu số bằng cách bỏ các lần không thu được số liệu khi pipeline hoặc giám sát có lỗi.

Nếu ngân sách bị tiêu nhanh, nhóm có thể ưu tiên sửa độ tin cậy, giới hạn thay đổi rủi ro hoặc điều chỉnh lịch backfill. Nếu mục tiêu đang bị vi phạm vì tải tăng, phải xem cả năng lực và thiết kế sản phẩm, không chỉ yêu cầu nhóm trực “theo dõi sát hơn”.

SLO chất lượng và SLO độ mới có thể đánh đổi trong một số tình huống. Không công bố dữ liệu chưa qua kiểm tra như dữ liệu đã được xác nhận chỉ để đạt độ mới. Owner phải xác định cách phục vụ suy giảm, nhãn cảnh báo và trường hợp cần dừng công bố.

## 10. Chi phí là một phần của chất lượng vận hành

Theo dõi tổng chi phí là cần thiết nhưng chưa đủ. Khi nhu cầu tăng, tổng chi phí tăng có thể hợp lý nếu giá trị sử dụng tăng tương ứng.

Các chỉ số đơn vị có thể gồm:

- Chi phí cho một triệu sự kiện được xử lý thành công.
- Chi phí cho một GB dữ liệu hợp lệ được công bố.
- Chi phí cho một lần làm mới mô hình hoặc một nhóm truy vấn đại diện.
- Chi phí hỗ trợ theo consumer hoặc theo loại yêu cầu.

Phải ghi rõ tử số có gồm lưu trữ, compute, egress, retry, observability và phần chi phí nền tảng phân bổ hay không. Nếu mẫu số chỉ đếm bản ghi hợp lệ, việc loại quá nhiều bản ghi có thể làm chi phí đơn vị tăng; điều đó là tín hiệu cần giải thích, không phải lý do để bỏ kiểm tra chất lượng.

Cân đối bốn yếu tố cùng lúc: **độ đúng, độ mới, khả năng phục vụ và chi phí**. Không có cấu hình rẻ nhất một cách tuyệt đối nếu chưa xác định cam kết sản phẩm.

## 11. Giữ quản trị trong mọi vòng cải tiến

### 11.1. Thay đổi giao diện có kiểm soát

Thêm consumer hoặc tối ưu mô hình có thể làm thay đổi hợp đồng dữ liệu. Cần phân biệt:

- Thay đổi triển khai bên trong nhưng giữ nguyên đầu ra.
- Thêm cột hoặc giao diện mới.
- Đổi kiểu dữ liệu, ý nghĩa cột, grain, khóa hoặc thời gian cập nhật.
- Ngừng bảng, đổi quyền hoặc rút ngắn thời gian lưu giữ.

Một thay đổi có vẻ “thêm vào” vẫn có thể làm hỏng consumer dùng `SELECT *` hoặc kiểm tra schema cứng. Đánh giá tác động dựa trên lineage và cách dùng thực tế, không chỉ dựa trên tên loại thay đổi.

Với thay đổi không tương thích, cần kế hoạch phiên bản, thông báo, thời gian chuyển đổi và bằng chứng consumer đã chuyển. Không chỉ gửi thông báo rồi xóa bản cũ đúng ngày nếu chưa xử lý các phụ thuộc quan trọng.

### 11.2. Quyền truy cập và vòng đời dữ liệu

Tăng năng lực lưu trữ không đồng nghĩa được phép giữ dữ liệu lâu hơn. Backfill cũng không tự cấp quyền đọc nguồn nhạy cảm.

Mỗi đợt thay đổi nên kiểm tra:

- Dữ liệu có đi sang vị trí lưu trữ hoặc vùng truy cập mới không?
- Log, mẫu lỗi và ticket có làm lộ dữ liệu không?
- Snapshot và bản sao có tuân thủ vòng đời dữ liệu không?
- Lineage và catalog có phản ánh đường dữ liệu mới không?
- Quyền của consumer có còn đúng sau khi tạo view hoặc bảng mới không?

Quản trị hiệu quả làm cho cách dùng đúng trở nên dễ thực hiện, thay vì chỉ thêm một vòng phê duyệt ở cuối.

## 12. Nhịp vận hành đề xuất

Chọn tần suất theo mức quan trọng của sản phẩm; bảng sau là điểm khởi đầu, không phải quy tắc bắt buộc.

| Nhịp | Công việc | Đầu ra |
| --- | --- | --- |
| Theo ca hoặc hằng ngày | Kiểm tra SLO, độ mới, chất lượng, backlog và sự cố | Ngoại lệ cần hành động, người xử lý |
| Hằng tuần | Xem ticket lặp lại, lỗi tiêu tốn công vận hành, truy vấn chậm | Hạng mục cải tiến nhỏ, cập nhật tài liệu |
| Hằng tháng | So tải thực với dự báo, rà chi phí và consumer | Hồ sơ năng lực và dự báo mới |
| Trước chiến dịch hoặc ra mắt consumer lớn | Kiểm thử tải, quota, phục hồi và kịch bản suy giảm | Quyết định sẵn sàng hoặc điều kiện còn thiếu |
| Sau sự cố quan trọng | Phân tích nguyên nhân và điều kiện làm tăng ảnh hưởng | Hành động có owner, hạn hoàn tất và cách xác nhận |
| Theo chu kỳ sản phẩm | Rà phạm vi, SLO, quyền, phiên bản và mức sử dụng | Giữ, thay đổi, hợp nhất hoặc ngừng sản phẩm |

Một cuộc họp không tự tạo ra cải tiến. Mỗi nhịp cần đầu ra có người phụ trách; các hành động cũ phải được kiểm tra xem đã tạo kết quả hay chỉ được đánh dấu hoàn tất.

## 13. Bài thực hành tổng hợp

### Đề bài

Bạn phụ trách sản phẩm dữ liệu đơn hàng với các giả định sau:

- Luồng sự kiện trung bình 1.000 sự kiện/giây, đỉnh 4.000 sự kiện/giây.
- Mỗi sự kiện trung bình 1 KB theo đơn vị thập phân.
- Lớp raw giữ 7 ngày với ba bản sao vật lý; chưa xét nén và overhead.
- Benchmark streaming đạt 800 sự kiện/giây/đơn vị; lập kế hoạch ở 70% năng suất benchmark.
- Khi toàn bộ xử lý dừng 10 phút ở tải đỉnh, nguồn vẫn tiếp tục đưa sự kiện vào hàng đợi.
- Mục tiêu là xử lý hết backlog trong 20 phút sau khi hoạt động lại, đồng thời chịu được mất một đơn vị.
- Luồng ERP batch riêng xử lý 240 GB, có 50 phút xử lý hữu ích, năng suất benchmark 80 GB/giờ/đơn vị, mức sử dụng mục tiêu 65%.
- Một consumer báo dashboard chậm sau khi có backfill; chưa có bằng chứng nút thắt nằm ở compute.

Hãy:

1. Tính dung lượng đầu vào ngày và dung lượng raw tối thiểu theo giả định.
2. Tính số đơn vị streaming cho mục tiêu đỉnh và cho mục tiêu phục hồi.
3. Ước lượng số đơn vị batch, nêu vì sao phải benchmark lại.
4. Liệt kê ba phép đo để điều tra dashboard chậm trước khi tăng tài nguyên.
5. Viết nội dung cần lấy từ consumer và một tiêu chí thành công cho cải tiến.
6. Nêu hai kiểm tra quản trị trước khi tách backfill sang tài nguyên riêng.

### Tự đối chiếu

1. Đầu vào là **86,4 GB/ngày**; raw theo giả định là **1.814,4 GB**. Đây chưa phải dự toán lưu trữ đầy đủ.
2. Chịu tải đỉnh với một đơn vị dự phòng cần **9 đơn vị**. Mục tiêu xử lý backlog 2,4 triệu sự kiện trong 20 phút khi mất một đơn vị cần **12 đơn vị**, với điều kiện không có nút thắt khác.
3. Batch cần **6 đơn vị theo mô hình tuyến tính**. Cần kiểm tra lại skew, I/O, shuffle, phần việc tuần tự và mức tranh chấp thực tế.
4. Ví dụ ba phép đo: thời gian chờ so với thời gian chạy truy vấn; số truy vấn đồng thời và lịch backfill; byte quét cùng kế hoạch truy vấn. Có thể bổ sung tình trạng ghi/đọc bảng, cache và bảo trì.
5. Cần tên dashboard, truy vấn hoặc ID chạy, thời điểm kèm múi giờ, kết quả mong đợi, mức ảnh hưởng. Tiêu chí cải tiến có thể là p95 độ trễ của tập truy vấn đại diện giảm về mục tiêu đã thống nhất mà không làm trễ batch, tăng lỗi dữ liệu hoặc vượt ngân sách đã duyệt.
6. Kiểm tra quyền đọc/ghi và dữ liệu nhạy cảm ở vùng mới; kiểm tra lineage, vòng đời snapshot/log và quy trình công bố lại dữ liệu.

Không thể kết luận “cần thêm warehouse” chỉ từ thông tin consumer báo chậm. Bài toán yêu cầu tìm bằng chứng trước khi chọn giải pháp.

## 14. Checklist trước khi coi sản phẩm sẵn sàng mở rộng

- [ ] Có consumer, owner và đầu mối hỗ trợ được xác định.
- [ ] Có giao diện, grain, định nghĩa nghiệp vụ và giới hạn sử dụng rõ ràng.
- [ ] SLI/SLO có cửa sổ, mẫu số, điều kiện vi phạm và cách xử lý thiếu quan sát.
- [ ] Có đường cơ sở cho tải trung bình, cao điểm và phân bố lệch.
- [ ] Có dự báo kịch bản cơ sở, cao điểm và phục hồi.
- [ ] Có tính riêng năng lực nhận tải mới và năng lực xử lý backlog.
- [ ] Benchmark phản ánh dữ liệu, đồng thời, cache và phụ thuộc thực tế.
- [ ] Backfill, bảo trì và tác vụ kiểm tra chất lượng không bị bỏ khỏi kế hoạch.
- [ ] Có giới hạn, cảnh báo, runbook và cách phục vụ suy giảm đã thống nhất.
- [ ] Consumer biết nơi báo vấn đề và thông tin cần gửi.
- [ ] Phản hồi và sự cố được chuyển thành hạng mục có bằng chứng, owner và tiêu chí kết quả.
- [ ] Thay đổi năng lực đi kèm kiểm tra chi phí, quyền truy cập, lineage và vòng đời dữ liệu.
- [ ] Có thời điểm hoặc điều kiện xem xét lại kế hoạch.

## Kết luận

Lập kế hoạch năng lực, hỗ trợ consumer và cải tiến liên tục là một vòng vận hành chung. Nhu cầu consumer xác định cam kết; cam kết định hướng cách đo và tính năng lực; vận hành và hỗ trợ tạo bằng chứng để cải tiến.

Một sản phẩm dữ liệu trưởng thành không chỉ chạy được hôm nay. Nó có thể giải thích giới hạn của mình, phục hồi có kế hoạch, giúp consumer sử dụng đúng và chứng minh rằng mỗi thay đổi làm dịch vụ tốt hơn.
