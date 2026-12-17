# Phân biệt biến đã biết trong tương lai với biến chỉ biết ở thời điểm hiện tại

> **Học phần:** AI_DEEP_LEARNING  
> **Chương:** Chuỗi thời gian  
> **Phạm vi:** Thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; bài học tập trung vào cách phân loại và sử dụng biến đầu vào theo thời điểm thông tin thực sự khả dụng khi dự báo.

Khi dự báo doanh thu tuần tới, ta có thể biết trước thứ trong tuần, ngày nghỉ và chương trình khuyến mãi đã được lên lịch. Nhưng ta chưa biết doanh thu thực tế, nhiệt độ thực tế hay lượng truy cập thực tế của tuần tới. Những biến này có thể cùng xuất hiện trong một bảng dữ liệu theo ngày, nhưng chúng không có cùng trạng thái thông tin tại thời điểm phát dự báo.

Phân biệt **biến đã biết trong tương lai** (*known future covariates*) với **biến chỉ được quan sát đến hiện tại** (*observed/past-only covariates*) là điều kiện quan trọng để xây dựng mô hình chuỗi thời gian đúng. Nếu đưa giá trị thực tế tương lai vào input lúc huấn luyện hoặc đánh giá, mô hình sẽ được nhìn thấy thông tin mà hệ thống triển khai không thể có. Kết quả offline khi đó có thể rất tốt nhưng không phản ánh hiệu năng dự báo thật.

Sau bài này, người học có thể:

1. Xác định forecast origin và tập thông tin khả dụng tại thời điểm dự báo.
2. Phân biệt biến tĩnh, biến quan sát theo thời gian, biến đã biết trong tương lai và biến tương lai chỉ có thể dự báo.
3. Phân loại biến theo thời điểm sự kiện và thời điểm dữ liệu được công bố.
4. Thiết kế input lịch sử và input tương lai cho mô hình dự báo nhiều bước.
5. Tránh leakage từ dữ liệu tương lai, lịch được cập nhật muộn và feature engineering.
6. Tạo cửa sổ dữ liệu an toàn bằng PyTorch.
7. Tích hợp covariates vào CNN/TCN, RNN encoder-decoder và Transformer.
8. Đánh giá bằng rolling-origin backtesting và metric theo từng horizon.

## 1. Forecast origin: mốc thời gian quyết định điều gì được phép dùng

### 1.1. Mốc phát dự báo

Giả sử cần dự báo doanh thu cho bảy ngày tiếp theo. Tại cuối ngày thứ Hai, hệ thống phát dự báo cho thứ Ba đến thứ Hai tuần sau. Ta gọi thời điểm cuối ngày thứ Hai là **forecast origin** (mốc dự báo), ký hiệu \(\tau\).

- Dữ liệu thực tế đã ghi nhận đến \(\tau\) có thể được dùng nếu đã sẵn sàng.
- Giá trị được lên lịch trước cho \(\tau+1,\ldots,\tau+H\) có thể được dùng nếu hệ thống đã biết chúng tại \(\tau\).
- Giá trị thực tế sẽ xảy ra sau \(\tau\) chưa thể được dùng.
- Một dự báo ngoại sinh, ví dụ dự báo thời tiết được phát hành trước \(\tau\), có thể được dùng như một input dự báo; nó không phải giá trị thời tiết thực tế tương lai.

Điều kiện không rò rỉ thông tin là mọi input tại origin \(\tau\) phải thuộc tập thông tin khả dụng tại chính thời điểm đó.

### 1.2. Tập thông tin khả dụng

Ký hiệu \(\mathcal F_\tau\) là toàn bộ thông tin hệ thống có thể truy cập tại forecast origin \(\tau\). Một dự báo nhiều bước có dạng:

\[
\hat y_{\tau+1:\tau+H}=f_\theta(\mathcal F_\tau).
\]

Viết tách theo nhóm biến:

\[
\hat y_{\tau+1:\tau+H}
=f_\theta\left(
y_{\le\tau},
x^{\mathrm{obs}}_{\le\tau},
x^{\mathrm{known}}_{\tau+1:\tau+H},
\hat x^{\mathrm{future}}_{\tau+1:\tau+H\mid\tau},
s
\right),
\]

trong đó:

- \(y_{\le\tau}\): lịch sử của biến mục tiêu.
- \(x^{\mathrm{obs}}_{\le\tau}\): các biến ngoại sinh đã quan sát đến origin.
- \(x^{\mathrm{known}}_{\tau+1:\tau+H}\): covariates tương lai đã biết tại origin.
- \(\hat x^{\mathrm{future}}_{\tau+1:\tau+H\mid\tau}\): dự báo của biến ngoại sinh tương lai, được tạo bằng thông tin có sẵn tại origin.
- \(s\): thuộc tính tĩnh của chuỗi hoặc thực thể.

Không được thay \(\hat x^{\mathrm{future}}\) bằng giá trị thực tế \(x_{\tau+h}\) chỉ vì giá trị thực tế đó có trong bảng dữ liệu sau khi sự kiện đã xảy ra.

### 1.3. Ví dụ theo lịch dự báo

Giả sử tại 18:00 ngày 10/06, hệ thống dự báo nhu cầu từ 11/06 đến 17/06:

| Biến | Giá trị từ 11/06 đến 17/06 có thể dùng tại 10/06? | Lý do |
|---|---|---|
| Thứ trong tuần | Có | Tính được từ lịch |
| Ngày lễ đã công bố | Có | Lịch đã được công bố |
| Khuyến mãi đã được phê duyệt | Có | Kế hoạch đã tồn tại tại origin |
| Doanh thu thực tế | Không | Chưa phát sinh |
| Nhiệt độ thực tế | Không | Chưa quan sát được |
| Dự báo thời tiết được phát hành trước 10/06 | Có, dưới dạng forecast input | Bản dự báo đã khả dụng tại origin |
| Giá bán dự kiến trong kế hoạch đã duyệt | Có, nếu bản kế hoạch đã được lưu trước origin | Phải dùng đúng phiên bản kế hoạch tại origin |
| Giá bán thực tế sau điều chỉnh ngày 13/06 | Không | Thông tin được tạo sau origin |

Điểm quyết định không phải là cột dữ liệu có timestamp tương lai hay không. Điểm quyết định là **giá trị đó đã sẵn có cho hệ thống tại origin hay chưa**.

## 2. Phân loại các nhóm biến trong chuỗi thời gian

### 2.1. Biến mục tiêu

Biến mục tiêu \(y_t\) là đại lượng cần dự báo, ví dụ doanh thu, nhu cầu, nhiệt độ, lưu lượng mạng hoặc số lượt truy cập. Lịch sử của \(y_t\) thường được dùng làm input, nhưng các giá trị tương lai \(y_{\tau+1:\tau+H}\) chỉ được dùng làm nhãn trong huấn luyện/đánh giá.

