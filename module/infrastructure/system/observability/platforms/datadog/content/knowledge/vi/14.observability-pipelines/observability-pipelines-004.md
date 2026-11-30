# Phân tích, bổ sung trường, lọc và che dữ liệu tại Worker

Observability Pipelines Worker có thể xử lý logs trước khi gửi tới destination theo những sources, processors và outputs được phiên bản triển khai hỗ trợ. Một bản ghi có thể cần parse từ text, chuẩn hóa danh tính, thêm bối cảnh, loại nhiễu và che một số nội dung.

Những bước này liên quan trực tiếp với nhau. Filter cần trường do parser tạo. Lookup cần khóa đã chuẩn hóa. Rule che phải bao phủ các vị trí mà dữ liệu cần bảo vệ có thể xuất hiện, kể cả bản sao do bước trước tạo.

Bài học xây dựng một pipeline khái niệm bằng dữ liệu tổng hợp, sau đó kiểm chứng ý nghĩa của đầu ra. Các snippet mô tả hợp đồng và logic; không phải schema cấu hình Worker để nạp nguyên vẹn. Tên processor, cú pháp và lựa chọn phải được chuyển sang khả năng thực tế của bản triển khai.

## 1. Bốn nhóm thao tác

| Thao tác | Mục đích | Ví dụ |
| --- | --- | --- |
| Phân tích/parse | Biến nội dung thành cấu trúc và kiểu có thể xử lý | Lấy service code và duration từ JSON |
| Bổ sung/chuẩn hóa | Thêm bối cảnh hoặc đưa về hợp đồng chung | Service, env, owner team, đơn vị thời lượng |
| Lọc | Chọn bản ghi tiếp tục theo điều kiện | Bỏ health check thành công theo phạm vi đã định nghĩa |
| Che/bỏ trường | Giảm nội dung không cần chuyển tới đích | Thay token tổng hợp bằng placeholder |

Một processor chạy thành công về kỹ thuật chưa chứng minh dữ liệu đúng nghĩa. Parse một giá trị là string rồi dùng như số hoặc gán nhầm owner vẫn có thể làm cuộc điều tra sai.

## 2. Luồng xử lý có phụ thuộc

```mermaid
flowchart LR
    S[Source] --> P[Parse theo schema]
    P --> V[Kiểm tra trường và kiểu]
    V --> E[Bổ sung/chuẩn hóa ngữ cảnh]
    E --> F[Lọc có chủ đích]
    F --> M[Che hoặc bỏ nội dung theo chính sách]
    M --> O[Destination]
    P --> X[Nhánh lỗi được thiết kế]
    V --> X
```

Sơ đồ là một thiết kế minh họa, không phải thứ tự bắt buộc cho mọi nguồn. Một bước loại bản ghi rõ ràng không cần parse có thể được đặt sớm nếu đúng hợp đồng; một bước che có thể cần chạy trước chặng có nguy cơ tạo bản sao.

Điều phải biết là trạng thái dữ liệu tại mỗi bước và những ranh giới mà dữ liệu đã đi qua.

## 3. Hợp đồng đầu vào của ví dụ

Nguồn phát nội dung JSON tổng hợp:

```json
{
  "event_time": "2026-11-29T03:40:00.100Z",
  "message": "Synthetic checkout completed",
  "event_name": "checkout_completed",
  "outcome": "success",
  "app": {
    "service_code": "svc-checkout",
    "environment": "lab",
    "version": "lab-v1"
  },
  "request": {
    "id": "lab-demo-001",
    "duration_ms": 1200
  },
  "auth": {
    "token": "DEMO_ONLY_TOKEN"
  }
}
```

Giá trị token là fixture, không phải bí mật thật. Timestamp minh họa phải được thay bằng thời gian nguồn hợp lệ trong lượt thử thực tế.

### Nguồn giao string hay object?

Một connector có thể đã giải mã JSON thành cấu trúc, trong khi nguồn khác đưa toàn nội dung vào một field string. Chọn parser trên đúng lớp.

Không parse lại một object như text hoặc coi một chuỗi chứa JSON là đã có mọi thuộc tính nested. Kiểm tra dữ liệu mà source connector thực sự đưa cho Worker.

## 4. Bước 1: parse theo format được định nghĩa

Mục tiêu là có các field rõ:

```text
app.service_code
app.environment
app.version
request.duration_ms
request.id
event_name
outcome
auth.token
```

### 4.1. Kiểu dữ liệu phải đúng

`request.duration_ms` trong hợp đồng là số không âm theo đơn vị milliseconds. Chuỗi `"1200 ms"` cần xử lý khác một numeric 1200.

