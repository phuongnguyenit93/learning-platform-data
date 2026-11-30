# Exclusion filter, sampling và quota theo index

Trong Datadog, không phải mọi log đã được ingest đều cần giữ trong index với cùng chính sách. Log lỗi, sự kiện nghiệp vụ quan trọng, log truy cập thành công và thông báo health check có giá trị điều tra khác nhau.

Bài này thuộc phần **Lưu trữ logs**, tập trung vào cách kiểm soát số lượng log được index mà vẫn hiểu rõ phần dữ liệu đang giữ. Ba công cụ chính là exclusion filter, sampling và daily quota theo index. Mục tiêu không chỉ là giảm số bản ghi, mà còn là giải thích được vì sao một log có hoặc không còn trong kết quả truy vấn.

Các con số, tên index và tỷ lệ dưới đây là ví dụ thiết kế cho môi trường lab, không phải cấu hình mặc định hay khuyến nghị áp dụng nguyên xi cho production.

## 1. Phân biệt ba quyết định

| Cơ chế | Câu hỏi nó trả lời | Ví dụ |
|---|---|---|
| Index filter | Log được định tuyến vào index nào? | Log cần giữ ưu tiên vào index riêng |
| Exclusion filter và sampling | Trong log thuộc index đó, phần nào được loại khỏi index? | Loại 90% log truy cập thành công |
| Daily quota | Index còn được nhận thêm bao nhiêu log trong chu kỳ ngày? | Tối đa một lượng bản ghi đã định |
| Retention | Log đã được giữ có thể truy vấn trong bao lâu? | Giữ theo thời hạn được cấu hình |

Retention không thay thế quota. Một index có retention ngắn vẫn có thể nhận lượng log rất lớn trong ngày. Quota cũng không thay thế sampling: quota có thể làm phần cuối ngày không còn được index, còn sampling phân bổ việc giữ một phần dữ liệu theo quy tắc.

Một câu mô tả chính sách đầy đủ có thể là:

> Log quan trọng vào index riêng. Log thường được lấy mẫu theo nhóm sự kiện, chịu quota của index thường và có retention phù hợp nhu cầu điều tra.

Khi thiếu một phần trong mô tả này, người dùng dễ hiểu nhầm rằng “không tìm thấy” đồng nghĩa với “ứng dụng không hề phát sinh”.

## 2. Đi đúng thứ tự từ định tuyến đến quota