### 2.2. Biến quan sát theo thời gian (observed covariates)

Đây là các biến được đo hoặc ghi nhận theo thời gian và chỉ khả dụng đến thời điểm dữ liệu thực sự được cập nhật. Ví dụ:

- Lượng truy cập website đã ghi nhận.
- Nhiệt độ đo tại trạm.
- Mức tồn kho kiểm kê.
- Số giao dịch đã hoàn tất.
- Mức tải CPU hoặc lưu lượng mạng đã đo.

Tại forecast origin \(\tau\), mô hình có thể dùng lịch sử \(x^{obs}_{\le\tau}\). Giá trị thực tế \(x^{obs}_{\tau+1:\tau+H}\) chưa thể dùng trực tiếp.

### 2.3. Biến đã biết trong tương lai (known future covariates)

Đây là biến có giá trị cho các thời điểm tương lai và giá trị đó đã được biết tại forecast origin. Ví dụ:

- Giờ, ngày, thứ, tháng, quý.
- Ngày lễ hoặc lịch nghỉ đã công bố.
- Lịch mở cửa, lịch làm việc, lịch học.
- Lịch bảo trì đã lên kế hoạch.
- Chương trình khuyến mãi đã được phê duyệt.
- Giá bán hoặc mức phí đã được lên lịch và có phiên bản lưu tại origin.
- Lịch sự kiện hoặc lịch đặt chỗ đã xác nhận.

Các biến này thường hữu ích vì chúng mô tả những thay đổi tương lai có thể giải thích được bằng lịch hoặc kế hoạch.

### 2.4. Biến tương lai có thể dự báo nhưng chưa biết chắc

Một số biến tương lai không có giá trị thực tế tại origin nhưng có thể có dự báo ngoại sinh:

- Dự báo thời tiết.
- Dự báo tỷ giá hoặc giá hàng hóa.
- Dự báo nhu cầu thị trường.
- Dự báo lưu lượng giao thông.

Nên tách chúng thành nhóm **forecasted covariates** thay vì gọi là giá trị thực tế đã biết trong tương lai. Dự báo thời tiết cho ngày mai được phát hành hôm nay là thông tin có thể dùng hôm nay; nhiệt độ thực đo ngày mai không phải thông tin có thể dùng hôm nay.

### 2.5. Biến tĩnh (static covariates)

Biến tĩnh mô tả thực thể hoặc chuỗi và không thay đổi trong horizon đang xét, ví dụ:

- Vị trí cửa hàng.
- Loại sản phẩm.
- Diện tích nhà xưởng.
- Nhóm khách hàng.
- Loại cảm biến.

Một thuộc tính có thể được cập nhật theo thời gian trong hệ thống tổng thể nhưng được xem là tĩnh trong một khoảng dự báo nếu giá trị tại origin được cố định cho horizon. Nếu thuộc tính thay đổi theo kế hoạch tương lai, hãy biểu diễn nó thành covariate theo thời gian đã biết trong tương lai.

### 2.6. Bảng phân biệt tổng hợp

| Nhóm | Ký hiệu gợi ý | Input tại origin \(\tau\) | Ví dụ |
|---|---|---|---|
| Target history | \(y_{\le\tau}\) | Lịch sử đến origin | Doanh thu các ngày trước |
| Observed historical | \(x^{obs}_{\le\tau}\) | Giá trị quan sát đến origin | Nhiệt độ đã đo, tồn kho đã kiểm kê |
| Known future | \(x^{known}_{\tau+1:\tau+H}\) | Giá trị tương lai đã có tại origin | Lịch, ngày lễ, khuyến mãi đã duyệt |
| Forecasted future | \(\hat x_{\tau+1:\tau+H\mid\tau}\) | Bản dự báo được phát hành không muộn hơn origin | Dự báo thời tiết |
| Static | \(s\) | Thuộc tính khả dụng tại origin | Khu vực, loại cửa hàng |
| Unknown future actual | \(x^{actual}_{\tau+1:\tau+H}\) | Không được dùng làm input | Nhiệt độ thực tế, doanh thu thực tế tương lai |

### 2.7. “Có thể dự báo” không đồng nghĩa “đã biết”

Một biến có tính dự báo mạnh đối với target vẫn không tự động trở thành known future. Ví dụ nhiệt độ thường ảnh hưởng nhu cầu điện, nhưng nhiệt độ ngày mai chưa xảy ra. Nếu hệ thống có dự báo thời tiết, hãy dùng bản dự báo thời tiết tại origin; nếu không có, mô hình chỉ được dùng lịch sử nhiệt độ hoặc các kịch bản được xác định trước.

Tương tự, một kế hoạch khuyến mãi có thể được biết trước nhưng có khả năng bị thay đổi. Chỉ dùng phiên bản kế hoạch mà hệ thống thật sự có tại origin, không dùng bản kế hoạch cuối cùng được cập nhật sau khi kết quả đã biết.

## 3. Thời điểm sự kiện và thời điểm dữ liệu khả dụng

### 3.1. Event time và availability time

Một bản ghi có thể có hai mốc thời gian:

- **Event time:** thời điểm sự kiện xảy ra hoặc giá trị mô tả.
- **Availability time:** thời điểm giá trị được hệ thống nhận, công bố hoặc có thể truy cập.

Ví dụ, doanh thu của ngày 10/06 có event time là ngày 10/06 nhưng chỉ được đối soát và công bố lúc 09:00 ngày 11/06. Nếu dự báo được phát lúc 18:00 ngày 10/06, doanh thu ngày 10/06 chưa chắc đã có sẵn đầy đủ.

Điều này có nghĩa “đến hiện tại” phải được xác định theo availability time, không chỉ theo timestamp gắn với bản ghi.

### 3.2. Độ trễ cập nhật (reporting delay)

Các nguồn dữ liệu thường có độ trễ:

- Giao dịch có thể được hoàn tất sau vài phút hoặc vài ngày.
- Số liệu kinh doanh có thể được chốt vào ngày hôm sau.
- Dữ liệu cảm biến có thể đến muộn do mất kết nối.
- Số liệu kinh tế có thể được công bố lần đầu rồi điều chỉnh.

Khi xây input, chỉ dùng những record đã khả dụng tại origin. Nếu target có độ trễ, lịch sử target có thể phải kết thúc sớm hơn forecast origin.

### 3.3. Dữ liệu được sửa đổi và vintage

Một số dữ liệu được cập nhật sau lần công bố đầu tiên. Ví dụ dự báo thời tiết cho ngày 15/06 được phát hành ngày 10/06, rồi cập nhật ngày 12/06. Khi backtest origin 10/06, chỉ được dùng bản phát hành có sẵn ngày 10/06.