Nếu source đổi kiểu, không tự điền 0 hoặc ép mọi giá trị theo cách làm mất lỗi schema. Có thể cần parse/convert rõ hoặc đưa bản ghi sang hành vi lỗi đã thiết kế.

### 4.2. Parse không tự xác nhận nghĩa

Một JSON hợp lệ có thể thiếu service code, có môi trường sai hoặc duration âm. Parse chỉ chứng minh cấu trúc được đọc theo khả năng đó, không chứng minh hợp đồng đã đạt.

Tách kiểm tra hợp lệ khỏi thao tác đọc format giúp biết lỗi nằm ở đâu.

### 4.3. Envelope và dữ liệu ứng dụng

Cloud forwarder hoặc runtime có thể bọc nội dung trong một lớp khác. Cần giữ nguồn/timestamp đúng và chỉ parse nội dung ứng dụng ở lớp phù hợp.

Không làm mất metadata của envelope khi nó là bằng chứng duy nhất về tài nguyên phát log, cũng không gán metadata Worker thành nguồn ứng dụng.

## 5. Bước 2: xác định hành vi khi dữ liệu không hợp lệ

Một hợp đồng thử có thể yêu cầu:

```text
service_code có trong danh mục được quản lý
environment thuộc phạm vi lab của tuyến thử
duration_ms là numeric không âm khi sự kiện cần thời lượng
message và event_name có nghĩa theo schema
```

Những trường nào bắt buộc phải tùy loại sự kiện. Health check không nhất thiết có cùng field với checkout.

### 5.1. Không dùng một luật bắt buộc cho mọi nguồn

Một pipeline xử lý nhiều schema cần phân loại trước khi áp kiểm tra riêng. Nếu buộc mọi log phải có request ID, có thể loại mất sự kiện khởi động hoặc lỗi runtime không thuộc request.

### 5.2. Nhánh lỗi phải được thiết kế

Tùy khả năng hỗ trợ, có thể chọn nhánh/destination xử lý lỗi, giữ một dạng đã được phép hoặc loại có quan sát theo chính sách. Điều quan trọng là không mất âm thầm và không gửi raw data ngoài phạm vi được chấp nhận.

Một fallback “giữ nguyên mọi raw log” có thể bỏ qua bước che cần thiết nếu parser thất bại. Cần kiểm tra bản ghi lỗi cùng yêu cầu dữ liệu, không chỉ bản ghi parse thành công.

### 5.3. Phân biệt lỗi dữ liệu và lỗi runtime

- Dữ liệu sai schema cần được sửa nguồn hoặc xử lý theo nhánh lỗi.
- Processor/cấu hình không hỗ trợ cần sửa pipeline.
- Worker hết tài nguyên hoặc destination lỗi cần xử lý vận hành.

Một bộ đếm chung “errors” chưa đủ nếu không biết loại nào đang tăng.

## 6. Bước 3: bổ sung và chuẩn hóa trường

Giả sử một danh mục được quản lý ánh xạ:

```text
svc-checkout → service learning-checkout-api
svc-checkout → owner team learning
```

Có thể dùng mapping/lookup hoặc bước chỉnh trường được phiên bản hỗ trợ. Cần giữ nguồn chuẩn cho mỗi chiều.

### 6.1. Danh tính workload

Đầu ra mong muốn:

```text
service = learning-checkout-api
env = lab
version = lab-v1
owner_team = learning
```

Không gán service/env từ một header hoặc chuỗi tùy ý của người dùng nếu hợp đồng cần metadata triển khai đáng tin cậy. Một nguồn tự khai và một danh mục được quản lý có vai trò khác nhau.

Nếu cùng field được gán ở nhiều nơi, xác định quy tắc ưu tiên của processor và pipeline. Không giả định bước cuối luôn ghi đè mọi giá trị trước.

### 6.2. Chuyển đổi đơn vị

Nếu cần field seconds:

```text
request.duration_seconds = request.duration_ms / 1000
```

Với đầu vào 1200 ms, giá trị là 1,2 giây. Giữ tên nguồn/đích rõ giúp tránh một processor sau tiếp tục chia trường đã đổi đơn vị thêm lần nữa.

Không dùng cùng một tên field cho milliseconds ở nguồn này và seconds ở nguồn khác.

### 6.3. Thời gian sự kiện

Giữ `event_time` theo hợp đồng, hoặc chuẩn hóa bằng khả năng date được hỗ trợ khi cần. Giờ Worker xử lý không tự thay thế thời điểm sự kiện ứng dụng.

Một log đến muộn vẫn cần được đọc trong bối cảnh độ trễ, không làm timestamp mới chỉ để nó xuất hiện trong cửa sổ hiện tại.

