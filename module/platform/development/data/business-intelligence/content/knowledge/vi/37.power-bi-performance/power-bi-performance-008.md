# Ghi nhận thời gian phản hồi và đối chiếu số liệu sau mỗi thay đổi

## 1. Vì sao phải đo trước và sau mỗi thay đổi?

Một báo cáo Power BI có thể mở nhanh nhưng chậm khi đổi slicer; một visual có thể tải chậm trong khi các visual khác phản hồi bình thường; một measure có thể tính nhanh trên máy phát triển nhưng chậm khi nhiều người cùng truy cập Power BI Service. Nếu chỉ dựa vào cảm giác, nhóm BI khó xác định nguyên nhân và không biết thay đổi vừa thực hiện có thật sự cải thiện trải nghiệm hay không.

Quy trình tối ưu cần hai phép kiểm tra độc lập:

- **Hiệu năng:** cùng một thao tác có hoàn thành nhanh hơn, ổn định hơn và ít gây tải hơn không?
- **Tính đúng đắn:** sau thay đổi, KPI, tổng số, phân nhóm và kết quả theo bộ lọc có còn đúng với định nghĩa nghiệp vụ không?

Một thay đổi chỉ được chấp nhận khi có bằng chứng về cả hai mặt. Giảm thời gian tải nhưng làm sai tổng doanh thu, bỏ mất dòng dữ liệu hoặc thay đổi hành vi slicer là một thay đổi không đạt.

Bài này hướng dẫn xây dựng baseline, ghi nhận thời gian phản hồi, dùng Performance Analyzer, đọc các thành phần thời gian, đối chiếu số liệu sau mỗi lần sửa và lưu lịch sử thử nghiệm để có thể lặp lại. Ví dụ dùng một báo cáo bán hàng nhỏ, nhưng quy trình có thể áp dụng cho báo cáo tài chính, vận hành, tồn kho hoặc chăm sóc khách hàng.

Đây là bài thuộc chương **Hiệu năng Power BI** của mô-đun **BUSINESS_INTELLIGENCE**: xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh, chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật báo cáo với Excel, Power BI, Tableau hoặc Looker.

Sau bài học, người học có thể:

1. Xác định kịch bản đo đại diện cho cách người dùng thật sử dụng báo cáo.
2. Ghi nhận baseline trước khi sửa report, DAX hoặc semantic model.
3. Dùng Performance Analyzer để đo thời gian từng visual và thao tác.
4. Phân biệt DAX query, Direct query, Visual display và Other.
5. Lặp lại phép đo có kiểm soát, tách lần tải đầu và lần tải có cache.
6. Dùng DAX Query View hoặc DAX Studio để điều tra truy vấn chậm.
7. Đối chiếu KPI, số dòng, tổng và kết quả theo filter context sau mỗi thay đổi.
8. Ghi nhật ký thay đổi và quyết định chấp nhận hay hoàn tác dựa trên bằng chứng.

## 2. Xác định điều gì cần đo

Không có một con số duy nhất đại diện cho hiệu năng của toàn bộ report. Hãy xác định hành động người dùng đang chờ:

| Kịch bản | Thời điểm bắt đầu | Thời điểm kết thúc |
|---|---|---|
| Mở report | Người dùng mở report hoặc tải lại trang | Các visual quan trọng đã hiển thị và có thể tương tác |
| Mở một trang | Người dùng chọn tab trang | Nội dung chính của trang hiển thị |
| Đổi slicer | Người dùng thay giá trị và áp dụng bộ lọc | Các visual bị ảnh hưởng đã cập nhật |
| Chọn một điểm dữ liệu | Người dùng chọn cột/điểm trên visual | Các visual liên quan hoàn tất cross-filter/highlight |
| Drill-through | Người dùng mở trang chi tiết | Trang đích và các visual chính tải xong |
| Xuất dữ liệu | Người dùng yêu cầu export | Tệp được tạo hoặc thao tác hoàn tất |

Thời gian người dùng cảm nhận là khoảng thời gian từ hành động đến khi kết quả cần thiết sẵn sàng. Performance Analyzer cung cấp thời gian xử lý theo visual và từng thành phần, nhưng không phải lúc nào cũng đại diện toàn bộ trải nghiệm mạng, trình duyệt, xác thực hoặc tải report trong Service.

Nên ghi riêng:

- **Page load:** thời gian mở trang.
- **Interaction latency:** thời gian phản hồi sau thao tác.
- **Visual duration:** thời gian được Performance Analyzer ghi cho từng visual.
- **Query duration:** thời gian truy vấn semantic model hoặc nguồn DirectQuery.
- **Refresh duration:** thời gian làm mới dữ liệu, nếu bài toán đang đo data refresh chứ không phải refresh visual.