**Vintage** là phiên bản dữ liệu đúng tại một thời điểm phát hành. Để backtest trung thực, cần lưu lịch sử các phiên bản hoặc snapshot as-of-time. Dùng bản mới nhất cho mọi origin sẽ làm rò rỉ thông tin tương lai.

### 3.4. Bảng as-of-time

Một bảng quản lý availability có thể có cấu trúc:

| entity_id | event_time | available_at | variable | value | vintage |
|---|---|---|---|---:|---|
| store_01 | 11/06 | 10/06 08:00 | planned_promo | 1 | plan_v1 |
| store_01 | 11/06 | 12/06 09:00 | actual_promo | 0 | actual_v1 |
| station_02 | 11/06 | 10/06 06:00 | weather_forecast | 31.0 | wx_0606 |
| station_02 | 11/06 | 12/06 00:00 | actual_temperature | 29.4 | observed_v1 |

Tại origin 10/06 18:00, planned_promo và weather_forecast đã khả dụng. actual_promo và actual_temperature chỉ khả dụng sau đó. Bảng trên là ví dụ minh họa cho nguyên tắc temporal availability.

## 4. Ví dụ thực tế theo từng lĩnh vực

### 4.1. Dự báo nhu cầu bán lẻ

| Biến | Phân loại | Cách dùng |
|---|---|---|
| Doanh thu ngày trước | Target history | Input lịch sử |
| Lượt khách đã ghi nhận | Observed historical | Input lịch sử |
| Thứ/ngày lễ | Known future | Input cho horizon |
| Khuyến mãi đã duyệt | Known future | Input theo lịch |
| Nhiệt độ thực tế tuần tới | Unknown future actual | Không đưa vào input |
| Dự báo thời tiết phát hành hôm nay | Forecasted future | Input nếu lưu đúng vintage |
| Loại cửa hàng | Static | Context cho mô hình |

Nếu chiến dịch khuyến mãi có thể bị hủy, có thể dùng kế hoạch đã biết cùng trạng thái xác nhận hoặc kịch bản; không thay bằng trạng thái thực tế sau khi chiến dịch diễn ra.

### 4.2. Dự báo tải điện

- Lịch và giờ trong ngày: known future.
- Ngày lễ và lịch làm việc: known future.
- Nhiệt độ thực đo: observed historical.
- Dự báo nhiệt độ phát hành trước origin: forecasted future.
- Tải điện thực tế: target history và nhãn tương lai.

Nếu chỉ dùng nhiệt độ lịch sử mà không có forecast thời tiết, mô hình phải dự báo tải điện mà không nhìn thấy thời tiết thực tế tương lai.

### 4.3. Dự báo lưu lượng mạng

- Giờ, thứ, ngày nghỉ: known future.
- Lưu lượng mạng đã đo: observed historical hoặc target history.
- Lịch triển khai nâng cấp mạng đã xác nhận: known future.
- Sự cố chưa xảy ra: unknown future.
- Cảnh báo dự báo từ hệ thống khác: forecasted covariate nếu đã có tại origin.

### 4.4. Dự báo lịch bảo trì máy móc

Lịch bảo trì được phê duyệt cho tuần tới là known future. Rung động, nhiệt độ động cơ và tiếng ồn chỉ được quan sát đến hiện tại là observed historical. Không được dùng tín hiệu cảm biến thu sau thời điểm dự báo để dự đoán hỏng hóc trong backtest.

## 5. Đưa covariates vào mô hình dự báo

### 5.1. Tách nhánh lịch sử và tương lai

Một mô hình nhiều bước nên nhận hai nhóm tensor riêng:

\[
X_{\mathrm{past}}
=\left[y_{\tau-L+1:\tau},
x^{obs}_{\tau-L+1:\tau}\right],
\]

\[
X_{\mathrm{future}}
=x^{known}_{\tau+1:\tau+H}
\quad\text{(và forecast inputs nếu có)}.
\]

Nhánh lịch sử mô tả những gì đã xảy ra. Nhánh tương lai mô tả lịch/kế hoạch hoặc dự báo ngoại sinh đã sẵn có cho từng bước cần dự báo.

Việc tách tensor giúp kiểm soát feature availability rõ ràng. Nếu gộp tất cả thành một ma trận theo thời gian mà không có quy ước, rất dễ vô tình đưa actual future values vào model input.

### 5.2. Mô hình autoregressive

Mô hình autoregressive dự báo từng bước:

\[
\hat y_{\tau+1}
=f(y_{\le\tau},x_{\le\tau},x^{known}_{\tau+1}),
\]

\[
\hat y_{\tau+h}
=f(y_{\le\tau+h-1},
x_{\le\tau+h-1},
x^{known}_{\tau+h}).
\]

Khi dự báo nhiều bước, mô hình có thể dùng dự đoán trước đó làm input cho bước tiếp theo. Known future covariates được cung cấp đúng theo horizon tương ứng. Observed covariates chỉ được cập nhật bằng giá trị thực tế khi chúng thật sự đã xuất hiện và khả dụng; trong một forecast path được phát một lần tại \(\tau\), không thể giả vờ rằng đã quan sát được các giá trị sau \(\tau\).

### 5.3. Direct multi-horizon

Mô hình direct dự đoán cả vector horizon:

\[
[\hat y_{\tau+1},\ldots,\hat y_{\tau+H}]
=f_\theta(X_{\mathrm{past}},X_{\mathrm{future}}).
\]

Cách này tránh phải feed prediction từng bước, nhưng cần thiết kế đầu ra hoặc decoder để mỗi horizon sử dụng đúng known future features.

### 5.4. Encoder-decoder

Một encoder có thể đọc lịch sử target và observed covariates, tạo context vector. Decoder nhận context đó cùng known future covariates theo từng bước để dự báo horizon:

~~~mermaid
flowchart LR
    P["Past target + observed covariates"] --> E["History encoder"]
    E --> C["Context state"]
    K["Known future covariates"] --> D["Horizon decoder"]
    C --> D
    D --> Y["Forecast t+1 ... t+H"]
~~~

Đây là cách tổ chức phù hợp với nhiều mô hình RNN seq2seq, temporal convolution và Transformer decoder. Một số kiến trúc có thêm static context, gating hoặc attention.

### 5.5. Tích hợp vào CNN/TCN

Temporal CNN hoặc TCN có thể:

- Encode lịch sử bằng các convolution causal.
- Encode known future covariates bằng nhánh riêng.
- Nối đặc trưng lịch sử với future features tại từng horizon.
- Dùng head dự báo một hoặc nhiều bước.

Nếu convolution chạy trên chuỗi ghép lịch sử và tương lai, phải bảo đảm causal padding và mask không cho feature tương lai không hợp lệ đi ngược vào representation của thời điểm trước.

### 5.6. Tích hợp vào RNN

Với RNN encoder-decoder:

- Encoder đọc target history và observed historical covariates.
- Hidden state cuối biểu diễn bối cảnh đến origin.
- Decoder đọc known future covariates từng horizon.
- Output head tạo dự báo tương ứng.

RNN autoregressive có thể thêm previous target (ground truth trong teacher forcing lúc train, prediction lúc inference). Phải tránh dùng future target ground truth trong inference; teacher forcing là kỹ thuật huấn luyện, không phải thông tin triển khai.

### 5.7. Tích hợp vào Transformer

Transformer cho chuỗi thời gian thường có thể phân biệt:

- Static features.
- Historical observed inputs.
- Future known inputs.

Encoder xử lý lịch sử; decoder hoặc forecast head xử lý các vị trí tương lai cùng known future features. Một số kiến trúc như Temporal Fusion Transformer thiết kế riêng cho static, observed và known inputs, đồng thời dùng gating và attention để kết hợp chúng.

Attention không tự giải quyết leakage. Nếu input tensor chứa actual future covariates, Transformer vẫn sẽ học từ thông tin bị rò rỉ. Việc phân loại và tạo dữ liệu đúng phải diễn ra trước kiến trúc.

## 6. Tạo feature lịch tương lai

### 6.1. Feature lịch có thể biết trước

Các feature thường có thể tạo trực tiếp từ timestamp:

- Hour of day.
- Day of week.
- Day of month.
- Week of year.
- Month, quarter.
- Weekend indicator.
- Holiday indicator từ lịch đã công bố.
- Khoảng cách đến ngày lễ hoặc sự kiện đã lên lịch.

Với chuỗi có tính chu kỳ, có thể mã hóa tuần hoàn:

\[
\mathrm{sin}_{day}(t)=
\sin\left(2\pi\frac{\mathrm{hour}(t)}{24}\right),
\]
\[
\mathrm{cos}_{day}(t)=
\cos\left(2\pi\frac{\mathrm{hour}(t)}{24}\right).
\]

Tương tự, có thể mã hóa day-of-week với chu kỳ 7 hoặc month với chu kỳ 12. Cách này giúp mô hình nhận ra tính liên tục giữa cuối và đầu chu kỳ.

### 6.2. Lịch ngày lễ và sự kiện

Ngày lễ phải theo đúng quốc gia, vùng, lịch làm việc và năm. Sự kiện có thể thay đổi ngày hoặc bị hủy; chỉ dùng thông tin đã công bố tại origin. Không suy luận ngày nghỉ chỉ từ một quy tắc không phù hợp với địa bàn.

### 6.3. Kế hoạch có thể thay đổi

Các biến như giá bán, khuyến mãi, lịch nhân sự hoặc kế hoạch sản xuất có thể được cập nhật. Nên lưu:

- Giá trị kế hoạch.
- Thời điểm kế hoạch được tạo/công bố.
- Thời điểm có hiệu lực.
- Trạng thái phê duyệt.
- Phiên bản hoặc người cập nhật nếu phù hợp.

Khi backtest, truy vấn đúng phiên bản đã khả dụng tại origin. Nếu chỉ có bảng kế hoạch mới nhất mà không có lịch sử phiên bản, không thể giả định bảng đó phản ánh những gì hệ thống biết ở các origin trong quá khứ.

## 7. Xử lý biến tương lai chỉ có thể dự báo

### 7.1. Dùng forecast như một input riêng

Giả sử dự báo doanh thu cần nhiệt độ tương lai. Tại origin \(\tau\), ta có dự báo thời tiết:

\[
\hat T_{\tau+h\mid\tau}.
\]

Mô hình có thể dùng giá trị này cùng với lịch sử doanh thu và lịch. Đây là một forecast covariate. Nó mang sai số riêng và có thể thay đổi khi bản dự báo thời tiết mới được phát hành.

### 7.2. Dùng nhiều kịch bản

Nếu tương lai có bất định lớn, có thể dự báo theo các kịch bản:

- Kịch bản cơ sở.
- Kịch bản nhu cầu cao.
- Kịch bản nhu cầu thấp.
- Kịch bản thời tiết nóng/lạnh.

Mỗi kịch bản cung cấp một bộ future covariates khác nhau. Kết quả là dự báo có điều kiện theo kịch bản, không phải dự báo duy nhất chắc chắn xảy ra.

### 7.3. Forecast-of-forecast

Một pipeline có thể gồm:

1. Mô hình A dự báo covariate ngoại sinh.
2. Mô hình B dùng forecast của A để dự báo target.

Trong huấn luyện và backtesting, mô hình B nên nhận dự báo của A được tạo bằng dữ liệu có sẵn tại từng origin. Nếu dùng actual future covariate để train B nhưng dùng forecast ở inference, sẽ tạo train-serving skew.

### 7.4. Truyền bất định

Có thể dùng nhiều forecast paths hoặc quantiles của covariate để tạo phân phối dự báo target. Ví dụ, lấy nhiều kịch bản thời tiết rồi chạy mô hình nhu cầu trên từng kịch bản. Cách này giúp phân tích độ nhạy của target với input tương lai.

## 8. PyTorch: tạo cửa sổ dữ liệu không rò rỉ tương lai

### 8.1. Quy ước chỉ số

Trong ví dụ, \(t\) là chỉ số của **thời điểm cuối cùng đã quan sát** tại forecast origin:

- Lịch sử dùng các chỉ số \(t-L+1,\ldots,t\).
- Horizon dự báo dùng các chỉ số \(t+1,\ldots,t+H\).
- Future known covariates được lấy ở \(t+1,\ldots,t+H\).
- Target tương lai chỉ là nhãn.
- Observed covariates tương lai không được trả về trong input.

Quy ước này giả định target và observed history tại thời điểm \(t\) đã được công bố khi dự báo được phát. Nếu dữ liệu có reporting delay, phải dịch mốc kết thúc lịch sử về thời điểm khả dụng cuối cùng.

### 8.2. Dataset tạo window

~~~python
import torch
from torch.utils.data import Dataset

class ForecastWindowDataset(Dataset):
    def __init__(
        self,
        target,
        observed_past,
        known_future,
        origins,
        lookback,
        horizon,
    ):
        self.target = torch.as_tensor(
            target, dtype=torch.float32
        ).reshape(-1)
        self.observed = torch.as_tensor(
            observed_past, dtype=torch.float32
        )
        self.known = torch.as_tensor(
            known_future, dtype=torch.float32
        )
        self.origins = list(origins)
        self.lookback = int(lookback)
        self.horizon = int(horizon)

        total_steps = len(self.target)
        if self.observed.shape[0] != total_steps:
            raise ValueError("observed_past length mismatch")
        if self.known.shape[0] != total_steps:
            raise ValueError("known_future length mismatch")

        for t in self.origins:
            if t - self.lookback + 1 < 0:
                raise ValueError("origin lacks enough history")
            if t + self.horizon >= total_steps:
                raise ValueError("origin lacks future target horizon")

    def __len__(self):
        return len(self.origins)

    def __getitem__(self, index):
        t = self.origins[index]
        start = t - self.lookback + 1

        past_y = self.target[start:t + 1].unsqueeze(-1)
        past_observed = self.observed[start:t + 1]
        past = torch.cat([past_y, past_observed], dim=-1)

        future_known = self.known[
            t + 1:t + self.horizon + 1
        ]
        future_target = self.target[
            t + 1:t + self.horizon + 1
        ]

        return {
            "past": past,                   # [lookback, 1 + F_obs]
            "future_known": future_known,   # [horizon, F_known]
            "target": future_target,        # [horizon]
        }