### 6.4. Bổ sung có mục đích

Không thêm mọi metadata vào mọi log. Chọn các trường phục vụ lọc, điều tra, định tuyến hoặc quản lý theo mục đích rõ.

Một request ID hữu ích trong log không cần tự trở thành tag của mọi metric tạo downstream.

## 7. Bước 4: lọc bản ghi theo ý định

Một rule khái niệm:

```text
Nếu schema đã hợp lệ
và event_name là health_check_success
và outcome là success:
    loại khỏi nhánh gửi chính theo chính sách lab
Ngược lại:
    tiếp tục
```

Đây là logic mô tả, không phải cú pháp processor. Cần chuyển sang điều kiện được Worker hỗ trợ và kiểm chứng.

### 7.1. Lọc theo field đã có

Nếu điều kiện dựa trên `event_name` đã parse, đặt sau bước tạo field đó. Nếu filter chạy khi nội dung vẫn là một string raw, nó có thể không có cùng semantics.

### 7.2. Giữ lỗi khác với nhiễu thông thường

Không loại mọi message có chữ health nếu health check thất bại là bằng chứng cần thiết. Chọn điều kiện cụ thể và có fixture cho cả success/error.

### 7.3. Hiểu vị trí mất dữ liệu

Một log bị loại ở Worker trước destination không đóng góp vào xử lý phía sau của nhánh đó, bao gồm metric từ logs hoặc archive phía sau nếu không có đường riêng được thiết kế.

Không gọi việc giảm indexing ở Datadog là tương đương với filter tại Worker. Chúng tác động ở những ranh giới khác nhau.

## 8. Bước 5: che hoặc bỏ nội dung

Với fixture, có thể thay:

```text
auth.token = DEMO_ONLY_TOKEN
```

bằng:

```text
auth.token = [REDACTED]
```

Nếu trường hoàn toàn không cần ở đích, loại trường hoặc object theo cơ chế được hỗ trợ có thể là một thiết kế khác. Chọn theo nhu cầu, giữ cấu trúc đầu ra hợp lệ.

### 8.1. Dùng đúng loại processor

Worker có các khả năng chỉnh/che/scan dữ liệu theo phiên bản và cấu hình. Không đưa nguyên `log_processing_rules` của Agent hoặc JSON processor của Log Management vào Worker rồi giả định dùng cùng schema.

Tên giống nhau về mục đích không có nghĩa cùng tùy chọn hoặc cùng regex engine. Thử bằng công cụ và runtime thực tế.

### 8.2. Che field chưa chắc che mọi bản sao

Giá trị fixture có thể còn ở:

- Message đã nội suy nội dung.
- Field raw chứa bản sao toàn payload.
- Một thuộc tính do processor trước tạo.
- Nhánh lỗi không parse được.
- Một destination tách ra trước bước che.

Kiểm tra toàn output và từng nhánh liên quan. Không giữ raw payload ở đầu ra chỉ để dễ debug nếu nó làm mất mục tiêu che dữ liệu.

### 8.3. Không hứa xóa bản gốc ở mọi nơi

Rule Worker tác động ở chặng xử lý tương ứng. File/stdout/cloud source trước đó có thể đã giữ nội dung gốc; buffer hoặc cơ chế chẩn đoán cũng cần được xem theo cấu hình thực tế.

Giảm dữ liệu không cần thiết từ ứng dụng vẫn là một phần quan trọng. Che ở Worker không tự sửa mọi bản sao đã tồn tại trước nó.

### 8.4. Fixture phải là dữ liệu tổng hợp

Không cần dùng khóa thật để kiểm tra khả năng che. Các chuỗi có nhãn `DEMO_ONLY_...` đủ giúp so đầu vào/đầu ra mà không đưa bí mật vào công cụ preview hoặc báo cáo.

## 9. Một đầu ra mong muốn

Sau parse, chuẩn hóa và che, bản ghi checkout ví dụ có thể là:

```json
{
  "event_time": "2026-11-29T03:40:00.100Z",
  "service": "learning-checkout-api",
  "env": "lab",
  "version": "lab-v1",
  "owner_team": "learning",
  "event_name": "checkout_completed",
  "outcome": "success",
  "request": {
    "id": "lab-demo-001",
    "duration_ms": 1200,
    "duration_seconds": 1.2
  },
  "auth": {
    "token": "[REDACTED]"
  },
  "message": "Synthetic checkout completed"
}
```

Đây là hợp đồng nội dung, không phải cam kết mọi destination nhận nguyên JSON này với cùng field semantics. Output connector cần serialize/map theo schema đích được hỗ trợ.

