# Chọn xử lý trong request, sau response hoặc worker độc lập theo độ bền công việc và tiêu chí hoàn thành

> **Trọng tâm bài học:** Chọn nơi xử lý theo kết quả người gọi cần, mức độ chấp nhận mất việc và bằng chứng hoàn thành. **Nguyên tắc cốt lõi:** Trả response sớm hay tách worker không tự tạo độ bền; phải xác định mốc lưu ý định, phục hồi và chống hiệu ứng trùng.

## Mục tiêu học tập

- Phân biệt xử lý trong request, sau response và worker độc lập theo vòng đời và phạm vi lỗi.
- Lựa chọn vị trí thực thi từ yêu cầu kết quả, giới hạn tài nguyên và mức chấp nhận mất việc.
- Thiết kế hợp đồng tiếp nhận, trạng thái cuối và tiêu chí hoàn thành có thể kiểm chứng.
- Phân tích cửa sổ lỗi giữa commit, phát việc và xác nhận để đề xuất phục hồi cùng khóa chống trùng phù hợp.

Một ứng dụng Python có thể tạo báo cáo ngay trong request, trả response rồi tiếp tục xử lý trong tiến trình web, hoặc giao việc cho một worker độc lập. Ba cách này không chỉ khác nhau ở tốc độ trả lời. Chúng khác nhau ở **điều gì đã được bảo đảm tại thời điểm trả lời**, công việc còn hay mất khi tiến trình dừng, và ai chịu trách nhiệm đưa công việc đến trạng thái kết thúc.

Trong chương **Tích hợp tác vụ nền**, bài này tập trung vào quyết định đặt công việc ở đâu. Các chi tiết chọn thư viện hàng đợi, cấu hình broker hay triển khai scheduler không phải điểm xuất phát. Trước hết, cần định nghĩa “hoàn thành”, nhận diện các cửa sổ lỗi, rồi mới chọn cơ chế phù hợp với ứng dụng dòng lệnh, API hoặc dịch vụ WSGI/ASGI của mình.

## 1. Bắt đầu từ lời hứa với người gọi

Giả sử một ứng dụng quản lý bán hàng có chức năng tạo báo cáo tổng hợp. Người dùng yêu cầu báo cáo, chờ tệp xuất hiện, rồi tải xuống. Có ít nhất ba mốc khác nhau:

1. **Yêu cầu hợp lệ:** dữ liệu đầu vào và quyền truy cập đã được kiểm tra.
2. **Đã tiếp nhận bền vững:** hệ thống đã lưu công việc cùng ý định xử lý, đủ để tiếp tục sau khi tiến trình tiếp nhận dừng.
3. **Đã hoàn thành:** báo cáo đã được tạo, lưu ở vị trí dự kiến và sẵn sàng cho người dùng có quyền truy cập.

Không được dùng một từ “thành công” cho cả ba mà không giải thích. Nếu endpoint trả kết quả báo cáo trực tiếp, thành công thường phải tương ứng với mốc 3. Nếu endpoint trả mã công việc để theo dõi, nó có thể chỉ cam kết mốc 2. Một callback được đăng ký trong bộ nhớ của web process mới là một ý định tạm thời, chưa đáp ứng mốc 2.

Có thể viết hợp đồng nghiệp vụ trước khi viết code:

> Khi API trả trạng thái đã tiếp nhận, yêu cầu tạo báo cáo đã được lưu. Người gọi có thể dùng mã công việc để tra cứu đến khi nhận được kết quả hoặc lý do thất bại. Việc trả response không có nghĩa là tệp báo cáo đã tồn tại.

Nếu báo cáo còn có bước gửi thông báo, cần tách các mốc: “báo cáo sẵn sàng”, “đã yêu cầu gửi thông báo” và “thông báo đã được chuyển tới đích” không tự động đồng nghĩa. Với dịch vụ bên ngoài, biên nhận tiếp nhận của nhà cung cấp cũng không chứng minh người nhận đã đọc thông báo.

### Ba vị trí thực thi

| Phương án | Thời điểm thường trả lời người gọi | Nơi giữ công việc đang chờ | Điều không tự được bảo đảm |
|---|---|---|---|
| Trong request | Sau khi xử lý xong phần việc mà response cam kết | Call stack, bộ nhớ và tài nguyên của request; có thể kèm dữ liệu đã commit | Người gọi nhận được response; tự phục hồi công việc bị ngắt giữa chừng |
| Sau response trong web process | Trước khi phần việc phụ hoàn tất | Bộ nhớ, thread, event loop hoặc cơ chế callback của tiến trình web | Công việc còn tồn tại sau restart, tự thử lại, hay có worker dự phòng tiếp quản |
| Worker độc lập | Sau khi đã tiếp nhận công việc theo hợp đồng | Kho công việc hoặc hàng đợi; sau đó là worker riêng | Độ bền nếu chỉ dùng hàng đợi trong RAM; không trùng lặp; thành công cuối cùng |

“Tác vụ nền” chỉ mô tả quan hệ với người gọi, không phải một mức bảo đảm độ bền. Một coroutine chạy trong web process và một công việc được lưu để worker nhận sau đều có thể được gọi là tác vụ nền, nhưng hành vi khi có lỗi rất khác nhau.

## 2. Phân biệt nhanh, bất đồng bộ, độc lập và bền vững

Bốn thuộc tính này cần được xem xét riêng:

- **Nhanh:** phần việc mất ít thời gian theo ngân sách độ trễ đã đặt ra.
- **Bất đồng bộ:** cách chờ hoặc phối hợp công việc không buộc luồng hiện tại chặn ở mọi thời điểm. Nó không có nghĩa là công việc sẽ tiếp tục khi tiến trình chết.
- **Độc lập:** phần việc có vòng đời, giới hạn tài nguyên hoặc tiến trình triển khai riêng với tiến trình tiếp nhận.
- **Bền vững:** sau các loại lỗi đã nêu trong hợp đồng, hệ thống vẫn có đủ dữ liệu để tìm lại và tiếp tục hoặc kết thúc công việc một cách có kiểm soát.

Ví dụ, `await` một thao tác I/O trong handler vẫn là xử lý **trong request** nếu handler phải chờ kết quả trước khi trả response. Ngược lại, tạo một tác vụ bằng `asyncio.create_task()` có thể giúp handler trả sớm nhưng không tạo bản ghi công việc bền vững. Tách code sang một hàm hay đặt tên hàm là `background_job` cũng không thay đổi ranh giới lỗi.

Ngay cả worker riêng cũng không đủ: nếu ý định chỉ nằm trong hàng đợi RAM của tiến trình gửi, nó vẫn có thể biến mất trước khi worker nhận được. Cần hỏi rõ dữ liệu được ghi ở đâu, thời điểm nào được coi là ghi thành công, có cơ chế phục hồi nào và lỗi nào nằm ngoài phạm vi bảo đảm.