Không nhầm **Refresh visuals** với **Data refresh**. Refresh visuals chạy lại truy vấn để cập nhật visual; data refresh nạp dữ liệu mới từ nguồn vào các bảng Import. Với DirectQuery, visual query lấy dữ liệu từ nguồn theo thao tác xem báo cáo. Hai hoạt động có mục tiêu và thời gian đo khác nhau.

## 3. Chọn kịch bản thử nghiệm đại diện

Trước khi mở Performance Analyzer, hãy viết một kịch bản ngắn. Kịch bản cần đủ cụ thể để người khác thực hiện lại đúng thao tác:

1. Mở report ở trang Tổng quan.
2. Chọn kỳ FY2026.
3. Chọn Region = West.
4. Chuyển sang trang Điều tra.
5. Chọn Channel = Online.
6. Drill-through tới trang chi tiết vùng.
7. Xóa bộ lọc và quay lại trang Tổng quan.

Kịch bản này đo được cả tải trang, thay đổi slicer, tương tác giữa visual và điều hướng. Nếu người dùng thường xuyên dùng một trang hoặc một bộ lọc cụ thể, phải đưa hành động đó vào kịch bản.

### 3.1. Kiểm soát điều kiện thử

Để so sánh trước và sau có ý nghĩa, cố định những điều kiện sau:

- Cùng file PBIX hoặc cùng phiên bản semantic model.
- Cùng máy, bộ nhớ, CPU và phiên bản Power BI Desktop khi đo tại Desktop.
- Cùng storage mode: Import, DirectQuery, Direct Lake hoặc mô hình kết hợp.
- Cùng trang, kích thước cửa sổ, bộ lọc, slicer và thứ tự thao tác.
- Cùng nguồn dữ liệu, gateway và điều kiện mạng nếu có thể.
- Cùng trạng thái dữ liệu và cùng thời điểm refresh.
- Cùng trạng thái cache khi so sánh loại tải tương ứng.
- Không chạy một tác vụ nặng khác trên máy trong lúc đo.

Nếu so sánh Desktop với Service, ghi rõ đây là hai môi trường khác nhau. Không lấy số đo Desktop làm bằng chứng duy nhất cho tốc độ của người dùng trên Service.

### 3.2. Tách tải lạnh và tải ấm

Lần đầu mở trang có thể phải nạp metadata, dựng visual hoặc truy vấn dữ liệu chưa có trong cache. Những lần sau có thể nhanh hơn do cache ở visual, semantic model, nguồn dữ liệu hoặc trình duyệt.

Nên đo hai nhóm riêng:

- **Cold run:** lần chạy trong điều kiện cache được làm mới hoặc phiên mới theo cách kiểm soát.
- **Warm run:** các lần lặp sau khi report đã tải và cache đã có cơ hội hoạt động.

Không so sánh một cold run của bản cũ với một warm run của bản mới. Không xóa cache trên môi trường dùng chung hoặc production nếu chưa có quyền và kế hoạch, vì thao tác này có thể ảnh hưởng các người dùng khác. Có thể đo trong Desktop hoặc môi trường thử nghiệm riêng để kiểm soát cache.

## 4. Tạo baseline trước khi thay đổi

Baseline là kết quả đo ban đầu của phiên bản report hiện tại. Không có baseline thì nhóm BI không thể chứng minh thay đổi vừa thực hiện đã cải thiện hay làm chậm báo cáo.

Trước khi sửa:

1. Lưu phiên bản PBIX hoặc ghi lại commit/version của semantic model.
2. Ghi lại thời điểm, máy, phiên bản Power BI Desktop và storage mode.
3. Chọn các trang và thao tác đại diện.
4. Đo ít nhất một lần tải lạnh và một nhóm lần tải ấm.
5. Ghi thời gian từng visual và thời gian người dùng cảm nhận.
6. Lưu file JSON export từ Performance Analyzer.
7. Ghi các kết quả KPI và số dòng chuẩn để đối chiếu sau sửa.

### 4.1. Lặp lại phép đo

Một lần đo đơn lẻ dễ bị ảnh hưởng bởi tải máy, mạng, cache hoặc các tác vụ chạy nền. Với một kịch bản ấm, có thể thực hiện 5 lần hoặc nhiều hơn trong cùng điều kiện và ghi median (trung vị). Khi có đủ mẫu, có thể ghi thêm p90 để thấy độ trễ ở những lần chậm hơn.

Ví dụ năm lần đổi slicer (đơn vị giây):