Nếu Datadog pipeline phía sau tiếp tục chuẩn hóa, xác định phần nào là trách nhiệm Worker và phần nào ở phía nhận. Tránh chia đơn vị, đổi service hoặc che theo hai logic mâu thuẫn.

## 10. Thứ tự và phân nhánh có thể tạo kết quả khác

### Parse sau filter

Field cần lọc chưa tồn tại, làm tập bản ghi khác ý định.

### Lookup trước chuẩn hóa khóa

Case hoặc khoảng trắng sai có thể làm không khớp dù bảng có giá trị tương ứng.

### Sao chép raw trước che nhưng không xử lý bản sao

Field chính được che nhưng payload gốc vẫn đi tới destination.

### Tách destination trước che

Một nhánh có thể nhận dữ liệu chưa được xử lý như nhánh khác. Mỗi nhánh phải có hợp đồng dữ liệu riêng được kiểm chứng.

### Chuyển đơn vị lặp

Một field được đổi hai lần làm số liệu sai dù mọi processor không báo lỗi kỹ thuật.

Hãy vẽ trạng thái trước/sau và các nhánh, không chỉ đọc danh sách tên processors.

## 11. Ma trận fixture cho pipeline

Có thể dùng sáu trường hợp:

| Mẫu | Nội dung | Kỳ vọng theo thiết kế thử |
| --- | --- | --- |
| A | Checkout success hợp lệ, có token fixture | Giữ, bổ sung đúng, che token |
| B | Payment timeout hợp lệ | Giữ lỗi và ngữ cảnh, che field tương ứng |
| C | Health check success theo rule | Loại có chủ đích ở nhánh chính |
| D | Health check failed | Giữ để điều tra |
| E | JSON không hợp lệ | Hành vi lỗi đã thiết kế, không raw fallback ngoài ý định |
| F | Thiếu service code bắt buộc của schema này | Hành vi thiếu ngữ cảnh rõ, không gán một service thật tùy ý |

Nếu thiết kế thử chọn A/B/D vào output chính, C bị lọc và E/F đi xử lý lỗi, sau khi hoàn tất không còn hàng đợi, có thể đối chiếu sáu đầu vào theo các nhóm logic đó.

Không áp một phương trình count đơn giản cho pipeline có fan-out, tách một bản ghi thành nhiều bản ghi hoặc nhiều lần retry. Cần chọn đơn vị bản ghi logic và từng nhánh, không chỉ đếm số lần gửi mạng.

### Test thêm biến thể che dữ liệu

Tạo fixture có cùng token giả ở message hoặc raw copy để phát hiện khoảng chưa được bao phủ. Test này quan trọng hơn chỉ kiểm tra một field đẹp đã biết chắc rule khớp.

## 12. Kiểm chứng từ cấu hình đến destination

1. Xác định cấu hình/pipeline chuẩn và phiên bản Worker.
2. Thử fixture bằng khả năng preview/test được hỗ trợ nếu có.
3. Triển khai ở phạm vi lab nhỏ.
4. Xác nhận Worker đã nạp đúng cấu hình.
5. Gửi fixture qua source connector thật.
6. Đọc trạng thái source/processor/output theo telemetry có sẵn.
7. Tìm bản ghi mới tại destination, kiểm tra toàn nội dung cùng metadata.
8. Đối chiếu bản ghi được giữ, bị loại và lỗi theo hợp đồng.
9. Thử phục hồi nguồn/đích trong phạm vi được phép nếu cần chứng minh hành vi đó.
10. Ghi kết quả cùng giới hạn chưa xác nhận.

Preview đúng chỉ kiểm tra một phần. Một Worker chạy thật còn phụ thuộc mạng, quyền, bí mật, nguồn và cách output đích diễn giải dữ liệu.

## 13. Quan sát chính pipeline

Các tín hiệu cần theo dõi theo khả năng triển khai:

| Khu vực | Câu hỏi |
| --- | --- |
| Source | Có bản ghi vào và có lỗi tiếp nhận không? |
| Parse/validate | Schema nào lỗi, thay đổi có làm lỗi tăng không? |
| Enrichment | Field thiếu hoặc lookup không khớp ra sao? |
| Filter | Lượng loại có phù hợp với loại sự kiện không? |
| Mask | Có fixture chứng minh đầu ra và kiểm tra schema mới không? |
| Buffer | Dữ liệu chờ, độ trễ và dữ liệu bị bỏ có tăng không? |
| Output | Destination nào lỗi/retry hoặc xử lý chậm? |