### “Không được mất việc” phải gắn với một phạm vi lỗi

Một thiết kế có thể chịu được web process restart nhưng chưa chịu được mất toàn bộ máy chủ. Lưu công việc vào cơ sở dữ liệu không mặc nhiên bảo đảm không mất dữ liệu dưới mọi tình huống. Độ bền còn phụ thuộc cấu hình lưu trữ, sao lưu, phục hồi và cách hệ thống xác nhận ghi.

Với ứng dụng thông thường, nên nêu tối thiểu:

- Công việc đã được chấp nhận có sống sót qua restart web process không?
- Worker dừng giữa chừng có khiến công việc được nhận lại không?
- Có thể tìm ra việc bị kẹt và việc đã hết số lần thử không?
- Sau một lần thử lại, có thể phát sinh hiệu ứng nghiệp vụ trùng không?
- Khi hạ tầng lưu trữ không sẵn sàng, endpoint từ chối tiếp nhận hay vẫn hứa thành công?

Không thể làm cho độ bền mạnh hơn chỉ bằng cách đổi mã HTTP từ `200` sang `202`.

## 3. Chọn phương án bằng một chuỗi câu hỏi

Có thể dùng trình tự sau trước khi bàn đến công cụ:

```mermaid
flowchart TD
    A{"Người gọi cần kết quả trong response?"} -->|Có| B{"Đủ ngân sách độ trễ và tài nguyên?"}
    B -->|Có| C["Xử lý trong request"]
    B -->|Không| D["Đổi hợp đồng sang nhận việc và tra cứu hoặc thu hẹp yêu cầu"]
    A -->|Không| E{"Chấp nhận việc không chạy?"}
    E -->|Có| F{"Việc nhỏ và có giới hạn?"}
    F -->|Có| G["Cân nhắc xử lý sau response"]
    F -->|Không| H["Cách ly tài nguyên và giới hạn tiếp nhận"]
    E -->|Không| I["Lưu ý định bền vững và giao worker có phục hồi"]
```

Sau đó kiểm tra thêm thời gian chạy, mức tiêu thụ CPU/RAM, số lượng đồng thời, độ độc lập khi triển khai, và yêu cầu quan sát trạng thái. Công việc rất ngắn vẫn có thể cần worker bền vững nếu không được phép mất. Công việc dài nhưng có thể bỏ không nhất thiết cần broker, song vẫn phải cách ly hoặc giới hạn tài nguyên để không làm nghẽn máy chủ web.

Không có một ngưỡng như “trên một giây thì đưa vào nền” đúng cho mọi hệ thống. Ngân sách phải xuất phát từ trải nghiệm mong muốn, giới hạn hạ tầng và đo đạc. Nếu dùng số liệu thời gian để quyết định, xem cả độ trễ đuôi khi hệ thống bận, không chỉ thời gian trung bình lúc thử trên máy cá nhân.

### Các ví dụ lựa chọn

| Tình huống | Lựa chọn khởi đầu | Chi tiết quyết định |
|---|---|---|
| Kiểm tra quyền và tính tổng từ dữ liệu nhỏ để trả response | Trong request | Response không đúng nếu chưa có kết quả |
| Xóa một mục cache cục bộ có thể tự hết hạn, được phép bỏ qua | Sau response hoặc ngay trong request nếu rất rẻ | Mất bước dọn này không làm mất dữ liệu chuẩn; phải giới hạn tài nguyên |
| Tạo tệp xuất lớn và người dùng có thể tải sau | Worker với bản ghi công việc bền vững | Cần trạng thái, kết quả và phục hồi qua restart |
| Ghi audit phục vụ đối soát bắt buộc | Ghi bền vững trong giao dịch phù hợp; có thể xử lý tiếp bằng worker | Không được đặt duy nhất trong callback dễ mất sau response |
| Đăng ký gửi thông báo xác nhận một nghiệp vụ quan trọng | Lưu ý định cùng thay đổi nghiệp vụ, worker xử lý sau | Phản hồi nhanh nhưng không được bỏ quên ý định gửi |
| Lệnh CLI xử lý một tệp nhỏ rồi thoát | Xử lý trực tiếp, trả mã thoát sau khi xong | Người dùng trông đợi tiến trình kết thúc khi đã có kết quả |

Nếu một đơn hàng đã commit trước khi gửi thông báo, sự cố gửi thông báo không nên bị mô tả đơn giản là “đơn hàng thất bại”. Hợp đồng cần thể hiện đơn hàng đã được tạo, còn thông báo là công việc có trạng thái riêng.

## 4. Xử lý trong request: đơn giản khi đúng phạm vi

Đây thường là lựa chọn tốt khi người gọi thực sự cần kết quả ngay và khối lượng công việc có giới hạn. Mô hình điều khiển dễ đọc: kiểm tra đầu vào, thực hiện thay đổi, commit khi thích hợp, rồi tạo response.

Ưu điểm chính là không phải xây dựng thêm giao thức theo dõi công việc chỉ để làm một thao tác ngắn. Nhưng vòng đời request chịu nhiều giới hạn: timeout của client, proxy, máy chủ ứng dụng và các dịch vụ phụ thuộc. Những giới hạn này có thể khác nhau.

### Timeout không chứng minh “chưa làm gì”

Một chuỗi có thể xảy ra:

1. Ứng dụng commit thay đổi thành công.
2. Kết nối bị ngắt trước khi response tới client.
3. Client thấy timeout và gửi lại cùng yêu cầu.

Nếu endpoint tạo mới tài nguyên ở mỗi lần gọi mà không chống trùng, client có thể tạo hai tài nguyên. Vấn đề này có ngay cả khi không dùng hàng đợi. Vì vậy, request tạo hiệu ứng quan trọng có thể cần khóa chống trùng từ phía người gọi, ràng buộc duy nhất trong cơ sở dữ liệu, hoặc một cách tra cứu kết quả cũ.

Cũng không nên giả định client đóng kết nối sẽ tự động rollback mọi thay đổi. Hành vi hủy phụ thuộc máy chủ, framework và điểm đang thực thi; hiệu ứng đã commit hay dịch vụ bên ngoài đã tiếp nhận không thể được “thu hồi” bằng việc hủy coroutine.

### Giữ request ngắn mà không làm sai hợp đồng

- Hạn chế kích thước đầu vào và số lượng bản ghi có thể xử lý trong một lần.
- Đặt timeout cho từng phụ thuộc trong ngân sách tổng, thay vì để một thao tác chờ vô hạn.
- Không giữ giao dịch cơ sở dữ liệu dài chỉ để chờ tác vụ chậm bên ngoài.
- Không chạy tính toán CPU nặng trực tiếp trên event loop của máy chủ ASGI.
- Khi chuyển sang mô hình nhận việc, thay đổi cả giao diện và thông báo cho người dùng; không chỉ di chuyển vài dòng code ra sau response.