```text
1,8 | 1,6 | 2,1 | 1,7 | 1,9
```

Median là 1,8 giây. Ghi cả các lần đo hoặc ít nhất median, min, max và số lần thử; không chỉ giữ lại lần nhanh nhất.

Với số mẫu nhỏ, p90 chỉ mang tính tham khảo. Khi báo cáo phục vụ nhiều người dùng đồng thời, cần đo trên tập truy cập thực tế và theo dõi phân vị từ dữ liệu vận hành nếu nền tảng hỗ trợ.

### 4.2. Mẫu bảng baseline

| Trường | Ví dụ |
|---|---|
| Report | Sales Performance |
| Version | v1.8 |
| Test case | TC-02 – đổi slicer Region |
| Page | Tổng quan |
| Filter context | FY2026, Channel = All |
| Run type | Warm |
| Số lần lặp | 5 |
| Median interaction time | 1.8 s |
| Visual chậm nhất | Trend by Month |
| Thành phần lớn nhất | DAX query |
| Kết quả KPI | PASS |
| Evidence | perf-v1.8-TC02.json |

## 5. Dùng Performance Analyzer

Performance Analyzer là công cụ tích hợp trong Power BI Desktop và có thể dùng khi chỉnh sửa report trong Power BI Service. Công cụ ghi nhận thời gian tải của từng visual và chia thời gian thành các nhóm để xác định phần đang chiếm nhiều thời gian.

Trong Power BI Desktop:

1. Mở report và chọn Report view.
2. Mở tab **Optimize** hoặc **View**.
3. Chọn **Performance Analyzer** để mở pane.
4. Chọn **Start recording**.
5. Chọn **Refresh visuals** để đo các visual trên trang hiện tại.
6. Thực hiện các thao tác trong kịch bản: đổi slicer, chọn visual, chuyển trang hoặc drill-through.
7. Mở rộng từng visual để xem các thành phần thời gian.
8. Chọn **Stop** khi hoàn tất.
9. Dùng **Export** để lưu log JSON; dùng **Copy query** để lấy truy vấn DAX của visual cần điều tra.

Trong Power BI Service, người có quyền chỉnh sửa report có thể mở report ở chế độ Edit, mở Performance Analyzer trong menu View và thực hiện các thao tác tương tự. Giao diện có thể thay đổi theo phiên bản Power BI.

### 5.1. Các thành phần thời gian

| Thành phần | Ý nghĩa | Hướng điều tra |
|---|---|---|
| DAX query | Khoảng thời gian từ lúc visual gửi truy vấn đến khi semantic model trả kết quả | Measure, filter context, relationship, mô hình và truy vấn |
| Direct query | Thời gian truy vấn bên ngoài trả kết quả khi visual dùng DirectQuery | SQL/KQL, nguồn dữ liệu, index, gateway và mạng |
| Visual display | Thời gian visual vẽ nội dung lên màn hình, có thể gồm tải ảnh hoặc geocoding | Số điểm, độ phức tạp visual, custom visual và tài nguyên bên ngoài |
| Other | Thời gian chuẩn bị truy vấn, chờ visual khác hoặc xử lý nền | Tương tác, số visual, quá trình điều phối và tải giao diện |
| Evaluated parameters | Có thể xuất hiện ở một số phiên bản khi visual dùng field parameters | Đánh giá tham số và cấu hình field parameter |

Các số thời gian được tính theo khoảng bắt đầu/kết thúc của từng thao tác. Nhiều thao tác giao diện dùng chung UI thread; thời gian có thể bao gồm thời gian chờ trong hàng đợi. Vì vậy, không cộng máy móc tất cả duration của visual để suy ra thời gian người dùng cảm nhận.

### 5.2. Đọc kết quả theo mẫu

Giả sử một visual có kết quả:

| Thành phần | Thời gian |
|---|---:|
| DAX query | 1.250 ms |
| Direct query | Không có |
| Visual display | 180 ms |
| Other | 90 ms |

Trong ví dụ này, DAX query chiếm phần lớn thời gian được ghi nhận. Bước tiếp theo là copy DAX query, chạy riêng và kiểm tra measure, filter context, quan hệ và độ phức tạp truy vấn. Thay màu, font hoặc tiêu đề visual sẽ khó cải thiện nếu phần lớn thời gian nằm ở truy vấn.

Ngược lại, nếu DAX query chỉ 100 ms nhưng Visual display là 1.500 ms, hãy xem xét số lượng điểm, custom visual, ảnh ngoài, bản đồ hoặc cách hiển thị. Tối ưu DAX lúc này có thể không giải quyết nút thắt chính.