~~~

Dataset chỉ trả lịch sử và known future covariates làm input. Target tương lai được trả riêng làm nhãn. Không có tensor observed future actual trong model input.

### 8.3. Tạo ví dụ giả lập

~~~python
import numpy as np

T = 2_000
lookback = 48
horizon = 12

rng = np.random.default_rng(7)
hour = np.arange(T) % 24
day_of_week = (np.arange(T) // 24) % 7

known_future = np.stack([
    np.sin(2 * np.pi * hour / 24),
    np.cos(2 * np.pi * hour / 24),
    np.sin(2 * np.pi * day_of_week / 7),
    np.cos(2 * np.pi * day_of_week / 7),
], axis=-1).astype("float32")

observed_past = rng.normal(size=(T, 2)).astype("float32")
target = (
    10
    + 2 * known_future[:, 0]
    + 0.5 * observed_past[:, 0]
    + rng.normal(scale=0.2, size=T)
).astype("float32")

origins = range(lookback - 1, T - horizon)
dataset = ForecastWindowDataset(
    target=target,
    observed_past=observed_past,
    known_future=known_future,
    origins=origins,
    lookback=lookback,
    horizon=horizon,
)

sample = dataset[0]
print(sample["past"].shape)
print(sample["future_known"].shape)
print(sample["target"].shape)
~~~

Các biến lịch ở đây được tính xác định từ timestamp nên có thể tạo trước. Trong dữ liệu thật, known future plans và forecast covariates phải được truy xuất theo phiên bản as-of-origin, không lấy đơn giản từ bảng giá trị mới nhất.

### 8.4. Mô hình GRU encoder-decoder dùng known future

Mô hình minh họa mã hóa lịch sử bằng GRU rồi dùng trạng thái đó khởi tạo decoder. Decoder nhận known future covariates theo từng bước và dự báo target:

~~~python
import torch
from torch import nn

class KnownFutureGRU(nn.Module):
    def __init__(
        self,
        past_features,
        future_known_features,
        hidden_size=64,
    ):
        super().__init__()
        self.encoder = nn.GRU(
            input_size=past_features,
            hidden_size=hidden_size,
            batch_first=True,
        )
        self.decoder = nn.GRU(
            input_size=future_known_features,
            hidden_size=hidden_size,
            batch_first=True,
        )
        self.head = nn.Linear(hidden_size, 1)

    def forward(self, past, future_known):
        # past: [B, lookback, past_features]
        # future_known: [B, horizon, future_known_features]
        _, context = self.encoder(past)
        decoded, _ = self.decoder(future_known, context)
        forecast = self.head(decoded).squeeze(-1)
        return forecast

model = KnownFutureGRU(
    past_features=3,
    future_known_features=4,
    hidden_size=64,
)

past = torch.randn(8, 48, 3)
future_known = torch.randn(8, 12, 4)
forecast = model(past, future_known)
print(forecast.shape)  # [8, 12]
~~~

Đây là baseline direct multi-horizon đơn giản. Decoder nhận known future features nhưng không nhận previous target predictions; các biến thể autoregressive có thể thêm feedback target hoặc scheduled sampling. Nếu dùng teacher forcing, ground-truth target tương lai chỉ được dùng trong nhánh huấn luyện đúng vị trí và không được dùng khi inference.

### 8.5. Training step

~~~python
import torch.nn.functional as F

model = model.to(device)
optimizer = torch.optim.AdamW(
    model.parameters(),
    lr=1e-3,
    weight_decay=1e-4,
)

model.train()
for batch in train_loader:
    past = batch["past"].to(device)
    future_known = batch["future_known"].to(device)
    target_future = batch["target"].to(device)

    prediction = model(past, future_known)
    loss = F.mse_loss(prediction, target_future)

    optimizer.zero_grad(set_to_none=True)
    loss.backward()
    torch.nn.utils.clip_grad_norm_(
        model.parameters(), max_norm=1.0
    )
    optimizer.step()
~~~

Với dữ liệu nhiều chuỗi, cần đưa entity ID hoặc static features vào mô hình theo thiết kế. Nếu target có missing values, tạo loss mask và chỉ tính loss trên nhãn hợp lệ; không thay missing future labels bằng giá trị giả mà không đánh dấu.

## 9. Chia train, validation và test theo thời gian

### 9.1. Không random split các cửa sổ chồng lấn

Các cửa sổ chuỗi thời gian thường chồng lấn phần lớn dữ liệu. Nếu random split theo window, một cửa sổ train có thể dùng gần như cùng lịch sử và target với cửa sổ test. Kết quả sẽ lạc quan hơn tình huống dự báo tương lai thật.

Nên chia theo thời gian hoặc theo entity tùy mục tiêu deployment. Trong từng split, mỗi sample vẫn có thể dùng lịch sử trước thời điểm origin làm context; điều đó hợp lệ nếu các giá trị này đã khả dụng.

### 9.2. Ví dụ temporal split

Giả sử index thời gian từ 0 đến \(T-1\), và:

- Train target kết thúc không muộn hơn train_end.
- Validation forecast origin bắt đầu tại train_end, target nằm sau train_end.
- Test bắt đầu sau val_end.

~~~python
lookback = 48
horizon = 12
train_end = 1_200
val_end = 1_600
T = 2_000

train_origins = range(
    lookback - 1,
    train_end - horizon + 1,
)
val_origins = range(
    train_end,
    val_end - horizon + 1,
)
test_origins = range(
    val_end,
    T - horizon,
)
~~~

Ở đây target của train nằm trong giai đoạn train; validation target bắt đầu sau train_end; test target bắt đầu sau val_end. Origin đầu tiên của validation/test được phép dùng lịch sử ngay trước ranh giới như thông tin đã quan sát tại thời điểm phát dự báo.

### 9.3. Chuẩn hóa không leakage

Mean/std, min/max, imputation parameters và feature selection phải được fit bằng train data hoặc bằng thông tin khả dụng tại origin theo đúng protocol. Không tính thống kê trên toàn bộ timeline rồi mới split nếu các thống kê đó chứa dữ liệu validation/test tương lai.

Với known future covariates, dữ liệu dùng để fit scaler vẫn phải nằm trong phạm vi huấn luyện đã định. Trong validation/test, áp dụng scaler đã fit, không fit lại trên các giá trị tương lai của split đó.

### 9.4. Split theo entity và thời gian

Với nhiều cửa hàng, thiết bị hoặc người dùng:

- Nếu mục tiêu là dự báo tương lai cho các entity đã thấy, dùng temporal split theo từng entity.
- Nếu mục tiêu là tổng quát hóa sang entity mới, giữ một nhóm entity riêng ở validation/test.
- Nếu cả thời gian lẫn entity đều quan trọng, thiết kế split hai chiều và báo rõ kịch bản đánh giá.

## 10. Rolling-origin backtesting

### 10.1. Vì sao cần rolling origin?

Một lần chia train/test không cho biết mô hình hoạt động thế nào ở các thời điểm phát dự báo khác nhau. Rolling-origin backtesting lặp lại quá trình:

1. Chọn origin \(\tau_1\).
2. Chỉ tạo input từ thông tin khả dụng tại \(\tau_1\).
3. Dự báo \(\tau_1+1\) đến \(\tau_1+H\).
4. So sánh với target thực tế sau khi đã xảy ra.
5. Dịch origin đến \(\tau_2\) và lặp lại.

Mỗi origin phải dùng đúng phiên bản known future plans và forecast covariates đã có tại origin đó.

### 10.2. Fixed-origin và rolling update

- **Fixed-origin multi-step:** phát một dự báo horizon dài tại \(\tau\), không cập nhật bằng quan sát mới sau \(\tau\).
- **Rolling update:** mỗi thời điểm mới, hệ thống nhận thêm dữ liệu đã quan sát rồi phát lại dự báo cho horizon mới.

Hai kịch bản có information set khác nhau. Không được đánh giá fixed-origin nhưng vô tình feed observed values phát sinh sau origin vào các bước tương lai.

### 10.3. Đánh giá theo horizon

Sai số tại bước \(h=1\) thường khác bước \(h=H\). Nên báo:

| Horizon | MAE | RMSE | MASE |
|---|---:|---:|---:|
| \(h=1\) | Đo trên backtest | Đo | Đo |
| \(h=2\) | Đo trên backtest | Đo | Đo |
| ... | ... | ... | ... |
| \(h=H\) | Đo trên backtest | Đo | Đo |

Không điền số liệu minh họa vào báo cáo thực nghiệm. Cần ghi số origin, horizon, entity coverage và cách tổng hợp.

### 10.4. Baseline bắt buộc

Nên so sánh với baseline đơn giản:

- Last value / naïve forecast.
- Seasonal naïve, ví dụ dùng giá trị cùng giờ ngày trước hoặc cùng thứ tuần trước.
- Moving average.
- Linear regression với lịch và lag features.

Nếu mạng nơ-ron không vượt baseline phù hợp, cần xem lại dữ liệu, horizon, preprocessing hoặc độ phức tạp mô hình.

## 11. Metric cho dự báo chuỗi thời gian

### 11.1. MAE

\[
\mathrm{MAE}=
\frac1N\sum_{i=1}^{N}|y_i-\hat y_i|.
\]

MAE dễ diễn giải theo đơn vị của target và ít nhạy với outlier hơn RMSE.

### 11.2. RMSE

\[
\mathrm{RMSE}=
\sqrt{\frac1N\sum_{i=1}^{N}(y_i-\hat y_i)^2}.
\]

RMSE phạt sai số lớn mạnh hơn. Nếu các đợt đỉnh tải hoặc nhu cầu cao có ý nghĩa quan trọng, RMSE có thể làm lộ các lỗi lớn.

### 11.3. MAPE và sMAPE

MAPE:

\[
\mathrm{MAPE}
=\frac{100}{N}\sum_i
\left|\frac{y_i-\hat y_i}{y_i}\right|.
\]

MAPE không ổn định khi \(y_i=0\) hoặc gần 0. sMAPE dùng mẫu số đối xứng dựa trên độ lớn dự đoán và thực tế, nhưng vẫn cần quy ước rõ khi cả hai gần 0. Không dùng phần trăm sai số một cách máy móc cho target có thể bằng 0 hoặc âm.

### 11.4. MASE

MASE chuẩn hóa MAE theo sai số của một baseline naïve trên tập train:

\[
\mathrm{MASE}
=
\frac{\mathrm{MAE}_{forecast}}
{\mathrm{MAE}_{naive,train}}.
\]

MASE nhỏ hơn 1 nghĩa là mô hình tốt hơn baseline naïve theo thang đo đó. Với mùa vụ, mẫu số có thể dùng seasonal naïve phù hợp. Cần xác định baseline và chu kỳ trước khi tính.

### 11.5. Metric phân vị và dự báo bất định

Nếu mô hình dự báo quantiles, dùng pinball loss:

\[
L_q(y,\hat y)=
\max(q(y-\hat y),(q-1)(y-\hat y)).
\]

Có thể đánh giá coverage của prediction intervals và độ rộng khoảng dự báo. Chỉ báo point forecast metrics sẽ không mô tả đầy đủ chất lượng của mô hình probabilistic.

## 12. Các lỗi leakage thường gặp

| Lỗi | Vì sao sai | Cách phòng tránh |
|---|---|---|
| Dùng actual weather tương lai | Giá trị chưa tồn tại tại origin | Dùng forecast vintage hoặc bỏ biến |
| Dùng lịch khuyến mãi bản cuối | Bản cuối được sửa sau origin | Lưu lịch sử phiên bản as-of-time |
| Dùng số liệu ngày chưa chốt | Availability time muộn hơn origin | Áp reporting delay |
| Tạo rolling mean có cửa sổ nhìn tương lai | Feature chứa target/observations sau origin | Dùng rolling window chỉ kết thúc tại origin |
| Nội suy hai chiều qua ranh giới tương lai | Imputation dùng giá trị tương lai | Impute theo thông tin khả dụng tại origin |
| Fit scaler trên toàn timeline | Thống kê chứa validation/test | Fit preprocessing trên train |
| Random split các window chồng lấn | Train/test chia sẻ gần như cùng dữ liệu | Temporal split và group split |
| Teacher forcing ở inference | Dùng target thật tương lai | Dùng prediction ở inference, đánh giá đúng chế độ |
| Dùng future observed covariates trong decoder | Mô hình nhận thông tin không có lúc triển khai | Chỉ feed known future hoặc forecast inputs |
| Tính feature từ trạng thái cập nhật sau origin | Availability time bị bỏ qua | Point-in-time join |
| Dùng nhãn được hiệu chỉnh sau này | Nhãn/metadata chưa có ở origin | Version hóa dữ liệu và target definition |

### 12.1. Leakage từ rolling features

Giả sử muốn tạo trung bình trượt 3 bước để dự báo tại thời điểm \(t\). Feature hợp lệ có thể là:

\[
\mathrm{mean3}_t=
\frac{y_t+y_{t-1}+y_{t-2}}{3}.
\]

Nếu dùng centered rolling mean hoặc cửa sổ chứa \(y_{t+1}\), feature đã nhìn thấy tương lai.

### 12.2. Leakage từ imputation

Nếu một giá trị bị thiếu tại ngày \(t\), nội suy tuyến tính dùng cả quan sát trước và sau \(t\) có thể hợp lý cho phân tích retrospective nhưng không hợp lệ cho dự báo online tại \(t\). Cần dùng forward fill, mô hình imputation chỉ dựa trên quá khứ hoặc một policy có thể chạy tại origin.

### 12.3. Leakage từ kế hoạch được sửa đổi

Kế hoạch bán hàng cuối cùng có thể được cập nhật sau khi đã biết nhu cầu. Nếu dùng kế hoạch cuối để dự báo ngược lại giai đoạn trước đó, model có thể nhìn thấy quyết định đã phản ứng với target. Lưu plan snapshots và truy vấn bản có sẵn trước origin.

## 13. Ví dụ thiết kế feature cho dự báo nhu cầu

Giả sử một cửa hàng dự báo nhu cầu theo giờ cho 24 giờ tiếp theo tại 08:00 hôm nay.

### 13.1. Nhóm input

**Lịch sử:**

- Nhu cầu từng giờ trong 7 ngày trước, đến 08:00 hiện tại nếu dữ liệu đã chốt.
- Nhiệt độ đã đo đến thời điểm gần nhất có dữ liệu.
- Tồn kho đã kiểm kê và khả dụng.

**Đã biết trong tương lai:**

- Giờ trong ngày và thứ trong tuần.
- Ngày lễ đã công bố.
- Lịch mở cửa.
- Chương trình khuyến mãi đã phê duyệt.
- Giá bán theo kế hoạch đang có hiệu lực.

**Dự báo ngoại sinh:**

- Dự báo nhiệt độ 24 giờ tới phát hành trước 08:00.
- Dự báo mưa nếu nguồn dự báo có lưu vintage.

**Nhãn:**

- Nhu cầu thực tế từng giờ trong 24 giờ tới, chỉ dùng để tính loss/metric.

### 13.2. Kiểm tra từng horizon

Với horizon 18:00:

- Dùng giờ 18:00 và ngày trong tuần.
- Dùng lịch khuyến mãi có hiệu lực lúc 18:00 theo snapshot 08:00.
- Dùng dự báo nhiệt độ 18:00 được phát hành trước 08:00.
- Không dùng nhiệt độ thực đo lúc 18:00.
- Không dùng doanh số thực tế lúc 18:00.

Lặp lại logic này cho mọi bước trong horizon. Mỗi feature tương lai phải có nguồn và thời điểm khả dụng rõ ràng.

## 14. Thiết kế thí nghiệm và quản lý phiên bản dữ liệu

### 14.1. Data contract

Trước khi huấn luyện, định nghĩa data contract cho mỗi biến:

| Trường | Câu hỏi cần trả lời |
|---|---|
| feature_name | Tên biến là gì? |
| event_time | Giá trị mô tả thời điểm nào? |
| available_at | Khi nào hệ thống biết giá trị? |
| update_policy | Có thể sửa đổi không, sửa theo cách nào? |
| category | Static, observed, known future hay forecasted? |
| valid_horizon | Có sẵn cho horizon nào? |
| source | Nguồn dữ liệu nào? |
| missing_policy | Xử lý khi thiếu ra sao? |
| version/vintage | Có lưu lịch sử phiên bản không? |

Data contract giúp pipeline tạo input và backtest dùng cùng định nghĩa.

### 14.2. Lưu snapshot cho mỗi forecast origin

Một backtest có thể lưu:

- Origin timestamp.
- Target history snapshot.
- Observed covariates snapshot.
- Known future covariates snapshot.
- Forecast covariate vintages.
- Model/checkpoint version.
- Preprocessing/scaler version.
- Horizon và dự đoán.

Nhờ đó có thể tái tạo chính xác input đã được dùng khi phát dự báo.

### 14.3. Ablation theo nhóm biến

Để biết known future covariates có thực sự giúp ích:

1. Train baseline chỉ dùng target history.
2. Thêm observed historical covariates.
3. Thêm calendar known future features.
4. Thêm planned future covariates.
5. Thêm forecasted external covariates.
6. So sánh metric theo horizon và nhóm entity.

Mỗi lần chỉ thay đổi một nhóm chính nếu muốn hiểu đóng góp. Nếu thêm tất cả cùng lúc, khó xác định nhóm nào tạo cải thiện hoặc gây suy giảm.

### 14.4. Kiểm tra chất lượng future plan

Một biến được gắn nhãn known future không có nghĩa nó hoàn toàn chính xác. Cần đo:

- Tỷ lệ kế hoạch bị hủy hoặc thay đổi.
- Độ trễ cập nhật.
- Mức sai khác giữa planned và actual.
- Tỷ lệ thiếu snapshot tại origin.
- Hiệu năng khi kế hoạch sai hoặc bị thiếu.

Có thể bổ sung trạng thái xác nhận, độ tin cậy hoặc kịch bản thay đổi để mô hình không xem mọi kế hoạch như sự thật chắc chắn.

## 15. Bài tập thực hành và lời giải tự đối chiếu

Các bài tập dùng dữ kiện giả định độc lập. Hãy tự phân loại và giải trước khi xem lời giải.

### Bài 1 — Phân loại biến

Một hệ thống dự báo số đơn hàng ngày mai tại 20:00 hôm nay. Các trường có sẵn:

- Số đơn hàng đến 20:00 hôm nay.
- Thứ trong tuần của ngày mai.
- Khuyến mãi đã được phê duyệt cho ngày mai.
- Nhiệt độ thực tế ngày mai.
- Dự báo nhiệt độ phát hành lúc 18:00 hôm nay.

Phân loại từng trường thành target history, known future, observed historical, forecasted future hoặc unknown future actual.

### Bài 2 — Availability time

Doanh thu ngày thứ Hai có event time là thứ Hai nhưng chỉ được chốt vào 06:00 thứ Ba. Một dự báo được phát lúc 23:00 thứ Hai. Có thể dùng doanh thu ngày thứ Hai làm observed history không? Giải thích.

### Bài 3 — Future schedule vintage

Lịch khuyến mãi cho ngày 20 được tạo ngày 10, sửa ngày 18. Backtest forecast origin ngày 12 phải dùng phiên bản nào? Vì sao không dùng phiên bản sửa ngày 18?

### Bài 4 — Horizon alignment

Forecast origin là index \(t=100\), lookback \(L=24\), horizon \(H=6\). Nêu các index dùng cho lịch sử và target/future-known. Observed future actual ở index 101–106 có được feed vào input không?

### Bài 5 — Leakage từ rolling mean

Bạn tạo feature rolling mean 3 bước bằng trung bình của \(y_{t-1},y_t,y_{t+1}\) để dự báo \(y_{t+1}\). Vì sao feature này bị leakage? Viết lại công thức chỉ dùng thông tin đến \(t\).

### Bài 6 — Dự báo thời tiết

Mô hình nhu cầu dùng nhiệt độ ngày mai. Bạn có actual temperature sau khi ngày mai kết thúc và weather forecast được phát hành hôm nay. Loại dữ liệu nào nên dùng trong backtest tại origin hôm nay?

### Bài 7 — Chọn split

Dataset có các window lookback 48 giờ, horizon 24 giờ, mỗi window dịch một giờ. Vì sao random split window không phù hợp? Đề xuất temporal split và giải thích việc dùng lịch sử trước ranh giới cho validation có hợp lệ không.

### Bài 8 — Fixed-origin và rolling update

Hệ thống phát dự báo 24 giờ vào 08:00. Đến 12:00 đã có thêm doanh thu thực tế. Nếu đánh giá dự báo đã phát lúc 08:00, có được thay các dự đoán 13:00–16:00 bằng input doanh thu vừa quan sát không? Nếu muốn dùng thông tin mới, đó là kịch bản nào?

### Bài 9 — Phân biệt known future và forecasted future

Ngày lễ đã công bố và dự báo tỷ giá cho tuần tới đều có thể được đưa vào input hôm nay. Vì sao vẫn nên phân loại chúng thành hai nhóm khác nhau?

### Lời giải tự đối chiếu

**Bài 1.**

- Số đơn hàng đến 20:00: target history.
- Thứ trong tuần ngày mai: known future.
- Khuyến mãi đã phê duyệt: known future, dùng đúng snapshot đã có lúc 20:00.
- Nhiệt độ thực tế ngày mai: unknown future actual.
- Dự báo nhiệt độ phát hành lúc 18:00: forecasted future, khả dụng tại origin.

**Bài 2.** Không. Dù event time là thứ Hai, doanh thu chỉ được chốt lúc 06:00 thứ Ba nên chưa khả dụng lúc 23:00 thứ Hai. Cần kết thúc target history ở kỳ gần nhất đã được công bố.

**Bài 3.** Dùng phiên bản được tạo ngày 10 (hoặc snapshot gần nhất đã khả dụng trước origin ngày 12). Bản sửa ngày 18 chưa tồn tại tại origin, có thể phản ánh thông tin phát sinh sau đó và gây leakage.

**Bài 4.** Lịch sử là index 77 đến 100. Target và known future là index 101 đến 106. Observed future actual tại 101–106 không được feed vào input; target tương lai chỉ là nhãn và observed future actual chỉ dùng cho phân tích sau khi đã xảy ra.

**Bài 5.** Feature dùng \(y_{t+1}\), chính là target đang cần dự báo. Công thức hợp lệ có thể là \(\mathrm{mean3}_t=(y_t+y_{t-1}+y_{t-2})/3\).

**Bài 6.** Dùng weather forecast được phát hành hôm nay và có vintage đúng tại origin. Actual temperature ngày mai chỉ dùng để đánh giá sau sự kiện, không làm input cho forecast origin hôm nay.

**Bài 7.** Các window chồng lấn nhiều giờ nên train/test có thể chia sẻ gần như cùng quan sát và target. Chia theo thời gian, bảo đảm target train kết thúc trước validation/test. Dùng lịch sử trước ranh giới làm context cho forecast đầu tiên của validation là hợp lệ vì lịch sử đó đã có tại origin.

**Bài 8.** Không được sửa dự báo fixed-origin 08:00 bằng thông tin mới; đó là dự báo được phát tại 08:00. Nếu hệ thống phát lại dự báo lúc 12:00 sau khi nhận dữ liệu mới, đó là rolling update với forecast origin mới.

**Bài 9.** Ngày lễ là lịch xác định đã công bố, còn tỷ giá tương lai là dự báo ngoại sinh có sai số và vintage. Tách nhóm giúp mô hình và pipeline biết nguồn bất định, cách cập nhật, cách backtest và cách xử lý khi forecast thay đổi.

## 16. Checklist thiết kế covariates cho forecasting

- [ ] Đã định nghĩa forecast origin và horizon.
- [ ] Đã xác định chính xác thời điểm dữ liệu được công bố, không chỉ event timestamp.
- [ ] Target history chỉ chứa giá trị đã khả dụng tại origin.
- [ ] Observed covariates tương lai không bị đưa vào input.
- [ ] Known future covariates thật sự đã được biết tại origin.
- [ ] Forecasted future covariates dùng đúng forecast vintage.
- [ ] Planned values có snapshot/version và trạng thái xác nhận.
- [ ] Static features được định nghĩa theo thực thể và horizon.
- [ ] Feature engineering chỉ dùng thông tin khả dụng tại origin.
- [ ] Rolling statistics không nhìn qua target tương lai.
- [ ] Imputation không dùng quan sát phát sinh sau origin.
- [ ] Scaler và preprocessing chỉ fit trên dữ liệu train.
- [ ] Window alignment đúng lookback, horizon và feature availability.
- [ ] Train/validation/test được chia theo thời gian và entity phù hợp.
- [ ] Backtesting tái tạo input as-of-time cho từng origin.
- [ ] Đã phân biệt fixed-origin với rolling-update evaluation.
- [ ] Có baseline naïve/seasonal naïve.
- [ ] Metric được báo theo horizon và nhóm entity.
- [ ] Đã ablation từng nhóm covariates để đo đóng góp.
- [ ] Đã đo độ trễ, chất lượng và chi phí cập nhật dữ liệu.

**Ghi nhớ:** Một covariate chỉ là **known future** khi giá trị cho thời điểm tương lai đã khả dụng tại forecast origin. Lịch, ngày lễ và kế hoạch đã duyệt thường thuộc nhóm này; doanh thu, nhiệt độ hoặc tồn kho thực tế trong tương lai thì không. Dự báo thời tiết có thể dùng như forecasted covariate nếu dùng đúng vintage đã phát hành tại origin. Cần phân biệt event time với availability time, tách nhánh lịch sử và tương lai, căn chỉnh đúng horizon, và backtest theo rolling origin. Mọi preprocessing, kế hoạch và feature phải phản ánh đúng tập thông tin có thể truy cập lúc dự báo để kết quả đo được **tái lập, công bằng và sát với triển khai thực tế**.