Một hàm `async def` không tự biến tính toán CPU thành công việc không chặn. Chuyển I/O chặn sang thread có thể tránh chặn event loop trong một số thiết kế, nhưng thread vẫn thuộc tiến trình hiện tại, vẫn tiêu thụ tài nguyên và không cung cấp độ bền công việc.

## 5. Xử lý sau response: chỉ dùng khi chấp nhận mất việc

Ở mô hình này, ứng dụng trả response rồi chạy phần việc phụ trong cùng web process. Tùy framework và máy chủ, phần việc có thể được thực thi bằng callback, thread hoặc coroutine. Mốc thực thi cụ thể cần được kiểm tra trong tài liệu của bộ công cụ đang dùng. Không suy từ tên “background” rằng công việc đã được lưu vào một hàng đợi độc lập.

Phương án này phù hợp hơn với các việc:

- Nhỏ, ngắn, có giới hạn và không quyết định tính đúng đắn của nghiệp vụ.
- Nếu mất thì có thể bỏ qua, hoặc có cơ chế khác tự sửa được hậu quả.
- Không cần người dùng theo dõi trạng thái đến khi hoàn thành.
- Không đòi hỏi tự động thử lại sau khi tiến trình bị dừng đột ngột.

Ví dụ hợp lý là dọn một bản cache cục bộ có thời hạn tồn tại. Ngược lại, ghi dữ liệu nghiệp vụ duy nhất, ghi audit bắt buộc, hay gửi thông báo không được phép bỏ quên không phù hợp nếu chỉ dựa vào cơ chế này.

### Ba bẫy thường gặp

**Bẫy 1: Response đã trả nên lỗi không còn quan trọng.** Lỗi vẫn quan trọng, chỉ là không thể sửa response đã gửi. Cần ghi nhận lỗi và giới hạn phạm vi ảnh hưởng. Nếu nghiệp vụ phải biết lỗi để khắc phục, một cơ chế không có trạng thái bền vững thường không đủ.

**Bẫy 2: Giữ đối tượng request để dùng tiếp.** Kết nối, session cơ sở dữ liệu, tệp tạm hoặc context gắn với request có thể đã được giải phóng. Hãy truyền dữ liệu nhỏ cần thiết hoặc định danh, rồi tạo tài nguyên với vòng đời riêng nếu cơ chế cho phép. Không truyền nguyên session hoặc connection sang một ngữ cảnh thực thi khác.

**Bẫy 3: Tạo không giới hạn tác vụ trong bộ nhớ.** Response có thể nhanh trong lúc backlog âm thầm tăng, RAM cạn và máy chủ ngừng phục vụ. Vẫn cần giới hạn đồng thời, thời gian chạy và chính sách từ chối hoặc bỏ qua phù hợp. Một hàng đợi hữu hạn trong RAM giúp chặn tăng trưởng vô hạn, nhưng không biến nó thành kho công việc bền vững.

Khi chạy dưới WSGI hoặc ASGI, không tự dựng vòng lặp nền sống mãi bên trong mỗi handler. Cơ chế quản lý vòng đời và shutdown phải phù hợp máy chủ. Tuy vậy, dù shutdown có chờ các callback hoàn tất, nó cũng chỉ giúp trong lần dừng có kiểm soát; mất điện hoặc bị kết thúc cưỡng bức vẫn có thể làm mất việc.

## 6. Worker độc lập: tách vòng đời và nhận trách nhiệm phục hồi

Worker là tiến trình hoặc dịch vụ chuyên nhận và xử lý công việc ngoài đường đi trực tiếp của request. Nó có thể đọc một hàng đợi, hoặc nhận việc từ một bảng công việc được thiết kế phù hợp. Không bắt buộc phải có broker riêng cho mọi ứng dụng.

Một kiến trúc tối thiểu về mặt trách nhiệm:

```text
Client ── yêu cầu ──> API ── lưu công việc/ý định ──> Kho bền vững
   ^                   |
   |                   └── trả mã công việc sau khi tiếp nhận thành công
   |
   └── tra cứu trạng thái <── Kho trạng thái <── Worker
                                                   |
                                                   └── lưu kết quả hoặc lỗi cuối
```

Mô hình thực tế có thể thêm broker giữa API và worker, hoặc dùng một bộ chuyển tiếp đọc ý định từ cơ sở dữ liệu rồi phát vào broker. Dù dùng mô hình nào, cần phân công rõ:

- **Producer:** kiểm tra yêu cầu, tạo định danh và lưu hoặc gửi công việc theo hợp đồng.
- **Kho chờ/hàng đợi:** giữ công việc cho đến lúc có nơi nhận phù hợp.
- **Worker:** giành quyền xử lý, thực thi, cập nhật trạng thái và xác nhận theo quy tắc.
- **Kho trạng thái/kết quả:** cung cấp bằng chứng có thể tra cứu, thay vì bắt người dùng suy đoán từ log.
- **Cơ chế phục hồi:** tìm việc quá hạn, xử lý retry, giới hạn số lần thử và đưa việc lỗi cuối ra khỏi vòng lặp.

Một tiến trình riêng có thể giúp cách ly CPU/RAM và cho phép triển khai hoặc tăng số worker riêng. Nó đồng thời tạo ra chi phí vận hành: thêm cấu hình, khả năng tương thích phiên bản, theo dõi backlog và xử lý lỗi phân tán. Với tác vụ nhỏ cần ngay trong response, thêm worker có thể làm hệ thống phức tạp hơn mà không cải thiện trải nghiệm.

### Những thông tin nên đi theo công việc

Một bản ghi minh họa, không phải schema bắt buộc:

```json
{
  "job_id": "report-demo-001",
  "kind": "build_sales_report",
  "payload_version": 1,
  "report_request_id": "request-demo-001",
  "state": "ACCEPTED",
  "attempts": 0,
  "max_attempts": 3
}
```

Payload nên chứa định danh và dữ liệu tối thiểu có thể tuần tự hóa, không chứa đối tượng ORM đang mở, kết nối hay token lấy từ request một cách tùy tiện. `payload_version` giúp worker nhận diện định dạng khi API và worker được phát hành ở các thời điểm khác nhau. Các dữ kiện cần tái lập báo cáo cũng phải rõ: đọc dữ liệu hiện tại khi chạy, hay đọc theo một ảnh chụp hoặc mốc dữ liệu đã ghi nhận lúc tiếp nhận?

Với dữ liệu nhạy cảm, hạn chế nội dung đi qua hàng đợi và log. Endpoint đọc trạng thái hoặc tải kết quả phải kiểm tra quyền sở hữu; biết `job_id` không tự tạo quyền truy cập.

## 7. Trả lời “đã nhận” nhưng không giả vờ “đã xong”