## 6. Lưu và so sánh log sau mỗi lần thay đổi

Mỗi lần thay đổi nên có một mã thử nghiệm và một thư mục bằng chứng nhất quán. Ví dụ:

```text
performance/
  SalesReport/
    v1.8/
      TC-01-page-load-cold.json
      TC-02-region-slicer-warm.json
      TC-03-drillthrough-warm.json
      reconciliation.md
    v1.9/
      TC-01-page-load-cold.json
      TC-02-region-slicer-warm.json
      TC-03-drillthrough-warm.json
      reconciliation.md
```

Tên file cần chứa report/version, test case và trạng thái cold/warm. Tránh ghi đè log cũ. Export JSON giúp lưu bằng chứng chi tiết và so sánh lại khi cần.

### 6.1. Mẫu nhật ký thay đổi

| Version | Thay đổi | Kịch bản | Median trước | Median sau | KPI đối soát | Kết luận |
|---|---|---|---:|---:|---|---|
| v1.8 → v1.9 | Giảm visual dư thừa ở trang Tổng quan | TC-01 | 4,2 s | 3,1 s | PASS | Chấp nhận |
| v1.9 → v1.10 | Sửa measure doanh thu | TC-02 | 1,8 s | 1,7 s | FAIL | Hoàn tác |
| v1.10 → v1.11 | Tối ưu truy vấn nguồn | TC-03 | 3,4 s | 2,5 s | PASS | Chấp nhận |

Các số liệu trên chỉ là ví dụ minh họa. Kết quả thật phải được đo trên report và môi trường của tổ chức.

### 6.2. Tính mức thay đổi

Có thể dùng công thức:

```text
Mức cải thiện (%) =
    (Thời gian trước - Thời gian sau)
    / Thời gian trước * 100
```

Ví dụ từ 4,2 giây xuống 3,1 giây:

```text
(4,2 - 3,1) / 4,2 * 100 = 26,2%
```

Nếu kết quả âm, thời gian sau dài hơn thời gian trước. Luôn ghi cả số đo tuyệt đối và phần trăm; giảm 50% từ 200 ms có ý nghĩa khác giảm 20% từ 10 giây.

## 7. Đối chiếu số liệu sau mỗi thay đổi

Hiệu năng tốt hơn không có nghĩa kết quả vẫn đúng. Sau mỗi lần sửa DAX, relationship, filter, visual, aggregation hoặc Power Query, chạy lại bộ kiểm tra số liệu.

Nên đối chiếu ở ít nhất bốn mức:

1. **Tổng toàn bộ:** KPI tổng có khớp nguồn hoặc baseline không?
2. **Phân nhóm:** tổng theo ngày, vùng, kênh, sản phẩm có đúng không?
3. **Filter context:** slicer, page filter, visual filter và drill-through có cho kết quả đúng không?
4. **Chi tiết:** số dòng, số đơn phân biệt, blank, zero, duplicate và các trường hợp biên có thay đổi không?

Không chỉ so sánh một card tổng. Một measure có thể giữ tổng toàn công ty nhưng phân bổ sai giữa các vùng.

## 8. Bộ dữ liệu mẫu để đối soát

Giả sử bảng FactSales có một dòng cho mỗi dòng bán hàng:

| SalesLineID | OrderID | OrderDate | Region | NetAmountVnd |
|---|---|---|---|---:|
| S-001 | O-001 | 03/01/2026 | East | 80.000 |
| S-002 | O-002 | 05/01/2026 | East | 45.000 |
| S-003 | O-003 | 06/01/2026 | West | 120.000 |
| S-004 | O-004 | 01/02/2026 | West | 80.000 |
| S-005 | O-005 | 05/02/2026 | Central | 50.000 |
| S-006 | O-006 | 07/02/2026 | Central | 25.000 |

Measure cơ sở:

```dax
Net Sales =
SUM ( FactSales[NetAmountVnd] )
```

```dax
Sales Rows =
COUNTROWS ( FactSales )
```

```dax
Order Count =
DISTINCTCOUNT ( FactSales[OrderID] )
```

Kết quả chuẩn:

| Phạm vi | Doanh thu |
|---|---:|
| East | 125.000 |
| West | 200.000 |
| Central | 75.000 |
| January 2026 | 245.000 |
| February 2026 | 155.000 |
| **Toàn bộ** | **400.000** |

Kiểm tra:

- Tổng vùng: 125.000 + 200.000 + 75.000 = 400.000.
- Tổng tháng: 245.000 + 155.000 = 400.000.
- Sales Rows = 6.
- Order Count = 6 vì sáu OrderID trong dữ liệu mẫu đều khác nhau.