Datadog định tuyến một log vào index đầu tiên có filter phù hợp. Log không được sao chép vào mọi index có thể khớp. [Hướng dẫn chiến lược index của Datadog](https://www.datadoghq.com/architecture/a-guide-to-log-management-indexing-strategies-with-datadog/)

Trong một index, chỉ exclusion filter đang bật đầu tiên khớp với log được áp dụng; các filter phía sau không tiếp tục xử lý log đó. Quota được tính trên các log đáng lẽ được index sau exclusion filters. Khi cạn quota, log mới không tiếp tục được index. [Tài liệu Indexes](https://docs.datadoghq.com/logs/log_configuration/indexes/)

Mô hình tư duy:

```text
Log đã tới luồng xử lý phù hợp
    ↓
Chọn index khớp đầu tiên
    ↓
Tìm exclusion filter đang bật khớp đầu tiên
    ↓
Quyết định giữ hoặc loại theo sampling của filter đó
    ↓
Nếu được giữ, xét giới hạn quota của index
    ↓
Log được index và chịu retention tương ứng
```

Đây là mô hình giải thích quyết định lưu vào index, không phải toàn bộ kiến trúc thu thập log.

### Ví dụ về thứ tự index

Giả sử có ba index theo thứ tự:

| Thứ tự | Index | Filter |
|---:|---|---|
| 1 | `lab-important` | `env:lab @retention_class:important` |
| 2 | `lab-routine` | `env:lab` |
| 3 | `fallback` | `*` |

Một log vừa có `env:lab` vừa có `retention_class=important` vào `lab-important`. Nó không vào thêm `lab-routine`.

Nếu chuyển `lab-routine` lên đầu, mọi log lab sẽ khớp ở đó trước. Khi ấy việc tạo index important chưa đủ để bảo vệ dữ liệu mong muốn.

Tương tự, một catch-all `*` đặt đầu danh sách làm các filter phía sau mất cơ hội chọn log.

### Không dựa vào index sau để cứu quota của index trước

Nếu log đã được định tuyến vào index ưu tiên, việc index đó cạn quota không có nghĩa log tự đi tiếp sang index thường hoặc fallback. Khi thiết kế, phải xử lý quota của đúng index chịu trách nhiệm cho loại dữ liệu đó.

Đây là hệ quả cần nhớ của lựa chọn index đầu tiên: thứ tự định tuyến là chính sách chọn nơi nhận, không phải danh sách các nơi thử lần lượt cho đến khi tìm được nơi còn dung lượng.

## 3. Exclusion filter loại khỏi index, không phải mọi nơi lưu

Exclusion filter quyết định phần log không được giữ trong index. Log bị loại vẫn có thể dùng trong Live Tail, log-based metrics và archive nếu các đường đó được cấu hình phù hợp. [Tài liệu Indexes](https://docs.datadoghq.com/logs/log_configuration/indexes/#exclusion-filters)

Cần phân biệt:

| Hành động | Điều có thể đạt được |
|---|---|
| Giảm log phát sinh tại ứng dụng | Giảm dữ liệu từ nguồn |
| Loại log trước khi gửi hoặc trước khi ingest | Giảm dữ liệu đi tới các bước phía sau |
| Exclude tại index | Giảm phần được giữ trong index |
| Giảm retention | Thay đổi thời gian lưu của dữ liệu được giữ |
| Thiết lập archive | Tạo đường lưu dài hạn theo cấu hình riêng |

Vì exclusion diễn ra ở chính sách index, không coi nó là biện pháp tự xóa dữ liệu nhạy cảm khỏi mọi luồng. Nếu cần làm sạch một trường trước khi dữ liệu rời môi trường hoặc trước khi xử lý ở nơi khác, đó là yêu cầu thiết kế thu thập và xử lý riêng.

Archive cũng không tự tồn tại chỉ vì bật exclusion. Datadog cho phép cấu hình archive để chuyển log đã ingest, gồm cả log không được index, tới hệ thống lưu trữ cloud của tổ chức. Cần xác nhận đường archive và quyền ghi thực sự hoạt động. [Tài liệu Log Archives](https://docs.datadoghq.com/logs/log_configuration/archives/)

## 4. Đọc đúng tỷ lệ loại bỏ và tỷ lệ giữ lại

Trong ngữ cảnh exclusion, tỷ lệ cần đọc theo hướng **loại bỏ**.

| Tỷ lệ loại bỏ | Tỷ lệ giữ kỳ vọng | Ý nghĩa |
|---:|---:|---|
| 0% | 100% | Không loại các log thuộc quy tắc này |
| 50% | 50% | Giữ khoảng một nửa |
| 90% | 10% | Giữ khoảng một phần mười |
| 100% | 0% | Loại toàn bộ log thuộc quy tắc này |

Trong API, `sample_rate` biểu diễn tỷ lệ exclusion dưới dạng số; giá trị `1.0` loại toàn bộ log khớp. Filter còn có tên, query và trạng thái bật/tắt. [Tài liệu API Update an index](https://docs.datadoghq.com/api/latest/logs-indexes/update-an-index/)

Một exclusion object minh họa:

```json
{
  "name": "sample-successful-http",
  "is_enabled": true,
  "filter": {
    "query": "@event.name:http_request_completed @http.status_code:[200 TO 299]",
    "sample_rate": 0.9
  }
}
```

Đối tượng này thể hiện ý định loại 90% nhóm sự kiện được chọn, không phải giữ 90%.

Đây là ví dụ cấu trúc để đọc hiểu, không phải toàn bộ request cập nhật index.

### Sampling là kỳ vọng, không phải đếm chính xác từng lô nhỏ

Nếu một nhóm có 10.000 log và tỷ lệ giữ là 10%, số được giữ kỳ vọng khoảng 1.000. Không nên kiểm thử bằng yêu cầu “gửi đúng 10 log thì phải thấy đúng 1 log”.

Khi dữ liệu ít, biến động tương đối có thể lớn. Với log hiếm nhưng quan trọng, sampling có thể làm mất toàn bộ mẫu cần điều tra trong một khoảng ngắn.

Vì vậy, trước khi chọn tỷ lệ hãy trả lời:

- Có cần một số lượng tối thiểu bằng chứng cho loại sự kiện này không?
- Mỗi bản ghi có giá trị riêng hay phần lớn chỉ mô tả hoạt động lặp lại?
- Nếu mất một nhóm sự kiện hiếm, có nguồn bằng chứng khác không?
- Việc giữ mẫu có đủ cho mục tiêu điều tra, hay chỉ phù hợp theo dõi xu hướng?

Không có một tỷ lệ chung phù hợp mọi loại log.

## 5. Hai filter khớp không có nghĩa áp dụng hai lần sampling

Giả sử danh sách exclusion của một index là:

| Thứ tự | Tên | Query | Loại bỏ |
|---:|---|---|---:|
| 1 | sample-lab | `env:lab` | 90% |
| 2 | drop-debug | `status:debug` | 100% |

Một log lab có status debug khớp filter đầu tiên. Nó được xét theo tỷ lệ 90%; filter thứ hai không được dùng cho log đó.

Hệ quả: khoảng 10% log debug trong phạm vi lab có thể vẫn được index. Người cấu hình không thể suy ra “có drop-debug phía sau nên debug chắc chắn bị loại”.

Muốn ưu tiên loại debug, cần thay thứ tự hoặc làm điều kiện không chồng lấn.

### Không nhân các tỷ lệ như một chuỗi lọc

Với hai filter cùng có thể khớp:

```text
Filter A: loại 90%
Filter B: loại 50%
```

Không tính tỷ lệ giữ là:

```text
10% × 50% = 5%
```

Với những log đã khớp A đầu tiên, quyết định thuộc về A. B không tiếp tục giảm phần còn lại của cùng log.

Đây là khác biệt giữa một danh sách quy tắc có ưu tiên và một chuỗi xử lý trong đó mọi bước đều chạy.

### Filter đang tắt không có cùng vai trò với filter đang bật

Một quy tắc đặt đầu nhưng đang tắt không quyết định sampling của log. Khi bật lại, nó có thể che khuất các quy tắc phía sau.

Trước khi thay trạng thái, ghi nhận cả vị trí lẫn query. Chỉ nhìn tên “temporary-debug” hoặc tỷ lệ phần trăm chưa đủ để hiểu tác động.

## 6. Thiết kế một danh sách quy tắc dễ giải thích

Giả sử `lab-routine` đã nhận những log không thuộc index important. Thiết kế mẫu:

| Ưu tiên | Điều kiện | Loại bỏ | Mục đích |
|---:|---|---:|---|
| 1 | `@retain_for_incident:true` | 0% | Giữ nhóm được đánh dấu điều tra |
| 2 | `@event.name:health_check` | 100% | Không index health check lặp lại |
| 3 | Hoàn tất HTTP với status 2xx | 90% | Giữ mẫu hoạt động thành công |
| 4 | `status:debug` | 100% | Loại debug còn lại |
| Không khớp | Các log khác | Không bị các quy tắc này loại | Giữ cho nhu cầu chưa phân loại |

Điều kiện hoàn tất 2xx ở hàng 3:

```text
@event.name:http_request_completed @http.status_code:[200 TO 299]
```

Các trường này cần tồn tại, có kiểu phù hợp và có ý nghĩa thống nhất trước khi dựa vào chúng để định tuyến hoặc sampling.

Tìm theo thuộc tính dùng tiền tố `@`, còn các thuộc tính dành riêng như `service` và `status` không dùng tiền tố đó. Full-text search `*:...` không áp dụng cho index filters. [Tài liệu Log Search Syntax](https://docs.datadoghq.com/logs/explorer/search_syntax/)

### Theo dõi đường đi của từng sự kiện

| Sự kiện | Quy tắc đầu tiên khớp | Kết quả theo chính sách mẫu |
|---|---|---|
| Health check có retain_for_incident=true | 1 | Không bị exclusion loại |
| Health check không có cờ giữ | 2 | Bị loại khỏi index |
| Hoàn tất HTTP 200, status info | 3 | Giữ mẫu khoảng 10% |
| Hoàn tất HTTP 200, status debug | 3 | Vẫn dùng sampling 10%, chưa xét hàng 4 |
| Debug khác | 4 | Bị loại khỏi index |
| HTTP 500, status error | Không khớp bốn hàng trên | Không bị các filter này loại |

Hàng HTTP 200 có status debug cho thấy thứ tự là một quyết định thật sự. Nếu muốn loại mọi debug ngoại trừ cờ giữ, chuyển drop-debug lên trước quy tắc sampling 2xx.

Không thể đánh giá một filter tách rời khỏi các filter đứng trước nó.

### Cờ giữ không vượt qua mọi giới hạn

`retain_for_incident=true` trong thiết kế chỉ tránh exclusion của các quy tắc phía sau. Nó không tạo thêm quota, không vượt qua retention và không sửa việc log bị mất trước ingest.

Nếu nhóm này thật sự quan trọng, cần xem lại cách tách index và ngân sách tương ứng, thay vì coi một cờ là bảo đảm lưu trữ vô điều kiện.

## 7. Sampling theo bản ghi và theo thực thể

Hai mục tiêu phổ biến:

1. Giữ một phần log để có cái nhìn đại diện.
2. Giữ tương đối đầy đủ ngữ cảnh của một số thực thể, chẳng hạn request hoặc session.

Với mục tiêu thứ hai, có thể chọn thuộc tính làm khóa sampling. Theo API, khi đặt `sample_attribute`, chỉ log có thuộc tính đó mới được sampling theo cấu hình này. [Tài liệu API Update an index](https://docs.datadoghq.com/api/latest/logs-indexes/update-an-index/)

Ví dụ ý định:

```text
Query: env:lab @session_id:*
Khóa sampling: session_id
Loại bỏ: 90%
Mục tiêu: chọn giữ một phần session để đọc được nhiều bước liên quan
```

Trong cấu trúc API, khóa có thể được biểu diễn như:

```json
{
  "name": "sample-session-context",
  "is_enabled": true,
  "filter": {
    "query": "env:lab @session_id:*",
    "sample_attribute": "@session_id",
    "sample_rate": 0.9
  }
}
```

### Vì sao khóa nhóm có ích cho điều tra?

Giả sử một session có mười log liên quan. Nếu các bản ghi bị chọn độc lập, có thể chỉ giữ một vài bước rời rạc. Sampling theo một khóa ổn định giúp hướng chính sách tới việc giữ hoặc loại ngữ cảnh của các thực thể đã chọn.

Đây không phải bảo đảm tuyệt đối rằng mọi log của session sẽ hiện diện. Những log có thể:

- Thiếu khóa hoặc dùng khóa khác.
- Đi qua filter hay index khác.
- Bị loại bởi một quy tắc ưu tiên trước đó.
- Xuất hiện sau khi quota đã cạn.
- Chưa tới được Datadog.
- Có retention khác nhau.

Với trace, Datadog hỗ trợ sampling dựa trên trace ID và có cơ chế dùng thông tin trace khi sampling từng log. Không giả định sampling mặc định luôn độc lập theo từng dòng. Nếu cần nhất quán giữa nhiều index, tài liệu hướng dẫn dùng cùng khóa và cùng tỷ lệ, đồng thời kiểm tra filter và thứ tự quy tắc. [Tài liệu Indexes](https://docs.datadoghq.com/logs/log_configuration/indexes/#sampling-consistently-with-higher-level-entities)

### Xử lý log thiếu khóa

Tạo một truy vấn kiểm tra riêng:

```text
env:lab -@session_id:*
```

Sau đó quyết định chính sách rõ ràng cho nhóm này. Đừng coi thiếu khóa là một thực thể có ID chung hoặc tự mặc định nó bị loại theo cùng tỷ lệ.

Một cách dễ đọc là tách điều kiện có khóa và thiếu khóa thành hai phạm vi không chồng lấn, kèm quy tắc cụ thể cho từng phạm vi.

## 8. Ước lượng số lượng sau sampling

Giả sử một ngày có các nhóm không chồng lấn:

| Nhóm | Log/ngày | Tỷ lệ giữ | Log giữ kỳ vọng |
|---|---:|---:|---:|
| Quan trọng | 100.000 | 100% | 100.000 |
| HTTP 2xx thông thường | 8.000.000 | 10% | 800.000 |
| Health check | 1.500.000 | 0% | 0 |
| Các log thường khác | 400.000 | 100% | 400.000 |
| Tổng | 10.000.000 | — | 1.300.000 |

Phép tính:

```text
N_giữ_kỳ_vọng = tổng của N_nhóm × tỷ_lệ_giữ_nhóm
```

Trong ví dụ, phần important vào index riêng. Index routine dự kiến nhận:

```text
800.000 + 400.000 = 1.200.000 log/ngày
```

Đây là ước lượng khi:

- Cách phân loại đúng.
- Các nhóm không chồng lấn trong phép tính.
- Thứ tự filter phù hợp.
- Lưu lượng gần với giả định.
- Chưa bị quota cắt bớt.

Nếu hai nhóm chồng lấn, trước tiên phân chia theo quy tắc đầu tiên khớp. Không cộng ước lượng từng query một cách độc lập rồi gọi đó là tổng.

### Tại sao tỷ lệ giảm không bằng tỷ lệ giảm mọi loại chi phí?

Loại 87% bản ghi khỏi index không có nghĩa tổng hóa đơn observability giảm đúng 87%. Dữ liệu đã ingest, archive, metrics và các dịch vụ khác có cơ chế tính riêng.

Dùng mô hình số lượng để đánh giá phần index đang thiết kế, rồi đối chiếu usage và hợp đồng thực tế. Không suy ra giá tiền từ một phần trăm sampling.

## 9. Daily quota là giới hạn theo chu kỳ, không phải lấy mẫu đều

Daily quota giới hạn số log được index trong chu kỳ ngày của index. Có thể cấu hình thời điểm reset; thay đổi quota và ngưỡng cảnh báo có hiệu lực ngay. Datadog phát sự kiện khi đạt mức cảnh báo hoặc cạn quota. [Tài liệu Indexes](https://docs.datadoghq.com/logs/log_configuration/indexes/#set-daily-quota)

Giả sử quota routine là:

```text
1.500.000 log / chu kỳ ngày
```

Sau sampling, index dự kiến nhận 1.200.000 log. Dư địa còn:

```text
1.500.000 - 1.200.000 = 300.000 log
```

Dư địa này không đảm bảo đủ cho một đợt tăng lớn, nhưng cho phép tính thay vì chọn quota tùy ý.

### Tính thời gian còn lại khi có đợt tăng

Giả sử:

```text
Quota: 1.500.000
Đã dùng: 1.100.000
Tốc độ được giữ gần đây: 100 log/giây
```

Ước lượng:

```text
Còn lại = 400.000 log
Thời gian tới quota ≈ 400.000 / 100 = 4.000 giây
                    ≈ 66,7 phút
```

Đây là dự báo dựa trên tốc độ gần đây. Tốc độ có thể thay đổi, nên không dùng thời gian ước lượng như một cam kết chính xác.

### Cạn quota có thể làm mất phần cuối cửa sổ quan sát

Sampling có thể giữ một phần của nhiều giai đoạn. Quota lại có thể cho phép index hoạt động bình thường tới một mốc rồi ngừng nhận thêm trong phần còn lại của chu kỳ.

Hệ quả là số log cuối ngày giảm không nhất thiết phản ánh ứng dụng ít hoạt động hơn. Nó có thể phản ánh việc hệ thống đã chạm giới hạn lưu vào index.

Nếu index chứa cả log ít giá trị lẫn lỗi quan trọng, một đợt log ồn có thể dùng hết quota trước khi lỗi cần điều tra xảy ra. Tách chính sách theo giá trị dữ liệu giúp giới hạn ảnh hưởng này.

### Ghi rõ mốc reset và múi giờ

“Quota mỗi ngày” chưa đủ rõ nếu không nói chu kỳ bắt đầu lúc nào.

Ví dụ kế hoạch vận hành:

```text
Reset tại 00:00, UTC+07:00
Ngưỡng cảnh báo: 80%
Người chịu trách nhiệm: nhóm vận hành lab
```

Đây là lựa chọn minh họa, không phải mốc mặc định. Khi cấu hình thật, đối chiếu giờ hiển thị trong giao diện hoặc API và giờ đội vận hành dùng để bàn giao.

## 10. Thiết kế cảnh báo trước khi quota cạn

Một chính sách mẫu:

| Mức | Điều kiện thiết kế | Hành động |
|---|---|---|
| Theo dõi | Lưu lượng sau sampling lệch khỏi nền bình thường | Xem service và nhóm sự kiện tăng |
| Cảnh báo | Dùng 80% quota | Ước lượng thời gian còn lại, kiểm tra nguồn ồn |
| Khẩn cấp theo nhu cầu | Sự kiện quota reached | Xác nhận gián đoạn index, đánh giá cách tiếp tục điều tra |

Datadog có hướng dẫn tạo Event monitor cho sự kiện quota reached theo index. Query mẫu của hướng dẫn là:

```text
source:datadog datadog_index:* "daily quota reached"
```

Có thể nhóm theo `datadog_index` và chọn cửa sổ ngày khớp mốc reset để trạng thái phản ánh chu kỳ quota. [Hướng dẫn theo dõi quota index](https://docs.datadoghq.com/logs/guide/best-practices-for-log-management/#alert-on-indexes-reaching-their-daily-quota)

Trước khi dùng, kiểm tra sự kiện thực tế trong tài khoản và xác nhận tag nhóm đã xuất hiện. Không chỉ sao chép query rồi giả định mọi đích thông báo đã hoạt động.

Một thông báo hữu ích cần có:

```text
Index nào bị ảnh hưởng?
Quota và phần đã sử dụng là bao nhiêu?
Chu kỳ reset vào lúc nào?
Service hoặc event nào đang tăng?
Log quan trọng có chung index không?
Archive và metric có còn hoạt động không?
Ai quyết định thay đổi tạm thời?
Khi nào khôi phục cấu hình?
```

Không để chính cơ chế cảnh báo phụ thuộc hoàn toàn vào số log trong index đang cạn quota. Nên có tín hiệu về usage hoặc sự kiện quota để phân biệt ứng dụng yên lặng với việc ngừng index.

## 11. Sampling thay đổi ý nghĩa của phép tổng hợp

Log monitor chỉ đánh giá indexed logs được hỗ trợ. Vì vậy, thay chính sách index có thể thay đầu vào của cảnh báo. [Tài liệu Log Monitor](https://docs.datadoghq.com/monitors/types/log/)

Ví dụ:

```text
Ứng dụng phát sinh:
990 request thành công
10 request lỗi

Được giữ trong index:
99 thành công
10 lỗi
```

Tỷ lệ lỗi trong các request gốc:

```text
10 / 1.000 = 1%
```

Tỷ lệ lỗi trong log được index:

```text
10 / 109 ≈ 9,17%
```

Công thức tính trên index không sai. Nó đang đo một tập đã được giữ với tỷ lệ khác nhau theo loại sự kiện.

Những đại lượng dễ bị ảnh hưởng:

- Tổng số request suy từ Count của log.
- Tỷ lệ lỗi khi tử số và mẫu số bị giữ khác nhau.
- Số người dùng hoặc session duy nhất.
- Thống kê độ trễ nếu xác suất giữ liên quan đến độ trễ.
- Cảnh báo đếm lỗi nếu lỗi cũng bị sampling.
- So sánh giữa giai đoạn trước và sau khi đổi chính sách.

### Không tự nhân ngược để “khôi phục số thật”

Nếu giữ 10% bản ghi, nhân Count với 10 chỉ có thể là một ước lượng dưới những giả định thích hợp. Nó không khôi phục từng sự kiện bị mất, không giải quyết được thay đổi tỷ lệ theo nhóm và không dùng được như công thức chung cho unique count hay percentile.

Nếu cần KPI từ luồng log trước exclusion tại index, cân nhắc log-based metrics với bộ lọc và tag đã được thiết kế. Chúng được sinh tại ingest và có chính sách chi phí riêng. [Tài liệu Generate Metrics from Ingested Logs](https://docs.datadoghq.com/logs/log_configuration/logs_to_metrics/)

Ngay cả khi dùng metric, vẫn phải xác nhận ứng dụng phát sinh đủ sự kiện và đường thu thập hoạt động. Metric không tự sửa dữ liệu đã mất trước khi tới nơi tính.

## 12. Thực hành thay đổi trong lab

Không cần tạo hàng triệu log để hiểu quy tắc. Một tập nhỏ có nhãn rõ đủ để kiểm tra định tuyến và thứ tự; tỷ lệ sampling cần quan sát trên lượng phù hợp hơn.

### Bước 1: mô tả trạng thái trước thay đổi

Ghi lại trong tài liệu vận hành của bài tập:

```text
Thứ tự index
Filter của từng index
Thứ tự exclusion đang bật
Tỷ lệ exclusion và khóa sampling
Quota, mốc reset, ngưỡng cảnh báo
Nguồn log quan trọng
Dashboard và monitor phụ thuộc
```

Nếu dùng API cập nhật, lưu ý thao tác PUT thay thế cấu hình index bằng cấu hình gửi lên; một đoạn JSON minh họa không nên được gửi như bản cập nhật đầy đủ. [Tài liệu API Update an index](https://docs.datadoghq.com/api/latest/logs-indexes/update-an-index/)

### Bước 2: chuẩn bị các loại sự kiện dễ nhận diện

| Loại | Trường quan trọng |
|---|---|
| Important | `retention_class=important` |
| Health check | `event.name=health_check` |
| HTTP thành công | `event.name=http_request_completed`, HTTP 200 |
| HTTP lỗi | Cùng loại sự kiện, HTTP 500 |
| Debug | `status=debug` |
| Log cần giữ tạm | `retain_for_incident=true` |
| Thiếu khóa nhóm | Không có session ID |

Mỗi sự kiện có một ID thử để tìm lại và một nhãn phiên thử. Nhãn này dùng kiểm chứng trong lab, không nhất thiết thêm vào metric vận hành.

### Bước 3: dự đoán trước khi thay đổi

Với từng loại sự kiện, viết:

```text
Index dự kiến
Exclusion filter đầu tiên dự kiến
Tỷ lệ giữ dự kiến
Điều kiện quota liên quan
Nơi khác có thể tìm nếu không còn trong index
```

Nếu không dự đoán được, chưa nên dựa vào cấu hình đó để quản lý dữ liệu thật.

### Bước 4: tạo sự kiện mới và kiểm tra

Kiểm tra lần lượt:

1. Log đã tới Datadog chưa?
2. Nó có trường phân loại đúng không?
3. Nó được định tuyến đúng index không?
4. Filter nào có quyền quyết định theo thứ tự?
5. Kết quả giữ có phù hợp với tỷ lệ và khóa không?
6. Quota có còn dư không?
7. Nếu kỳ vọng có archive hoặc metric, các đường đó có dữ liệu không?

Tách kiểm tra định tuyến khỏi kiểm tra thống kê. Một bản ghi biến mất không đủ chứng minh tỷ lệ 90% hoạt động đúng; một bản ghi còn lại cũng không đủ chứng minh exclusion không hoạt động.

### Bước 5: xem các trường hợp giao nhau

Đặc biệt kiểm tra:

- Health check cũng có status debug.
- HTTP 200 cũng có status debug.
- Log có cờ giữ nhưng thuộc nhóm ồn.
- Log important không có session ID.
- Cùng session có log đi nhiều index.
- Quy tắc đầu đang tắt rồi được bật lại.

Đó là các trường hợp dễ bộc lộ sai thứ tự và sai giả định hơn một log chỉ khớp một điều kiện.

## 13. Điều tra khi không tìm thấy log

| Dấu hiệu | Giả thuyết cần xem | Cách kiểm tra |
|---|---|---|
| Có trong Live Tail nhưng không thấy trong index | Exclusion hoặc quota, cũng có thể phạm vi truy vấn khác | Kiểm tra index đích, chính sách và sự kiện quota |
| Important vào index thường | Index rộng đứng trước hoặc trường phân loại thiếu | Đọc thứ tự index và trường thực tế |
| Debug vẫn còn dù có rule loại debug | Một filter đứng trước đã khớp | Lần theo filter đang bật đầu tiên |
| Giữ nhiều hơn dự kiến | Đọc nhầm tỷ lệ, thiếu khóa sampling hoặc query không bao phủ | Kiểm tra rate, thuộc tính và tập log phù hợp |
| Session chỉ còn một phần | Các log không cùng khóa hoặc không cùng đường chính sách | Đối chiếu ID, index, thứ tự, quota và thời gian |
| Số log giảm đột ngột cùng một mốc | Quota cạn hoặc thay đổi cấu hình | Xem sự kiện và thời điểm thay đổi |
| Tắt exclusion nhưng log cũ chưa xuất hiện | Thay đổi không phải yêu cầu phục hồi lịch sử | Kiểm tra đường archive và khả năng tìm dữ liệu lịch sử |
| Metric vẫn tăng nhưng log dừng | Metric và index có đầu vào hoặc chính sách khác | Đối chiếu thời điểm quota và filter của hai nguồn |

Tắt một filter ảnh hưởng cách xử lý log mới. Nó không tự dựng lại những log đã bị loại khỏi index trong quá khứ.

Để điều tra lịch sử, trước hết xác định dữ liệu có thực sự được lưu ở archive hay nơi khác không. Một chính sách “có thể archive” khác với bằng chứng đã ghi archive thành công.

## 14. Dùng sampling như chính sách có người sở hữu

Một thay đổi loại 90% log có thể hợp lý với dữ liệu lặp lại nhưng ảnh hưởng đáng kể tới đội đang dựa vào số đếm hoặc bằng chứng sự cố.

Mỗi nhóm chính sách nên có:

| Thông tin | Ví dụ cần ghi |
|---|---|
| Chủ sở hữu | Nhóm vận hành dịch vụ |
| Mục tiêu | Giảm log health check, giữ ngữ cảnh điều tra |
| Phạm vi | Môi trường, service, loại sự kiện |
| Ngoại lệ | Sự kiện cần giữ nguyên |
| Thứ tự | Index và exclusion có ưu tiên thế nào |
| Tỷ lệ và khóa | Loại bao nhiêu, theo log hay thực thể |
| Quota | Lượng, chu kỳ reset, mức cảnh báo |
| Phụ thuộc | Dashboard, log monitor, quy trình điều tra |
| Kiểm chứng | Số liệu và kết quả thử trước khi mở rộng |
| Thời điểm xem lại | Sau đợt thay đổi hoặc một khoảng vận hành |

Trong sự cố, có thể cần tăng lượng dữ liệu được giữ tạm thời. Trước khi làm, tính lại tốc độ dùng quota. Tắt exclusion cho một nguồn ồn có thể giữ nhiều bằng chứng hơn nhưng cũng làm quota cạn sớm hơn.

Ghi thời hạn của thay đổi tạm và người khôi phục. Nếu không có bước này, cấu hình tạm có thể trở thành chính sách dài hạn mà không ai chủ động lựa chọn.

### Bài tập A — sửa thứ tự

Index có:

```text
1. env:lab → loại 90%
2. status:debug → loại 100%
```

Yêu cầu là loại mọi debug trong lab, nhưng vẫn lấy mẫu 10% các log lab khác. Hãy viết lại thứ tự hoặc điều kiện để đạt mục tiêu.

Hướng trả lời: đặt quy tắc debug phù hợp lên trước quy tắc rộng, hoặc loại debug khỏi phạm vi của quy tắc đầu. Kiểm tra phạm vi môi trường của cả hai để không ảnh hưởng ngoài lab.

### Bài tập B — tính quota

Sau sampling, index nhận 80 log/giây. Quota còn 288.000 log.

```text
Thời gian còn ≈ 288.000 / 80 = 3.600 giây = 1 giờ
```

Nếu còn ba giờ tới reset, cần điều tra lưu lượng và lựa chọn xử lý trước khi tới giới hạn. Không đợi hình log giảm về 0 mới bắt đầu tìm nguyên nhân.

### Bài tập C — bảo vệ nhóm quan trọng

Một quy tắc giữ 100% log có cờ important nằm đầu exclusion của index thường. Có đủ để đảm bảo nhóm đó luôn được index cả ngày không?

Chưa đủ. Nó chỉ tránh việc bị exclusion loại; vẫn cần xét quota, định tuyến và độ đầy đủ của đường thu thập. Một index riêng với ngân sách được quản lý có thể phù hợp hơn nếu cần giới hạn ảnh hưởng của log ồn.

### Câu hỏi tự kiểm tra

1. Index filter, exclusion filter, quota và retention khác nhau ở quyết định nào?
2. Vì sao catch-all ở đầu danh sách có thể làm hỏng chiến lược tách index?
3. Exclude 90% khác giữ 90% thế nào?
4. Hai exclusion filter cùng khớp có được áp dụng liên tiếp không?
5. Khi nào nên sampling theo session hoặc request thay vì chỉ quan tâm từng bản ghi?
6. Log thiếu khóa sampling cần được kiểm tra riêng ra sao?
7. Vì sao quota có thể làm mất khả năng quan sát ở phần cuối ngày?
8. Cạn quota có tự chuyển log sang index tiếp theo không?
9. Tại sao tỷ lệ lỗi từ indexed logs có thể tăng sau khi chỉ sampling log thành công?
10. Cần bằng chứng nào trước khi nói log bị loại khỏi index vẫn có thể tìm ở archive?

Bạn đã nắm được chủ đề khi có thể lần theo một log qua các quyết định định tuyến, exclusion, sampling và quota; đồng thời giải thích được phần dữ liệu còn lại đủ hay chưa đủ cho mục tiêu theo dõi và điều tra của mình.