Đối với API nhận công việc, `202 Accepted` phù hợp để diễn đạt rằng yêu cầu đã được chấp nhận nhưng việc xử lý chưa hoàn tất. Nó không phải bảo đảm ở cấp HTTP rằng công việc chắc chắn sẽ thành công. Cần thiết kế thêm đường tra cứu, thời hạn lưu kết quả và trạng thái thất bại.

Ví dụ response theo hợp đồng của ứng dụng minh họa:

```http
HTTP/1.1 202 Accepted
Location: /jobs/report-demo-001
Content-Type: application/json

{
  "job_id": "report-demo-001",
  "state": "ACCEPTED",
  "status_url": "/jobs/report-demo-001"
}
```

Chỉ trả response này sau khi **cam kết tiếp nhận của ứng dụng đã được đáp ứng**. Nếu cam kết là lưu công việc bền vững thì phải đợi giao dịch tương ứng commit. Nếu cơ sở dữ liệu không ghi được, không trả `202` rồi hy vọng callback trong RAM sẽ giải quyết sau.

Một mô hình trạng thái có thể là:

```text
ACCEPTED → QUEUED → RUNNING → SUCCEEDED
                        └→ RETRY_WAIT → QUEUED
                        └→ FAILED
```

Ở đây, `ACCEPTED` nghĩa là ý định đã được lưu, còn `QUEUED` nghĩa là đã sẵn sàng được nhận theo cơ chế hàng đợi đã chọn. Một hệ thống không tách hai mốc này có thể dùng ít trạng thái hơn. Không thêm trạng thái chỉ để trông đầy đủ; mỗi trạng thái phải có ý nghĩa quan sát và quy tắc chuyển tiếp rõ ràng.

- `RUNNING` cho biết một lần thử đang giữ quyền xử lý, không phải một lời hứa rằng worker vẫn còn sống mãi.
- `RETRY_WAIT` cần có lịch thử lại và giới hạn; không được thành một trạng thái chờ vô thời hạn không ai theo dõi.
- `SUCCEEDED` chỉ được ghi khi tiêu chí hoàn thành thật sự đạt, ví dụ kết quả đã được lưu và có thể tải theo quyền truy cập.
- `FAILED` là thất bại cuối theo chính sách của công việc, không phải mọi lỗi tạm thời trong một lần thử.

Nếu có hủy việc, phân biệt “đã nhận yêu cầu hủy” và “đã hủy”. Worker có thể đã đi qua một hiệu ứng không thể thu hồi khi yêu cầu hủy đến. API không nên cam kết rollback chỉ bằng một cờ hủy.

Thời hạn lưu trạng thái cũng phải rõ. Xóa một bản ghi sau thời hạn lưu không đồng nghĩa công việc chưa từng tồn tại. Giao diện người dùng cần thể hiện kết quả hết hạn hoặc hướng dẫn tạo lại theo chính sách, thay vì quay mãi ở trạng thái “đang xử lý”.

## 8. Khép khoảng hở giữa cơ sở dữ liệu và hàng đợi

Một lỗi thiết kế phổ biến là thực hiện hai lần ghi độc lập:

```text
Ghi thay đổi nghiệp vụ vào DB → gửi công việc vào hàng đợi
```

Nếu tiến trình dừng sau commit nhưng trước bước gửi, thay đổi nghiệp vụ đã tồn tại còn công việc tiếp theo bị bỏ quên. Đổi thứ tự cũng không giải quyết triệt để: worker có thể nhận công việc trước khi thay đổi nghiệp vụ commit, hoặc nhận công việc dù giao dịch nghiệp vụ cuối cùng rollback.

Một cách giải quyết là **transactional outbox**: lưu thay đổi nghiệp vụ và bản ghi ý định gửi trong cùng một giao dịch của cùng kho dữ liệu hỗ trợ tính nguyên tử phù hợp.

```text
Giao dịch DB:
    lưu yêu cầu tạo báo cáo
    lưu bản ghi job ở trạng thái ACCEPTED
    lưu bản ghi outbox cho job
COMMIT

Sau đó, tiến trình chuyển tiếp:
    đọc ý định chưa chuyển
    gửi thông điệp mang job_id tới hàng đợi
    ghi nhận đã chuyển khi đạt điều kiện xác nhận đã chọn
```

Đây là mã giả để mô tả ranh giới giao dịch, không phải lệnh để chạy. Outbox không làm cho thao tác gửi broker và cập nhật DB trở thành một giao dịch nguyên tử duy nhất. Nếu gửi thành công rồi tiến trình chuyển tiếp dừng trước khi ghi nhận “đã chuyển”, cùng một thông điệp có thể được gửi lại. Vì vậy worker vẫn phải chịu được giao trùng.

Cũng cần có tiến trình thật sự đọc outbox và phục hồi các bản ghi chưa chuyển. Một bảng outbox không ai đọc chỉ là danh sách việc bị quên được lưu bền vững.

Nếu dùng chính cơ sở dữ liệu làm hàng đợi, có thể không cần bước phát ra broker. Khi đó vẫn cần cơ chế nhận quyền xử lý nguyên tử giữa nhiều worker, tránh hai worker cùng coi mình là chủ một công việc, và cơ chế thu hồi việc khi chủ cũ không còn hoạt động. Không thay một giao thức nhận việc bằng thao tác “đọc bản ghi đầu tiên rồi cập nhật sau” mà không xét tranh chấp.

## 9. Retry không phải là làm lại vô điều kiện

Ở nhiều hệ thống hàng đợi, chiến lược xác nhận và phục hồi có thể dẫn đến việc một công việc được giao nhiều lần. Đây là lý do cần suy nghĩ theo **ít nhất một lần nhận việc có thể xảy ra**, thay vì mặc định “mỗi thông điệp chỉ được chạy đúng một lần”.

Cửa sổ lỗi quan trọng:

```text
Worker tạo hiệu ứng thành công
          ↓
Worker dừng trước khi xác nhận thông điệp
          ↓
Thông điệp được giao lại
```

Nếu xác nhận trước khi hiệu ứng hoàn tất, một lần dừng sau xác nhận lại có thể làm mất việc. Thay đổi thứ tự chỉ đổi loại rủi ro; nó không tự tạo bảo đảm “đúng một lần”.

### Idempotency phải theo hiệu ứng nghiệp vụ

Một thao tác có tính lũy đẳng khi thực hiện lại cùng yêu cầu không tạo thêm hiệu ứng nghiệp vụ ngoài kết quả mong muốn. Các cách thường dùng gồm:

- Khóa duy nhất cho yêu cầu tạo tài nguyên và trả lại tài nguyên cũ khi nhận lại cùng yêu cầu.
- Lưu kết quả theo `job_id` hoặc khóa nghiệp vụ ổn định, có ràng buộc chống tạo trùng.
- Dùng khóa idempotency mà dịch vụ bên ngoài hỗ trợ, với cùng khóa cho các lần thử của cùng hiệu ứng.
- Cập nhật có điều kiện hoặc chuyển trạng thái nguyên tử, thay vì chỉ kiểm tra bằng một câu `if` trong bộ nhớ.