Có thể dùng truy vấn DAX trong DAX Query View để xác nhận kết quả theo vùng:

```dax
EVALUATE
SUMMARIZECOLUMNS (
    DimRegion[RegionName],
    "Net Sales", [Net Sales]
)
ORDER BY
    DimRegion[RegionName]
```

Kết quả mong đợi là East 125.000, West 200.000 và Central 75.000. Truy vấn giả định model có relationship từ DimRegion tới FactSales và measure [Net Sales] đã tồn tại.

### 8.1. Kiểm tra theo tổ hợp bộ lọc

| Filter context | Kết quả mong đợi |
|---|---:|
| Không lọc | 400.000 |
| Region = West | 200.000 |
| Month = January 2026 | 245.000 |
| Region = West, Month = January 2026 | 120.000 |
| Region = Central, Month = January 2026 | BLANK hoặc 0 theo quy ước trình bày |

Trường hợp cuối không có dòng phù hợp. Giữ rõ sự khác biệt giữa không có dòng (BLANK) và một tổng thực sự bằng 0. Nếu visual thay BLANK bằng 0 để dễ đọc, measure kiểm tra vẫn cần giữ được ngữ nghĩa ban đầu.

## 9. Dùng DAX Studio để điều tra truy vấn sâu hơn

Performance Analyzer giúp tìm visual chậm và copy DAX query mà visual gửi. Khi cần phân tích sâu hơn, có thể dùng DAX Studio kết nối tới semantic model hoặc Power BI Desktop model.

Quy trình cơ bản:

1. Trong Performance Analyzer, mở visual chậm và chọn Copy query.
2. Mở DAX Studio và kết nối đúng model đang thử.
3. Dán truy vấn DAX đã copy.
4. Bật **Server Timings** và **Query Plan** nếu tài khoản/kết nối có quyền trace.
5. Chạy truy vấn với cùng filter context.
6. Kiểm tra thời gian xử lý phía server, Storage Engine requests và kế hoạch truy vấn.
7. So sánh trước/sau trên cùng truy vấn và cùng trạng thái cache.

Server Timings giúp tách thời gian xử lý ở phía server khỏi thời gian client nhận và xử lý kết quả. Query Plan hỗ trợ xác định các bước hoặc biểu thức cần chú ý. Một số trace cần quyền quản trị trên nguồn semantic model; nếu nút trace bị vô hiệu hóa, hãy làm việc với người quản trị hoặc dùng DAX Query View và các công cụ được cấp quyền.

Không dùng thời gian chạy trong DAX Studio thay thế hoàn toàn thời gian người dùng cảm nhận. DAX Studio giúp phân tích truy vấn; Performance Analyzer và phép đo trên Service giúp đánh giá report trong bối cảnh tương tác.

### 9.1. Cẩn thận với cache

DAX Studio có tùy chọn chạy truy vấn sau khi xóa cache. Điều này hữu ích khi muốn đo cold query, nhưng không đại diện mọi lần sử dụng thực tế. Hãy ghi rõ:

- Cache được giữ hay xóa.
- Query chạy lần đầu hay chạy lặp.
- Đang kết nối Desktop local hay semantic model trên Service.
- Có quyền clear cache hay không.

Không xóa cache của model dùng chung hoặc môi trường production chỉ để có một con số đẹp. Nếu không kiểm soát được cache, ghi nhận trạng thái đo và không so sánh hai lần chạy có điều kiện khác nhau.

## 10. Xác định nút thắt trước khi sửa

Đừng sửa DAX chỉ vì report chậm. Dựa vào thành phần chiếm thời gian và nơi người dùng gặp vấn đề:

| Dấu hiệu | Nơi nên điều tra trước | Ví dụ hướng xử lý |
|---|---|---|
| DAX query cao trong Import model | Measure và semantic model | Kiểm tra filter context, relationship, iterator, cardinality và query plan |
| Direct query cao | Nguồn dữ liệu hoặc đường truyền | Xem SQL/KQL, index, query folding, gateway và độ trễ mạng |
| Visual display cao | Cách hiển thị | Giảm điểm dữ liệu, kiểm tra custom visual, ảnh, bản đồ và định dạng |
| Other cao | Điều phối và tương tác | Kiểm tra số visual, slicer, cross-filter và thao tác đồng thời |
| Mọi visual chậm cùng lúc trong Service | Capacity, gateway hoặc mạng | Kiểm tra thời điểm tải cao, gateway, vùng địa lý và capacity |
| Chỉ một người hoặc một trình duyệt chậm | Thiết bị/client | So sánh browser, phiên bản, bộ nhớ, extension và mạng của người đó |