CPU thấp không chứng minh pipeline khỏe nếu không có nguồn vào. Tốc độ output thấp cũng có thể là filter chủ đích hoặc lỗi; cần dữ liệu theo chặng để phân biệt.

Đầu ra masking cần được kiểm tra bằng fixture và quy trình, không chỉ một bộ đếm “processor chạy”.

## 14. Hiệu năng và mức sử dụng

Parse, regex/scan, lookup và sao chép field đều có công việc xử lý. Payload lớn hoặc nhiều bản ghi có thể tăng CPU/RAM và làm nguồn/đích gặp backpressure.

Thiết kế có thể:

- Chọn schema và phạm vi processor rõ.
- Loại các bản ghi đã xác định không cần ở vị trí phù hợp.
- Tránh parse hoặc chuyển đổi cùng dữ liệu nhiều lần.
- Không giữ raw copy ngoài mục đích.
- Kiểm tra giới hạn kích thước và buffer theo hỗ trợ.
- Đo bằng traffic đại diện trước khi mở rộng.

Giảm số bản ghi gửi không tự giảm mọi sử dụng trước Worker, và che nội dung không tự giảm số log. Đọc khối lượng cùng kiểu công việc ở từng chặng.

## 15. Quản lý thay đổi

Mỗi thay đổi nên có:

```text
Mục đích và nguồn áp dụng
Trạng thái đầu vào/đầu ra mong muốn
Fixture cả thành công, lỗi và không khớp
Phạm vi Worker/cấu hình cần cập nhật
Đối tượng downstream bị ảnh hưởng
Bằng chứng sau triển khai
Cách phục hồi cấu hình đã kiểm chứng
```

Khi rollback, giữ yêu cầu xử lý dữ liệu của tuyến. Không bỏ bước che hoặc gửi raw ngoài ý định chỉ để làm lỗi parse tạm thời biến mất.

Thay rule không tự viết lại dữ liệu đã đi qua destination. Ghi thời điểm hiệu lực để người điều tra hiểu dữ liệu trước/sau có thể khác.

## 16. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| Dùng sai lớp parse | Không có field hoặc hỏng nội dung | Kiểm tra output source connector |
| JSON hợp lệ được coi là đúng schema | Metadata/đơn vị sai vẫn đi qua | Validate theo loại sự kiện |
| Filter dùng field chưa tạo | Bỏ sót hoặc giữ ngoài ý định | Sắp đúng phụ thuộc |
| Gán owner/service từ nguồn không kiểm soát | Ngữ cảnh sai | Nguồn chuẩn và quy tắc ưu tiên rõ |
| Chia đơn vị hai lần | Số liệu lệch hệ số | Trường nguồn/đích cùng một chủ xử lý |
| Che một field nhưng giữ raw copy | Nội dung vẫn được gửi | Kiểm tra toàn record và mọi nhánh |
| Parse fail gửi raw mặc định | Bỏ qua chính sách dữ liệu | Nhánh lỗi có hợp đồng |
| Chỉ kiểm tra output tồn tại | Không thấy nội dung sai hoặc dữ liệu bị loại | Ma trận fixture và bằng chứng theo chặng |
| Tăng buffer để chữa lỗi ngữ nghĩa | Dữ liệu vẫn sai và dùng thêm tài nguyên | Phân loại lỗi trước khi thay công suất |

## 17. Bài thực hành xử lý tại Worker

Trong môi trường hoặc công cụ thử được phép:

1. Định nghĩa một schema JSON tổng hợp và field bắt buộc theo sự kiện.
2. Chọn sources/processors/destination thực sự được bản triển khai hỗ trợ.
3. Parse và kiểm tra kiểu ở đúng lớp dữ liệu.
4. Bổ sung service/env/owner theo nguồn chuẩn.
5. Thiết kế một rule lọc có cả trường hợp giữ và loại.
6. Che hoặc bỏ một field fixture, kiểm tra cả bản sao trong message/raw.
7. Xác định hành vi parse fail/thiếu field, không dùng raw fallback tùy ý.
8. Chạy ma trận fixture rồi kiểm chứng qua Worker thật.
9. Đối chiếu nội dung destination cùng telemetry source/processor/output.
10. Ghi chủ sở hữu, giới hạn, ảnh hưởng downstream và cách phục hồi.

Bài học hoàn tất khi người học giải thích được trạng thái của một bản ghi qua từng bước và chứng minh đầu ra đúng hợp đồng. Parse, enrichment, filter và masking tại Observability Pipelines Worker tạo giá trị khi cùng có phạm vi, thứ tự và hành vi lỗi rõ, giúp logs đến Datadog hoặc destination khác với đủ ngữ cảnh và nội dung được kiểm soát.