Khóa của từng lần thử có thể khác nhau để theo dõi, nhưng khóa chống trùng của **cùng một ý định nghiệp vụ** cần ổn định. Nếu mỗi retry tự sinh khóa nghiệp vụ mới, cơ chế chống trùng mất tác dụng.

Đừng đánh dấu `SUCCEEDED` trước rồi mới tạo kết quả, vì việc có thể bị mất giữa hai bước. Ngược lại, tạo kết quả bên ngoài trước rồi mới đánh dấu thành công cần có cách đối soát hoặc chống trùng khi worker dừng ở giữa. Khi kết quả và trạng thái đều nằm trong cùng cơ sở dữ liệu, một giao dịch phù hợp có thể thu hẹp khoảng hở này. Khi có hệ thống bên ngoài, phải thiết kế riêng cho hiệu ứng đó.

### Phân loại lỗi trước khi thử lại

| Loại tình huống | Hành động hợp lý |
|---|---|
| Phụ thuộc tạm thời không sẵn sàng | Retry có giới hạn, giãn cách và nhiễu thời gian để tránh dồn tải |
| Payload thiếu dữ liệu bắt buộc hoặc phiên bản không hỗ trợ | Không lặp vô ích; đưa vào trạng thái lỗi có thể điều tra |
| Timeout khi gọi một hiệu ứng bên ngoài | Xem trạng thái kết quả là chưa biết; đối soát hoặc dùng khóa chống trùng trước khi gọi lại |
| Lỗi lập trình lặp lại với mọi dữ liệu cùng dạng | Cảnh báo, dừng vòng retry vô tận, sửa và phục hồi có kiểm soát |

Cần giới hạn cả số lần thử và thời gian sống hoặc hạn chót nghiệp vụ. Một tác vụ đã quá hạn có thể không còn nên thực hiện dù hạ tầng vừa phục hồi. Thao tác chạy lại thủ công cũng phải dùng quy tắc chống trùng tương ứng, không bỏ qua an toàn chỉ vì người vận hành bấm nút.

## 10. Ví dụ hoàn chỉnh: đã xong nhưng chưa xác nhận

Ví dụ Python sau chỉ mô hình hóa một cửa sổ lỗi trong bộ nhớ. Không có broker, mạng, tiến trình nền hay dịch vụ thật; đoạn mã không cung cấp độ bền sau khi Python thoát và không phải triển khai worker dùng trong sản phẩm.

Kịch bản: công việc `report-demo-001` nhận ba giá trị giả lập `12, 18, 20`, cần tạo kết quả tổng bằng `50`. Sản phẩm mẫu là chương trình Python 3.10+ tự chứa bên dưới: tiếp nhận một lần giao, lưu snapshot kết quả, mô phỏng mất ACK rồi nhận lại đúng một lần. Trong phạm vi mô hình, chỉ coi là hoàn thành khi snapshot có cả `state="SUCCEEDED"` và `result=50`; người học đọc và đối chiếu, không cần khởi chạy bài học.

Giả định để cô lập ý tưởng:

- Chỉ có một người xử lý, không có tranh chấp đồng thời.
- Một báo cáo minh họa chỉ là tổng của ba số, không gửi thông báo hay tạo hiệu ứng bên ngoài.
- “Commit” kết quả và trạng thái được biểu diễn bằng thay thế một snapshot. Trong hệ thống thật, phải dùng giao dịch hoặc cơ chế nguyên tử phù hợp, không dựa vào phép gán Python.
- Việc giao lại được gọi trực tiếp đúng một lần, không có vòng lặp chạy liên tục.

```python
from dataclasses import dataclass, replace


@dataclass(frozen=True)
class Job:
    job_id: str
    state: str = "QUEUED"
    result: int | None = None
    attempts: int = 0


class DemoStore:
    """Kho RAM cho minh họa, không phải kho bền vững."""

    def __init__(self) -> None:
        self.job = Job(job_id="report-demo-001")


def handle_delivery(
    store: DemoStore,
    *,
    stop_after_commit: bool = False,
) -> str:
    current = store.job

    # Thông điệp giao lại cho công việc đã xong: không tạo kết quả mới.
    if current.state == "SUCCEEDED":
        return "ACK"

    running = replace(
        current,
        state="RUNNING",
        attempts=current.attempts + 1,
    )
    store.job = running

    total = sum((12, 18, 20))
    store.job = replace(running, state="SUCCEEDED", result=total)

    # Mô phỏng tiến trình dừng sau commit nhưng trước ACK.
    if stop_after_commit:
        return "NO_ACK"
    return "ACK"


store = DemoStore()
first = handle_delivery(store, stop_after_commit=True)
second = handle_delivery(store)

assert first == "NO_ACK"
assert second == "ACK"
assert store.job.state == "SUCCEEDED"
assert store.job.result == 50
assert store.job.attempts == 1
```

Kết quả dự kiến của phần tự đối chiếu là lần giao đầu không được xác nhận, nhưng bản ghi mô phỏng đã hoàn thành; lần giao lại chỉ xác nhận kết quả cũ. `attempts` ở đây đếm số lần bắt đầu tính toán, không đếm mọi lần giao thông điệp, nên vẫn bằng 1.

| Mốc quan sát | Phản hồi của hàm | Snapshot sau mốc đó |
|---|---|---|
| Lần giao đầu, ngắt sau commit mô phỏng | `NO_ACK` | `SUCCEEDED`, `result=50`, `attempts=1` |
| Lần giao lại cho cùng công việc | `ACK` | Giữ nguyên `SUCCEEDED`, `result=50`, `attempts=1` |

Ba quyết định thiết kế cần rút ra:

1. **Giữ nguyên `job_id` khi giao lại:** nhận diện cùng một ý định nghiệp vụ, thay vì biến retry thành yêu cầu mới.
2. **Lưu kết quả và trạng thái cùng snapshot:** làm rõ tiêu chí hoàn thành; trong sản phẩm cần giao dịch hoặc cơ chế nguyên tử thật để bảo vệ cặp dữ liệu này.
3. **Kiểm tra kết quả đã hoàn thành trước khi tính lại:** nhánh giao trùng chỉ ACK, tránh tạo thêm hiệu ứng; `attempts` chỉ tăng khi bắt đầu xử lý thực sự.

Giới hạn quan trọng: nếu hai worker cùng đọc `QUEUED`, một câu `if` không ngăn cả hai cùng làm việc. Ví dụ cũng không mô hình hóa tiến trình thật sự bị giết; kho RAM cố ý được giữ nguyên giữa hai lần gọi. Muốn bảo đảm trong sản phẩm phải có lưu trữ bền vững, nhận quyền xử lý phù hợp, ràng buộc kết quả và giao thức xác nhận của công cụ đang dùng. Đặc biệt, nếu thay phép tính tổng bằng một thao tác bên ngoài, việc kiểm tra trạng thái như trên không tự đóng được khoảng hở giữa hiệu ứng bên ngoài và ghi trạng thái.