Nếu tất cả người dùng cùng chậm vào một khung giờ, hãy xem xét tải capacity hoặc nguồn dữ liệu. Nếu chỉ một vùng địa lý chậm, kiểm tra network latency và gateway. Nếu chỉ một visual chậm trong mọi điều kiện, dùng Performance Analyzer để phân tích visual và truy vấn đó.

## 11. Thực hiện thay đổi từng bước

Sau khi xác định nút thắt, chỉ thay một nhóm nguyên nhân trong một lần thử. Ví dụ:

- **Visual:** bỏ visual trùng thông tin, giảm số điểm, giới hạn số dòng bảng.
- **Slicer và tương tác:** giảm số slicer, dùng Apply all slicers khi phù hợp, chỉnh Edit interactions để tránh truy vấn không cần thiết.
- **DAX:** đơn giản hóa measure, loại bỏ phép lặp không cần thiết, giới hạn tập dữ liệu được duyệt và tránh tính lại biểu thức tốn kém.
- **Model:** dùng star schema, kiểu dữ liệu phù hợp, giảm cột không dùng, kiểm tra cardinality và relationship.
- **DirectQuery/source:** kiểm tra query folding, SQL plan, index, view, gateway và tải nguồn.
- **Capacity:** điều tra throttling, concurrency và thời gian cao điểm trước khi tăng tài nguyên.

Sau mỗi thay đổi:

1. Lưu phiên bản mới.
2. Chạy lại đúng kịch bản baseline.
3. Ghi median và các thành phần thời gian.
4. Chạy lại bộ kiểm tra số liệu.
5. So sánh cả hiệu năng và tính đúng đắn.
6. Chấp nhận, điều chỉnh tiếp hoặc hoàn tác.

Không gộp nhiều thay đổi lớn rồi chỉ đo một lần. Nếu thời gian giảm, bạn sẽ khó biết thay đổi nào tạo ra cải thiện; nếu số liệu sai, bạn sẽ khó xác định thay đổi nào gây lỗi.

## 12. Ví dụ so sánh trước và sau

Giả sử nhóm BI giảm các visual không cần thiết trên trang Tổng quan và tối ưu tương tác. Cùng máy, cùng dữ liệu, cùng filter context, cùng kịch bản và cùng nhóm warm runs được đo 5 lần.

| Kịch bản | Median trước | Median sau | Mức cải thiện |
|---|---:|---:|---:|
| Mở trang Tổng quan | 4,2 s | 3,1 s | 26,2% |
| Đổi slicer Region | 1,8 s | 1,4 s | 22,2% |
| Drill-through vùng | 2,8 s | 2,5 s | 10,7% |

Sau đó chạy đối soát:

| Kiểm tra | Trước | Sau | Kết quả |
|---|---:|---:|---|
| Tổng doanh thu | 400.000 | 400.000 | PASS |
| East | 125.000 | 125.000 | PASS |
| West | 200.000 | 200.000 | PASS |
| Central | 75.000 | 75.000 | PASS |
| January 2026 | 245.000 | 245.000 | PASS |
| February 2026 | 155.000 | 155.000 | PASS |
| Số dòng | 6 | 6 | PASS |

Trong ví dụ, thay đổi cải thiện thời gian và không làm thay đổi kết quả nghiệp vụ. Vì các điều kiện thử được giữ nhất quán, nhóm có bằng chứng hợp lý để chấp nhận phiên bản mới.

Các con số chỉ là tình huống minh họa. Không có ngưỡng “3 giây” hay “5 giây” đúng cho mọi report; tổ chức cần xác định mục tiêu theo loại báo cáo, số người dùng, storage mode, độ phức tạp và môi trường triển khai.

## 13. Đối chiếu những trường hợp dễ bị bỏ sót

Sau mỗi lần sửa, ngoài tổng chính, hãy kiểm tra:

### 13.1. Blank, zero và dữ liệu thiếu

- Không có dòng phù hợp phải được phân biệt với tổng bằng 0.
- Giá trị null trong nguồn không tự động có nghĩa là 0.
- Nếu dùng COALESCE để hiển thị 0, kiểm tra measure gốc và measure hiển thị riêng.

### 13.2. Dòng trùng và grain

- Đếm dòng fact trước/sau.
- Đếm khóa giao dịch phân biệt.
- Kiểm tra relationship có làm nhân bản dòng trong phép nối hoặc measure không.
- Đảm bảo phép tổng hợp vẫn đúng grain nghiệp vụ.

### 13.3. Thời gian và ranh giới