## 11. Thiết kế phục hồi khi worker biến mất

Một bản ghi `RUNNING` không đủ để biết công việc còn tiến triển. Tùy công cụ, có thể có thời gian ẩn thông điệp, quyền thuê xử lý có hạn, nhịp gia hạn hoặc cơ chế tương đương. Mục đích là cho phép hệ thống nhận ra một lần xử lý không còn được giữ hợp lệ và đưa công việc trở lại đường phục hồi.

Cần tránh hai cực đoan:

- **Không thu hồi bao giờ:** việc có thể nằm ở `RUNNING` vĩnh viễn sau khi worker dừng.
- **Thu hồi quá sớm:** việc chạy chậm nhưng còn sống bị giao lại, tạo xử lý đồng thời và tăng nguy cơ hiệu ứng trùng.

Một worker bị chậm không nhất thiết đã chết. Sau khi hết quyền thuê, worker cũ có thể vẫn tiếp tục chạy; vì vậy quyền thuê đơn thuần không bảo đảm chỉ có một hiệu ứng. Cần kết hợp cơ chế nhận quyền, kiểm tra quyền tại điểm ghi phù hợp, ràng buộc chống trùng và tính lũy đẳng. Khi công việc có thể kéo dài, cơ chế gia hạn và hạn chót phải được thiết kế cùng nhau.

Khi triển khai phiên bản mới, shutdown có kiểm soát nên ngừng nhận việc mới, cho phép phần việc đang chạy kết thúc trong giới hạn phù hợp, và để công cụ phục hồi phần còn lại. Không giữ khóa cơ sở dữ liệu suốt nhiều phút chỉ để biểu diễn “worker đang bận”. Với broker hoặc bảng công việc, cách nhận quyền và xác nhận cụ thể phải tuân theo cơ chế tương ứng.

## 12. Tài nguyên, đóng gói và quan sát là một phần của lựa chọn

Tách worker không làm tài nguyên trở nên vô hạn. Nếu producer nhận nhanh hơn worker xử lý trong thời gian dài, backlog vẫn tăng. Tăng số worker có thể làm cơ sở dữ liệu hoặc dịch vụ phụ thuộc quá tải trước khi cải thiện thời gian hoàn thành.

Ở mức ứng dụng Python, cần tính đến:

- Giới hạn đồng thời theo loại công việc và mức chịu tải của phụ thuộc.
- Ngân sách CPU, RAM, số kết nối và thời gian chạy cho từng lần thử.
- Cơ chế giảm tốc hoặc từ chối tiếp nhận khi backlog vượt khả năng phục vụ đã cam kết.
- Môi trường và phụ thuộc riêng của worker nếu khác web process; cùng một gói phát hành vẫn có thể có hai điểm khởi chạy riêng.
- Di trú dữ liệu và tương thích payload khi còn công việc cũ trong hàng đợi. Không xóa ngay khả năng đọc định dạng cũ chỉ vì web API đã cập nhật.
- Không đặt thông tin xác thực thật trong payload hay mã nguồn; quyền của worker chỉ nên đủ cho công việc cần làm.

Các chỉ số nên gắn với lời hứa nghiệp vụ:

| Chỉ số | Câu hỏi nó giúp trả lời |
|---|---|
| Thời gian từ nhận yêu cầu đến commit tiếp nhận | Người dùng phải chờ bao lâu để biết đã nhận việc? |
| Tuổi của công việc chờ lâu nhất | Có việc nào bị bỏ đói dù tổng số việc chờ không lớn? |
| Thời gian từ tiếp nhận đến trạng thái cuối | Hệ thống có giao kết quả trong thời hạn đã hứa không? |
| Số lần thử lại và số việc lỗi cuối | Phụ thuộc chập chờn hay tồn tại lỗi cần sửa? |
| Số công việc quá hạn `RUNNING` | Có worker mất dấu hoặc cơ chế phục hồi không hoạt động? |
| Lỗi lưu và truy cập kết quả | Trạng thái “thành công” có tương ứng với thứ người dùng dùng được không? |

Log nên có `job_id`, định danh lần thử và lý do chuyển trạng thái. Cần phân biệt lỗi một lần thử với thất bại cuối của công việc, tránh vừa báo lỗi nghiêm trọng nhiều lần cho cùng một retry vừa bỏ sót việc bị kẹt thực sự.

## 13. Kiểm chứng thiết kế bằng các điểm ngắt, không chỉ đường chạy đẹp

Trước khi triển khai, có thể rà soát các tình huống sau ở mức mô hình hoặc bằng kiểm thử cô lập. Bài học không yêu cầu khởi chạy worker hay phát công việc vào hệ thống thật.

| Điểm ngắt hoặc tình huống | Điều cần chứng minh trong thiết kế |
|---|---|
| Dừng trước khi giao dịch tiếp nhận commit | Không trả lời rằng công việc đã được tiếp nhận bền vững |
| Commit xong nhưng response bị mất | Client có thể tìm lại hoặc gửi lại mà không vô tình nhân đôi ý định |
| Dừng sau commit nghiệp vụ, trước khi chuyển vào broker | Có ý định bền vững để tiến trình khác tiếp tục chuyển |
| Phát thông điệp thành công nhưng chưa ghi nhận đã phát | Thông điệp trùng không gây hiệu ứng nghiệp vụ trùng |
| Worker dừng trong khi xử lý | Có điều kiện nhận lại hoặc kết thúc, không kẹt mãi ở `RUNNING` |
| Kết quả đã lưu nhưng chưa ACK | Lần giao lại nhận ra kết quả hợp lệ và xử lý an toàn |
| Phụ thuộc bên ngoài timeout | Không kết luận tùy tiện rằng hiệu ứng chưa xảy ra |
| Nhiều yêu cầu tới đồng thời | Giới hạn, ràng buộc duy nhất và quyền xử lý vẫn có hiệu lực |
| Worker phiên bản mới gặp payload cũ | Đọc được hoặc từ chối có kiểm soát; không âm thầm làm sai |
| Kết quả bị xóa theo thời hạn lưu | Người dùng thấy trạng thái có ý nghĩa, không chờ vô hạn |