- Ngày đầu/cuối tháng, quý và năm.
- Năm nhuận nếu có.
- Time zone và DateTime.
- Ngày giao hoặc ngày ghi nhận ngoài kỳ.
- Bộ lọc fiscal period nếu lịch tài chính không trùng lịch dương.

### 13.4. Quyền và bộ lọc

- Kiểm tra RLS bằng tài khoản thử phù hợp.
- Kiểm tra slicer đồng bộ giữa các trang.
- Kiểm tra filter interaction và drill-through.
- Kiểm tra bookmark reset filter.
- Xác minh tổng toàn công ty và tổng theo phân vùng theo đúng quyền.

## 14. Mẫu biên bản đo và đối soát

Có thể dùng mẫu sau cho mỗi lần thay đổi:

| Trường | Nội dung cần ghi |
|---|---|
| Report / semantic model | Tên và định danh phiên bản |
| Người thực hiện | Người thay đổi và người kiểm tra |
| Thời điểm | Ngày giờ, múi giờ |
| Môi trường | Desktop/Service, workspace, capacity, browser |
| Nguồn và storage mode | Import/DirectQuery/Direct Lake/Composite |
| Test case | Mã và mô tả thao tác |
| Filter context | Ngày, vùng, kênh, role/RLS nếu có |
| Cache state | Cold/Warm/không xác định |
| Số lần chạy | n |
| Thời gian | Median, min, max, p90 nếu đủ mẫu |
| Visual chậm | Tên visual và các thành phần duration |
| Thay đổi | Mô tả đúng một nhóm thay đổi |
| KPI đối soát | Tổng, phân nhóm, số dòng, các ca biên |
| Evidence | JSON export, DAX query, ảnh hoặc kết quả đối soát |
| Quyết định | Accept / Retest / Rollback |

Không ghi dữ liệu nhạy cảm hoặc thông tin định danh người dùng thật vào log chia sẻ nếu không cần thiết. Dùng tài khoản kiểm thử và dữ liệu giả lập khi có thể.

## 15. Bài thực hành độc lập: đo và đối soát sau tối ưu

**Tình huống giả định riêng:** nhóm BI phụ trách report bán hàng có hai trang Tổng quan và Điều tra. Người dùng phản ánh đổi slicer Region chậm và trang Điều tra tải lâu. Nhóm có thể dùng Performance Analyzer trong Desktop; semantic model dùng Import mode.

### 15.1. Dữ liệu chuẩn

| SalesLineID | OrderID | OrderDate | Region | NetAmountVnd |
|---|---|---|---|---:|
| S-001 | O-001 | 03/01/2026 | East | 80.000 |
| S-002 | O-002 | 05/01/2026 | East | 45.000 |
| S-003 | O-003 | 06/01/2026 | West | 120.000 |
| S-004 | O-004 | 01/02/2026 | West | 80.000 |
| S-005 | O-005 | 05/02/2026 | Central | 50.000 |
| S-006 | O-006 | 07/02/2026 | Central | 25.000 |

### 15.2. Nhiệm vụ

1. Viết kịch bản thử gồm mở trang, đổi slicer Region, đổi tháng và drill-through.
2. Ghi baseline cold và warm; với warm, lặp ít nhất 5 lần.
3. Dùng Performance Analyzer để xác định visual chậm nhất và thành phần chiếm thời gian.
4. Copy DAX query của visual chậm và nêu cách kiểm tra thêm bằng DAX Query View hoặc DAX Studio.
5. Chọn một thay đổi có cơ sở từ số đo; ghi rõ giả thuyết trước khi sửa.
6. Chạy lại đúng kịch bản và so sánh median trước/sau.
7. Đối chiếu tổng doanh thu, doanh thu theo vùng, theo tháng và số dòng.
8. Lưu JSON export, kết quả đối soát và quyết định Accept/Retest/Rollback.
9. Giải thích vì sao không được so sánh cold run trước sửa với warm run sau sửa.
10. Nêu những phép thử bổ sung cần làm trong Power BI Service nếu người dùng vẫn phản ánh chậm sau khi publish.

### 15.3. Gợi ý tự đối chiếu

| Phạm vi | Kết quả chuẩn |
|---|---:|
| Toàn bộ | 400.000 |
| East | 125.000 |
| West | 200.000 |
| Central | 75.000 |
| January 2026 | 245.000 |
| February 2026 | 155.000 |
| West + January 2026 | 120.000 |
| Số dòng | 6 |

Một kết quả thử chỉ được chấp nhận khi:

- Kịch bản trước/sau giống nhau.
- Điều kiện máy, nguồn, storage mode và cache được ghi rõ.
- Có đủ lần chạy để tránh dựa vào một kết quả bất thường.
- Thời gian cải thiện ở chỉ số mục tiêu.
- Tổng, phân nhóm, filter context và số dòng vẫn khớp.
- Có file log và quyết định được lưu lại.

## 16. Lỗi thường gặp khi đo hiệu năng

| Lỗi | Vì sao không đáng tin | Cách sửa |
|---|---|---|
| Chỉ đo một lần | Dễ bị ảnh hưởng bởi cache và tải máy | Lặp nhiều lần, báo median |
| So cold với warm | Điều kiện thử khác nhau | Tách hai nhóm đo |
| Chỉ nhìn tổng duration | Không biết nút thắt nằm ở query hay render | Đọc từng thành phần trong Performance Analyzer |
| Cộng duration của mọi visual | Có thể tính trùng thời gian chờ và điều phối | Đo thời gian người dùng cảm nhận riêng |
| Chỉ đo Desktop | Không phản ánh capacity, gateway và mạng trong Service | Thử thêm môi trường Service |
| Sửa nhiều thứ cùng lúc | Không biết thay đổi nào tạo kết quả | Thay từng nhóm nguyên nhân |
| Chỉ kiểm tra card tổng | Có thể sai phân nhóm hoặc filter | Kiểm tra vùng, tháng, slicer và chi tiết |
| Chỉ giữ lần chạy nhanh nhất | Che giấu độ dao động | Ghi toàn bộ mẫu hoặc thống kê phù hợp |
| Xóa cache production tùy tiện | Ảnh hưởng người dùng khác và không đại diện sử dụng thường ngày | Dùng môi trường thử hoặc quy trình được duyệt |
| Không lưu log | Không thể lặp lại hoặc chứng minh kết quả | Export JSON và ghi version/test case |
| Xem thời gian DAX là toàn bộ trải nghiệm | Bỏ qua browser, mạng, render và gateway | Đo end-to-end cùng phân tích thành phần |

## 17. Checklist hoàn tất một vòng thay đổi

- [ ] Có test case cụ thể, thao tác lặp lại được.
- [ ] Đã ghi phiên bản report và semantic model trước khi sửa.
- [ ] Đã cố định môi trường, filter context, nguồn và storage mode.
- [ ] Đã tách cold run và warm run.
- [ ] Đã đo nhiều lần và ghi median.
- [ ] Đã lưu Performance Analyzer JSON.
- [ ] Đã xác định visual và thành phần chiếm thời gian.
- [ ] Nếu cần, đã copy query và phân tích sâu bằng DAX Query View/DAX Studio.
- [ ] Mỗi lần thử chỉ thay một nhóm nguyên nhân.
- [ ] Đã chạy lại cùng kịch bản sau thay đổi.
- [ ] Đã đối chiếu tổng, phân nhóm, số dòng và các filter context quan trọng.
- [ ] Đã kiểm tra BLANK, zero, duplicate và ranh giới thời gian.
- [ ] Đã kiểm tra RLS và quyền trong trường hợp có liên quan.
- [ ] Đã đo trải nghiệm trên Power BI Service nếu report triển khai cho người dùng Service.
- [ ] Đã lưu log, kết quả và quyết định Accept/Retest/Rollback.

## 18. Tài liệu tham khảo

- Microsoft Learn: [Use Performance Analyzer to examine report performance](https://learn.microsoft.com/en-us/power-bi/create-reports/desktop-performance-analyzer)
- Microsoft Learn: [Troubleshoot report performance in Power BI](https://learn.microsoft.com/en-us/power-bi/guidance/report-performance-troubleshoot)
- Microsoft Learn: [Optimization guide for Power BI](https://learn.microsoft.com/en-us/power-bi/power-bi-reports-performance)
- Microsoft Learn: [Optimize ribbon in Power BI Desktop](https://learn.microsoft.com/en-us/power-bi/create-reports/desktop-optimize-ribbon)
- DAX Studio: [Server Timing Trace](https://daxstudio.org/docs/features/traces/server-timings-trace/)
- DAX Studio: [Ribbon controls and cache options](https://daxstudio.org/docs/features/ribbon-control/)

**Kết luận:** Một vòng tối ưu có thể kiểm chứng phải bắt đầu bằng baseline, dùng đúng kịch bản và điều kiện đo, phân tích thành phần thời gian, thay đổi có giả thuyết, rồi chạy lại cùng phép thử. Chỉ chấp nhận thay đổi khi thời gian phản hồi cải thiện theo mục tiêu và các kết quả nghiệp vụ vẫn được đối soát đầy đủ. Lưu log theo phiên bản để nhóm có thể giải thích, lặp lại và hoàn tác khi cần.