Một kiểm thử chỉ xác nhận “hàm đã được gọi” chưa chứng minh công việc bền vững. Cần kiểm tra dữ liệu hoặc trạng thái còn lại sau mỗi ranh giới lỗi và cách hệ thống quay lại trạng thái hợp lệ. Tương tự, test idempotency phải xét hiệu ứng quan sát được, không chỉ số dòng log.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Trả `202` ngay khi kiểm tra đầu vào xong, trước commit | Nhầm hợp lệ với đã tiếp nhận; restart có thể làm mất việc mà người dùng tin là đã nhận | Chỉ trả mã công việc sau commit tiếp nhận; nếu ghi thất bại, trả lỗi thay vì hứa xử lý |
| Dùng `asyncio.create_task()` làm nơi duy nhất giữ báo cáo bắt buộc | Tác vụ chỉ tồn tại trong web process; restart làm mất ý định | Lưu job hoặc outbox bền vững trước response, có worker và đường phục hồi |
| Truyền session DB của request vào callback | Session có thể đã đóng hoặc bị dùng sai ngữ cảnh, khiến việc phụ lỗi sau response | Truyền định danh nhỏ, tạo session riêng và đóng nó trong vòng đời phần xử lý |
| Sinh khóa nghiệp vụ mới mỗi lần retry | Không nhận ra cùng một ý định; giao lại có thể tạo nhiều kết quả hoặc hiệu ứng | Dùng cùng khóa chống trùng cho mọi lần thử; ràng buộc duy nhất và trả kết quả cũ khi đã xong |
| Chỉ ghi `RUNNING` rồi để đó khi worker dừng | Không có thu hồi hay theo dõi nên việc kẹt vô hạn | Đặt quyền xử lý có hạn, phát hiện quá hạn và phục hồi có giới hạn; kiểm soát worker cũ cùng chống trùng tại điểm ghi |

## Bài thực hành

Các bài độc lập dưới đây dùng dữ liệu giả lập và chỉ yêu cầu bảng, dòng thời gian hoặc thiết kế trên giấy; không khởi chạy worker hay gửi công việc thật.

### Bài 1. Kết quả cần ngay

Một lệnh CLI nhận đúng ba số `4, 6, 10`, không có I/O bên ngoài; người dùng cần tổng trước khi lệnh thoát. Phép tính nằm trong giới hạn tài nguyên đã đặt. Hãy ghi vị trí thực thi, kết quả và điều kiện được trả mã thoát thành công. Nêu vì sao thoát trước rồi để một thread tính tiếp không đáp ứng hợp đồng.

### Bài 2. Tiếp nhận gặp lỗi

API hứa job đã nhận sẽ sống qua restart web process. Đầu vào hợp lệ, nhưng thao tác lưu job báo lỗi trước commit. Bản thiết kế hiện tại vẫn trả `202` rồi đăng ký callback trong RAM để lưu lại sau. Viết lại dòng thời gian đúng cho cả hai nhánh commit thành công và commit thất bại; mỗi nhánh nêu response được phép trả và bằng chứng còn lại để tra cứu.

### Bài 3. Phân loại retry có giới hạn

Worker chỉ hỗ trợ `payload_version=1`, tối đa ba lần bắt đầu xử lý. Ba ca **độc lập**: A có phiên bản `9`; B có phiên bản `1`, phụ thuộc tạm thời không sẵn sàng ở lần thử thứ nhất; C đã tạo kết quả hợp lệ với khóa `r-77` và trạng thái `SUCCEEDED` nhưng chưa ACK, nay cùng việc được giao lại. Lập bảng hành động tiếp theo, điều kiện kết thúc và khóa chống trùng cho mỗi ca; không gộp số lần thử của các ca.

### Bài 4. Thiết kế tổng hợp ba phần việc

Một ứng dụng Python có ba phần việc độc lập:

1. API tra cứu tổng giá trị của một giỏ hàng nhỏ để hiển thị ngay. Người dùng cần con số trong response.
2. Sau một response thành công, hệ thống muốn xóa một mục cache cục bộ. Cache có thời hạn tự hết hiệu lực và việc bỏ qua lần xóa này được chấp nhận theo nghiệp vụ.
3. Người dùng yêu cầu báo cáo lớn, đồng ý quay lại tải sau. Yêu cầu đã được chấp nhận không được mất khi web process restart. Báo cáo chỉ được coi là hoàn thành khi tệp đã sẵn sàng cho người dùng tải với quyền phù hợp.

Với từng phần việc, hãy xác định vị trí thực thi, điều kiện được trả thành công và hậu quả nếu tiến trình dừng ngay sau response. Riêng báo cáo, chỉ ra cách khép khoảng hở giữa lưu yêu cầu và phát công việc, cùng cách xử lý khi worker hoàn thành nhưng chưa xác nhận thông điệp.

<details>
<summary>Đáp án gợi ý bài thực hành</summary>

### Bài 1

Tính trực tiếp trong tiến trình CLI, thu được `20`; chỉ thoát thành công sau khi đã tính và cung cấp kết quả theo giao diện lệnh. Không cần worker vì phép tính nhỏ và người dùng cần ngay. Thoát trước khi thread xong không chứng minh kết quả đã sẵn sàng, đồng thời ràng buộc vòng đời thread có thể khiến tiến trình vẫn phải chờ hoặc mất phần việc.

### Bài 2

- Nhánh thành công: kiểm tra đầu vào → lưu job và ý định xử lý → commit → trả `202` kèm `job_id` và đường tra cứu. Bản ghi đã commit là bằng chứng tiếp nhận; phục hồi phải dựa vào đó, không dựa vào callback RAM.
- Nhánh thất bại: kiểm tra đầu vào → ghi job thất bại trước commit → rollback theo giao dịch → trả lỗi tiếp nhận phù hợp, không `202`. Không có job đã được tiếp nhận để hứa tra cứu; client có thể thử lại theo hợp đồng chống trùng. Lưu lại sau response bằng callback không đáp ứng độ bền đã hứa.

### Bài 3

| Ca | Hành động và điều kiện kết thúc | Khóa chống trùng |
|---|---|---|
| A | Từ chối payload không hỗ trợ, ghi lý do lỗi cuối hoặc cách ly có thể điều tra; retry nguyên dữ liệu không sửa được lỗi phiên bản | Giữ khóa job ban đầu để đối soát, không sinh ý định mới khi nhận lại |
| B | Chờ giãn cách có giới hạn rồi thử lại; thành công khi kết quả hợp lệ đã lưu, hoặc lỗi cuối sau lần thử thứ ba nếu vẫn thất bại | Giữ khóa nghiệp vụ của B qua mọi lần thử; định danh từng lần thử có thể khác |
| C | Xác minh bản ghi hoàn thành đúng công việc rồi ACK kết quả cũ, không tạo thêm kết quả hay tăng số lần bắt đầu xử lý | Vẫn dùng `r-77`, vì mất ACK không tạo ra ý định mới |

### Bài 4

- **Giỏ hàng:** xử lý trong request là lựa chọn tự nhiên nếu dữ liệu và thời gian xử lý nằm trong giới hạn. Response chỉ được chứa kết quả thành công sau khi đã tính đúng theo hợp đồng; dừng ngay sau response không bỏ quên phần tính toán vì nó đã xong. Nếu có thay đổi nghiệp vụ đi kèm, vẫn phải xét timeout và gửi lại.
- **Cache:** có thể dùng xử lý sau response với giới hạn rõ. Nếu web process dừng và bước xóa bị mất, cơ chế hết hạn cùng mức chấp nhận của nghiệp vụ làm hậu quả có thể chấp nhận. Không suy rộng kết luận này sang dữ liệu chuẩn hoặc audit bắt buộc.
- **Báo cáo:** lưu yêu cầu và ý định xử lý bền vững trước khi trả mã công việc, nên web process dừng ngay sau response vẫn còn bản ghi để phục hồi. Có thể dùng outbox và tiến trình chuyển tiếp, hoặc hàng đợi công việc trong DB với cơ chế nhận việc thích hợp. Worker lưu kết quả và trạng thái theo tiêu chí hoàn thành. Nếu công việc được giao lại sau khi đã hoàn thành, nó phải nhận ra kết quả cũ hoặc thực thi lũy đẳng, không tạo thêm hiệu ứng ngoài ý muốn.

Nếu tệp đã được ghi vào kho lưu trữ nhưng cập nhật trạng thái thất bại, lời giải còn thiếu một cửa sổ lỗi. Có thể cần đường dẫn kết quả ổn định theo công việc, kiểm tra tệp hợp lệ và cơ chế đối soát trước khi ghi lại hoặc đánh dấu hoàn thành. Tạo tệp ở đâu đó không đồng nghĩa người dùng đã có kết quả truy cập được.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao `await` trong handler không đồng nghĩa công việc đã ra khỏi request?
2. `202 Accepted` có tự bảo đảm công việc sống qua restart và cuối cùng thành công không?
3. Vì sao shutdown có kiểm soát không thay thế được lưu ý định bền vững?
4. Vì sao outbox vẫn có thể dẫn đến giao trùng dù được lưu cùng giao dịch nghiệp vụ?
5. Khi quyền thuê đã hết hạn, vì sao chưa thể kết luận worker cũ không còn tạo hiệu ứng?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Handler vẫn chờ kết quả trước khi trả response nên kết quả thuộc đường đi của request. `await` chỉ mô tả cách chờ, không cấp lưu trữ hay cơ chế phục hồi sau khi tiến trình chết.
2. Không. Mã HTTP diễn đạt đã chấp nhận nhưng chưa hoàn tất; độ bền phụ thuộc commit và phục hồi của ứng dụng, còn thành công phụ thuộc xử lý thực tế cùng tiêu chí đầu ra.
3. Shutdown chỉ giúp khi có cơ hội chạy phần dọn dẹp và thời gian chờ phù hợp. Dừng cưỡng bức hoặc mất máy có thể bỏ qua hoàn toàn bước đó nên ý định phải được lưu trước khi hứa tiếp nhận.
4. Tiến trình chuyển tiếp có thể phát thành công rồi dừng trước khi đánh dấu đã phát. Lần phục hồi sẽ phát lại; tính nguyên tử của giao dịch ghi outbox không bao trùm xác nhận broker nên worker vẫn cần chống trùng.
5. Hết hạn chỉ cho phép hệ thống phục hồi quyền xử lý; worker cũ có thể đang chậm và vẫn chạy. Cần kiểm soát quyền tại điểm ghi và ràng buộc chống trùng để hai lần xử lý không tạo hiệu ứng ngoài ý muốn.

</details>

## Checklist trước khi xuất bản

- [ ] Mỗi loại việc đã có vị trí thực thi và lý do theo kết quả cần, tài nguyên, mức chấp nhận mất việc.
- [ ] Hợp đồng tách rõ hợp lệ, tiếp nhận bền vững và hoàn thành; `202` chỉ trả sau mốc tiếp nhận đã cam kết.
- [ ] Phạm vi lỗi chịu được đã ghi rõ, tối thiểu có restart web process và worker dừng giữa chừng nếu yêu cầu phục hồi.
- [ ] Khoảng hở DB–hàng đợi có cách khép ý định, cùng tiến trình phục hồi hoặc chuyển tiếp chịu trách nhiệm thực hiện.
- [ ] Mỗi hiệu ứng có khóa chống trùng ổn định và cách xử lý cửa sổ đã tạo kết quả nhưng chưa ACK.
- [ ] Retry phân loại lỗi, giới hạn số lần và hạn chót; việc `RUNNING` quá hạn có đường thu hồi an toàn.
- [ ] Payload tuần tự hóa được, có chính sách phiên bản và không mang session hay bí mật không cần thiết.
- [ ] Tiêu chí `SUCCEEDED` yêu cầu kết quả hợp lệ, có thể truy cập theo quyền và có chính sách hết hạn.
- [ ] Giới hạn đồng thời, backlog và tài nguyên đã có điều kiện kiểm tra; log hoặc chỉ số nhận ra việc chờ lâu và lỗi cuối.
- [ ] Các điểm ngắt đã được rà soát trên mô hình offline; không dùng ví dụ RAM làm bằng chứng độ bền hay bảo đảm đồng thời.

## Kết luận

Chọn nơi thực thi theo **kết quả người gọi cần**, **độ bền công việc phải có** và **bằng chứng hoàn thành**, không theo tên hàm hay mong muốn làm response trông nhanh hơn.

- Xử lý trong request khi response cần kết quả và công việc có thể hoàn tất trong giới hạn.
- Xử lý sau response khi công việc nhỏ, có giới hạn và chấp nhận mất; đây không phải hàng đợi bền vững.
- Dùng worker độc lập khi cần vòng đời riêng, phục hồi và theo dõi đến trạng thái cuối; phải thiết kế cả tiếp nhận bền vững, giao trùng, retry và kết quả.

Lời hứa đáng tin cậy không phải “đã cho chạy nền”, mà là “đã tiếp nhận ở mốc nào, khi lỗi sẽ phục hồi ra sao, và điều gì chứng minh công việc thật sự hoàn thành”.

## Tài liệu tham khảo

- [RFC 9110 — HTTP Semantics, mục 15.3.3](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.3.3): Tra ý nghĩa của `202 Accepted` và thông tin theo dõi xử lý chưa hoàn tất.
- [Python — Coroutines and Tasks](https://docs.python.org/3/library/asyncio-task.html): Tra `await`, `create_task()` và vòng đời tác vụ; phân biệt phối hợp bất đồng bộ với độ bền công việc.
- [FastAPI — Background Tasks](https://fastapi.tiangolo.com/tutorial/background-tasks/): Tra cơ chế chạy sau response và lưu ý khi công việc cần công cụ hay tiến trình độc lập.
- [Celery — Tasks](https://docs.celeryq.dev/en/stable/userguide/tasks.html): Tra idempotency, xác nhận thông điệp và retry khi thiết kế worker; đối chiếu cấu hình thực tế thay vì mặc định một bảo đảm chung cho mọi hàng đợi.
