# Sử dụng Bits Investigation và đánh giá bằng chứng được cung cấp

## 1. Kết quả cần đạt

Khi một cảnh báo xuất hiện, người trực cần biết hệ thống đang bị ảnh hưởng ở đâu, dữ liệu nào hỗ trợ cách giải thích hiện tại và bước tiếp theo có thể giảm bất định hoặc giảm tác động. Bits Investigation hỗ trợ quá trình này bằng cách tập hợp và phân tích thông tin. Giá trị của người vận hành nằm ở việc kiểm tra xem lời giải thích có đúng phạm vi, có thể truy nguyên và đủ cơ sở cho quyết định hay chưa.

Trong chương **Liên kết và điều tra** của module Datadog, bài học tập trung vào một quy trình thực hành: đưa ngữ cảnh vào cuộc điều tra, đọc các phát hiện, kiểm chứng telemetry và bàn giao kết luận. Quy trình kết nối metrics, logs, APM traces, thay đổi hệ thống và thông tin vận hành thay vì đánh giá từng tín hiệu riêng lẻ.

Sau khi học, bạn cần có khả năng:

- Tạo yêu cầu điều tra có service, môi trường, thời gian và triệu chứng rõ ràng.
- Tách quan sát, giả thuyết, kết luận và khuyến nghị trong một câu trả lời.
- Mở dữ liệu gốc để kiểm tra các phát biểu quan trọng.
- Nhận diện bằng chứng thiếu, không đại diện hoặc mâu thuẫn.
- Chọn bước tiếp theo phù hợp với mức chắc chắn và mức tác động.
- Viết hồ sơ để đồng nghiệp có thể tái kiểm tra kết quả.

Toàn bộ tên service, số liệu, mã bằng chứng và tình huống dưới đây là **ví dụ giả lập do bài học xây dựng**. Các ví dụ không phải kết quả lấy từ một organization Datadog thực tế.

## 2. Bits Investigation tham gia vào công việc điều tra như thế nào

Datadog mô tả Bits Investigation là tác nhân AI điều tra sự cố production: hình thành giả thuyết, thu thập telemetry và điều chỉnh suy luận theo thông tin tìm thấy. Tài liệu hiện ghi sản phẩm chưa được hỗ trợ trên các Datadog site chính phủ được liệt kê. Hãy kiểm tra site và khả năng có sẵn trong organization trước khi thực hành; thông tin tính năng trong bài được đối chiếu ngày 29/11/2026. [Tổng quan Bits Investigation](https://docs.datadoghq.com/bits_ai/bits_investigation/)

Một đầu ra hữu ích giúp người trực nối được chuỗi:

```text
Triệu chứng được báo
    → phạm vi bị ảnh hưởng
    → dữ liệu đã kiểm tra
    → giả thuyết đang được hỗ trợ
    → khoảng trống còn lại
    → bước tiếp theo có người phụ trách
```

Ví dụ, “request chậm vì database” chưa đủ cụ thể để ra quyết định. Một lời giải thích có ích hơn phải cho biết route nào chậm, khoảng thời gian nào, trace thể hiện đoạn chờ nào, database có dữ liệu phía server hay chưa, và còn những cách giải thích nào khác.

Trong bài này, một phát hiện được đánh giá qua ba lớp:

| Lớp đánh giá | Câu hỏi |
| --- | --- |
| Đúng dữ liệu | Truy vấn và giá trị có phản ánh điều đang được nói đến không? |
| Đúng suy luận | Dữ liệu có thực sự hỗ trợ cơ chế được nêu không? |
| Đủ cho quyết định | Với bất định còn lại, hành động nào phù hợp và ai chịu trách nhiệm? |

Ba lớp có thể cho kết quả khác nhau. Một đồ thị hoàn toàn đúng vẫn có thể được dùng để suy ra quan hệ nhân quả quá mạnh. Một nguyên nhân chưa xác định hoàn toàn vẫn có thể đi kèm biện pháp giảm tác động hợp lý.

## 3. Chuẩn bị quyền, nguồn dữ liệu và phạm vi thực hành

Quyền `bits_investigations_read` dùng để xem; `bits_investigations_write` dùng để chạy và cấu hình điều tra. Custom Role có thể cần quản trị viên gán quyền. Cấu hình rate limit giới hạn số cuộc điều tra tự động trong cửa sổ 24 giờ; đạt giới hạn vẫn có thể khởi chạy thủ công. Các nhóm của multi alert monitor được tính vào hạn mức. [Quyền và giới hạn điều tra](https://docs.datadoghq.com/bits_ai/bits_investigation/configure/)

Trước buổi thực hành trên tài khoản thật, chuẩn bị:

| Đầu vào | Cần xác nhận | Hệ quả nếu bỏ qua |
| --- | --- | --- |
| Organization và site | Bạn đang xem đúng nơi phát sinh sự cố | Đọc nhầm một hệ thống cùng tên |
| Danh tính service | Tên canonical và tên dùng trong từng nguồn | Bỏ sót hoặc gộp sai dữ liệu |
| Môi trường và vùng | Các tag tương ứng đã tồn tại | Dữ liệu staging có thể lẫn vào production |
| Thời gian | Từ, đến, timezone và baseline | So sánh các giai đoạn khác nhau |
| Đường dẫn dữ liệu | Monitor, dashboard, logs hoặc trace liên quan | Yêu cầu thiếu điểm bắt đầu cụ thể |
| Phạm vi hành động | Chỉ xem, chạy điều tra hay có quyền xử lý | Không rõ thao tác nào tạo thay đổi |
| Người theo dõi | Người nhận kết quả và thời điểm cần cập nhật | Điều tra xong nhưng thiếu người ra quyết định |

Không cần bật mọi integration chỉ để bắt đầu. Chọn nguồn có khả năng trả lời câu hỏi đang đặt ra, sau đó ghi rõ nguồn nào chưa được kết nối hoặc không truy cập được. Một lỗi truy cập phải được ghi là giới hạn quan sát; nó không phải bằng chứng rằng hệ thống đích không có vấn đề.

## 4. Gửi một yêu cầu có thể kiểm chứng

Một yêu cầu cụ thể giúp người đọc biết cuộc điều tra có đang đi đúng hướng. Dùng cặp thời điểm tuyệt đối và tên phạm vi thay cho các từ dễ thay đổi như “vừa nãy”, “service chính” hoặc “mọi người”.

Ví dụ yêu cầu tự soạn:

```text
Điều tra checkout-api trong env:prod, region:ap-southeast-1.
Cửa sổ sự cố: 2026-11-25 10:00–10:15 UTC.
Baseline: 2026-11-25 09:45–10:00 UTC.

Triệu chứng:
- POST /orders tăng tỷ lệ lỗi khoảng 10:02 UTC.
- Độ trễ phía người gọi tăng cùng giai đoạn.
- Chưa xác định tác động trên các route khác.

Hãy phân biệt:
1. Quan sát lấy trực tiếp từ dữ liệu.
2. Giả thuyết giải thích cơ chế.
3. Bằng chứng mâu thuẫn hoặc còn thiếu.

Với nhận định quan trọng, cho biết nguồn, truy vấn, phạm vi và thời gian.
Nếu mở rộng sang dependency, ghi rõ lý do và phạm vi mới.
Có thể xem các thay đổi gần thời điểm đó như ứng viên cần kiểm chứng.
Chưa yêu cầu thực thi biện pháp xử lý.
```

Khi dùng môi trường thật, đính kèm URL thật đã kiểm tra. Không đưa URL giả vào hồ sơ vận hành. Nếu có ý kiến ban đầu của người trực, gắn nhãn “giả thuyết ban đầu”; người đọc cần biết phần nào là triệu chứng đã quan sát và phần nào là định hướng tìm kiếm.

Một câu như “hãy chứng minh deploy vừa rồi làm database chậm” đặt sẵn kết quả mong muốn. Có thể đổi thành “đối chiếu deploy với thời điểm lỗi và kiểm tra cả các khả năng khác”. Câu hỏi thứ hai giúp tìm được dữ liệu có thể bác bỏ giả thuyết ban đầu.

## 5. Khởi chạy và đọc đường đi của cuộc điều tra

Từ monitor được hỗ trợ, mở trang trạng thái và chọn **Investigate with Bits Investigation**, rồi kiểm tra đúng alert và nhóm. Cũng có thể mở **New Investigation** để nhập triệu chứng, tag, thời gian và liên kết telemetry. Auto-Investigate được kích hoạt khi monitor chuyển sang Alert; Warn, No Data, renotification và test notification không kích hoạt điều tra tự động. [Khởi chạy điều tra](https://docs.datadoghq.com/bits_ai/bits_investigation/investigate_issues/)

Tài liệu mô tả hai cách xem: **Investigation Steps** theo dõi các bước, **Hypothesis Tree** biểu diễn đường đi sau khi hoàn tất. Kết quả có thể có kết luận kèm bằng chứng hoặc **inconclusive** khi dữ liệu chưa đủ. [Đọc kết quả điều tra](https://docs.datadoghq.com/bits_ai/bits_investigation/investigate_issues/)

Trong thực hành, đọc theo thứ tự:

1. Kiểm tra đầu vào có khớp câu hỏi của bạn.
2. Đọc tóm tắt để biết hướng giải thích chính.
3. Chọn những phát biểu ảnh hưởng đến quyết định.
4. Mở bước và dữ liệu hỗ trợ cho từng phát biểu đó.
5. Ghi lại điều được hỗ trợ, điều còn thiếu và bước tiếp theo.

Không cần đọc mọi truy vấn với cùng mức ưu tiên. Nếu đề xuất xử lý dựa vào giả thuyết “pool client quá nhỏ”, hãy kiểm tra cấu hình pool và số đo chờ pool trước khi dành thời gian cho một nhánh ít liên quan.

```mermaid
flowchart TD
    A["Chốt câu hỏi và phạm vi"] --> B["Mở hoặc chạy điều tra"]
    B --> C["Chọn phát biểu quan trọng"]
    C --> D["Mở dữ liệu gốc"]
    D --> E{"Đủ cơ sở cho phát biểu?"}
    E -- "Đủ trong phạm vi đã biết" --> F["Ghi kết luận và giới hạn"]
    E -- "Còn thiếu hoặc mâu thuẫn" --> G["Đặt câu hỏi tiếp theo"]
    G --> D
    F --> H["Chọn hành động và cách xác nhận"]
```

Sơ đồ là quy trình đánh giá do bài học đề xuất. Nó không mô tả các trạng thái nội bộ của sản phẩm.

## 6. Tách quan sát, giả thuyết, kết luận và đề xuất

Một đoạn văn thường chứa nhiều cấp độ khẳng định. Tách chúng giúp phát hiện bước nhảy trong suy luận.

| Loại phát biểu | Ví dụ giả lập | Điều phải kiểm tra |
| --- | --- | --- |
| Quan sát | Trong 15 phút có 960 request lỗi trên 12.000 request | Bộ đếm, mẫu số, khoảng thời gian |
| Giả thuyết | Request chờ pool làm phát sinh timeout | Dấu hiệu chờ, cấu hình, chuỗi thời gian |
| Kết luận | Pool bị giảm là ứng viên nguyên nhân mạnh nhất | Giả thuyết cạnh tranh, bằng chứng cơ chế |
| Đề xuất | Khôi phục cấu hình cũ trên nhóm canary | Tài nguyên đích, người duyệt, cách đo kết quả |

Xét câu: “Deploy mới gây lỗi database, nên restart checkout”. Có ít nhất ba nhận định cần tách: deploy có liên quan; database là nơi phát sinh lỗi; restart có thể giảm tác động. Bằng chứng cho nhận định thứ nhất chưa chắc hỗ trợ hai nhận định còn lại.

Một ghi chú kiểm chứng có thể viết như sau:

```text
Phát biểu cần đánh giá: Database xử lý chậm.
Căn cứ đang được dùng: Span client gọi pricing kéo dài.
Quan sát trực tiếp: Thời gian nhìn từ client tăng.
Chưa biết: Thời gian chờ pool, mạng và xử lý phía server.
Kết luận tạm: Chưa đủ để quy cho xử lý database.
Bước tiếp: Đối chiếu client wait và telemetry phía dependency.
```

Các nhãn như “được hỗ trợ”, “chưa đủ” và “bị mâu thuẫn” trong ghi chú là quy ước của bài học. Đừng giả định đó là các nhãn trạng thái có sẵn trong giao diện Datadog.

## 7. Tạo sổ bằng chứng

Một bằng chứng có thể tái kiểm tra cần nhiều hơn một ảnh đồ thị. Giữ cả truy vấn, phạm vi và điều kiện quan sát.

| Trường | Nội dung nên ghi |
| --- | --- |
| ID | E01, E02, E03 để dẫn chiếu trong hồ sơ |
| Nguồn | Metric, log, trace, change record, cấu hình hoặc tài liệu |
| Phạm vi | Service, env, region, route, version, host hoặc nhóm liên quan |
| Thời gian | Từ, đến, timezone; thời điểm đọc dữ liệu |
| Cách lấy | Filter, group, aggregation hoặc cách chọn mẫu |
| Quan sát | Giá trị, đơn vị, mẫu số và sự kiện thực sự nhìn thấy |
| Diễn giải | Nhận định mà dữ liệu hỗ trợ trong phạm vi đó |
| Giới hạn | Mẫu ít, thiếu tag, dữ liệu trễ, thiếu quyền hoặc không bao phủ |
| Liên kết | URL thật đến nguồn, nếu có |
| Người xác minh | Người đã mở và kiểm tra dữ liệu |

Không cần chép mọi log vào một tài liệu. Giữ phần tối thiểu giúp giải thích nhận định và bảo toàn đường dẫn tới nguồn theo quy định của tổ chức.

Ba bài kiểm tra nhanh cho mỗi mục:

- Nếu đổi service nhưng giữ cùng con số, người đọc có phát hiện được không?
- Nếu mở tài liệu vào ngày mai, họ có tìm lại đúng cửa sổ thời gian không?
- Nếu truy vấn trả về rỗng, có biết đó là không có sự kiện hay không quan sát được không?

Nếu câu trả lời còn mơ hồ, bổ sung dữ liệu mô tả trước khi nâng mức kết luận.

## 8. Kiểm tra một nhận định dựa trên metrics

Giả sử cuộc điều tra nói: “Lỗi checkout tăng 16 lần”. Để đánh giá, cần tìm cả tử số và mẫu số, thay vì chỉ nhìn đường biểu diễn số lỗi.

Trong dữ liệu giả lập:

| Giai đoạn | Tổng request | Request lỗi | Tỷ lệ lỗi |
| --- | ---: | ---: | ---: |
| Baseline 09:45–10:00 UTC | 12.000 | 60 | 0,5% |
| Sự cố 10:00–10:15 UTC | 12.000 | 960 | 8,0% |

Phép tính:

```text
Tỷ lệ lỗi baseline = 60 / 12.000 = 0,005 = 0,5%
Tỷ lệ lỗi sự cố    = 960 / 12.000 = 0,08  = 8,0%

Mức tăng tuyệt đối = 8,0% - 0,5% = 7,5 điểm phần trăm
Tỷ số hai tỷ lệ    = 8,0 / 0,5 = 16
```

Trong ví dụ này, “16 lần” đúng về tỷ số tỷ lệ. Câu “tăng 7,5%” không diễn đạt cùng đại lượng với “tăng 7,5 điểm phần trăm”. Khi báo cáo, ưu tiên kèm hai tỷ lệ gốc để người đọc biết quy mô tác động.

Nếu số request giai đoạn sự cố tăng gấp đôi, việc chỉ so sánh số lỗi sẽ dẫn đến cách hiểu khác. Nếu route thành phần thay đổi, tỷ lệ toàn service có thể tăng dù từng route không xấu đi. Vì thế, kiểm tra thêm group theo route, version hoặc region phù hợp với câu hỏi.

Với latency, ghi rõ:

- Metric hoặc phép tính đang đo thời gian ở lớp nào.
- Đơn vị thực tế và đơn vị hiển thị.
- Average hay percentile; tập request nào được tính.
- Cửa sổ và cách gom dữ liệu.
- Có đang gộp nhóm nhanh với nhóm chậm hay không.

Không lấy p95 của nhiều nhóm rồi tính trung bình để coi là p95 của toàn bộ request. Cũng không lấy p95 thời gian chờ cộng p95 thời gian xử lý để coi là p95 tổng, vì chúng có thể thuộc những request khác nhau. Muốn phân rã một request, chọn trace cụ thể và kiểm tra các khoảng thời gian của chính request đó.

Đánh dấu một nhận định là “đúng trong phạm vi route và cửa sổ đã ghi” giúp tránh việc nâng nó thành kết luận cho toàn bộ khách hàng hoặc toàn bộ ngày.

## 9. Kiểm tra logs, traces và những khoảng trống quan sát

Logs giúp xem sự kiện, traces giúp theo đường đi của request. Datadog hỗ trợ tương quan bằng trace ID, span ID cùng `env`, `service`, `version` trong log đã được parse thành thuộc tính. Logs và traces được sampling độc lập; một log có trace ID nhưng không mở được trace có thể do trace không được ingest hoặc retain. [Tương quan logs và traces](https://docs.datadoghq.com/tracing/other_telemetry/connect_logs_and_traces/)

Khi một phát biểu dùng log làm căn cứ, mở log gốc và kiểm tra:

| Câu hỏi | Ví dụ vấn đề phát hiện được |
| --- | --- |
| Log thuộc service và môi trường nào? | Lỗi giống nhau nhưng đến từ staging |
| Timestamp mô tả lúc nào? | Thời điểm nhận log bị hiểu thành thời điểm phát sinh |
| Sự kiện có liên kết request cụ thể không? | Hai dòng gần nhau bị coi là cùng request |
| Đây là lỗi hay một lần retry đã thành công? | Đếm log error thành số request thất bại |
| Có lặp sự kiện hoặc nhiều log cho một lỗi không? | Một request bị đếm nhiều lần |
| Dữ liệu có đủ bao phủ cửa sổ không? | Không có log bị coi là không có lỗi |

Với trace, chọn ít nhất một request lỗi hoặc chậm và một request thành công phù hợp để đối chiếu. Đọc quan hệ parent–child, resource, version và thời gian; kiểm tra xem đoạn dài nằm ở client, hàng đợi hay xử lý phía dependency.

Retention quyết định khả năng tìm kiếm dữ liệu sau ingestion. Datadog phân biệt filter giữ span và filter giữ toàn trace; các tập giữ lại có thể có mục đích khác nhau, bao gồm lựa chọn thiên về lỗi hoặc latency cao. Retention không thay đổi dữ liệu Agent đã thu và gửi. [Trace retention](https://docs.datadoghq.com/tracing/trace_pipeline/trace_retention/)

Vì vậy, “10 trong 12 trace đang xem bị chậm” chỉ mô tả tập 12 trace đã chọn. Để suy ra tỷ lệ toàn traffic, phải biết cách chọn mẫu và nguồn đếm thích hợp. Một trace đẹp giải thích được cơ chế cho request đó; nó không tự đại diện cho mức phổ biến toàn hệ thống.

Khi thiếu span của dependency, ghi “chưa quan sát được xử lý phía dependency trong trace này”. Không thay bằng “dependency không được gọi” hoặc “dependency chắc chắn bình thường”. Khoảng trống có thể do instrumentation, propagation, sampling, retention hoặc query; cần kiểm tra khả năng cụ thể trước khi kết luận.

## 10. Đánh giá suy luận và quan hệ nhân quả

Google SRE trình bày troubleshooting như quá trình tạo giả thuyết rồi tìm bằng chứng xác nhận hoặc bác bỏ; có thể quan sát hoặc thực hiện thay đổi có kiểm soát. Tài liệu cũng cảnh báo tương quan có thể do nguyên nhân chung, trùng hợp hoặc việc bám vào sự cố từng xảy ra. Khi tác động lớn, giảm tác động và bảo toàn bằng chứng có thể diễn ra trước khi tìm xong nguyên nhân. [Effective Troubleshooting](https://sre.google/sre-book/effective-troubleshooting/)

Dùng bảng câu hỏi sau để đánh giá suy luận trong bài thực hành:

| Khía cạnh | Câu hỏi cần trả lời |
| --- | --- |
| Trình tự | Yếu tố nghi ngờ xuất hiện trước hay sau triệu chứng? |
| Cơ chế | Yếu tố đó có thể gây ra triệu chứng bằng đường nào? |
| Phạm vi | Nhóm bị ảnh hưởng có thực sự chịu yếu tố đó không? |
| Đối chiếu | Nhóm tương tự nhưng không chịu yếu tố đó có diễn biến gì? |
| Giả thuyết khác | Có tải tăng, thay đổi cấu hình hoặc dependency chung không? |
| Mâu thuẫn | Có quan sát nào khó phù hợp với cách giải thích hiện tại? |
| Can thiệp | Nếu thay đổi một yếu tố, kết quả thay đổi theo dự đoán không? |
| Giới hạn | Có thay đổi đồng thời hoặc khác biệt traffic gây nhiễu không? |

Đây là công cụ làm rõ lập luận; không phải thang điểm xác suất của Datadog. Không tự ghi “tin cậy 95%” nếu không có một phép tính và mô hình xác suất phù hợp.

Ví dụ, deploy lúc 09:56 và lỗi tăng lúc 10:02 làm deploy trở thành ứng viên đáng kiểm tra. Tuy nhiên, một config thay đổi lúc 10:01 trên cả version cũ và mới có thể giải thích dữ liệu tốt hơn. Nếu chỉ version mới bị lỗi, đó là hướng tìm kiếm khác với việc cả hai version cùng xấu đi.

Nên viết mức khẳng định gắn với bằng chứng:

- **Quan sát được:** bộ đếm và log xác nhận lỗi tăng trong phạm vi đã chọn.
- **Được hỗ trợ:** chờ pool tăng phù hợp với timeout và cấu hình pool giảm.
- **Chưa phân biệt được:** chưa biết phần còn lại do mạng hay server.
- **Bị mâu thuẫn trong phạm vi đã đo:** giả thuyết “chỉ version mới lỗi” không khớp số liệu version cũ.
- **Cần kiểm chứng thêm:** kết quả một canary chưa đủ đại diện mọi vùng.

Một bằng chứng phản bác một giả thuyết cụ thể không tự xác nhận mọi giả thuyết còn lại.

## 11. Tình huống giả lập: deploy, database hay pool client

Giả sử bạn đang trực `checkout-api`. Một cuộc điều tra đưa ra nhận định giả lập ban đầu: “Bản phát hành v2.8 làm pricing database chậm; khuyến nghị restart checkout”. Đây là câu trả lời cần đánh giá trong bài, không phải trích dẫn sản phẩm.

Phạm vi bài tập:

```text
Organization: môi trường thực hành giả lập
Service: checkout-api
Environment: prod
Region: ap-southeast-1
Route: POST /orders
Ngày: 2026-11-25
Baseline: 09:45–10:00 UTC
Sự cố: 10:00–10:15 UTC
```

Sổ bằng chứng được cung cấp:

| ID | Nguồn và phạm vi | Quan sát giả lập | Giới hạn |
| --- | --- | --- | --- |
| E01 | Bộ đếm request của route, cùng env và region | Baseline 60/12.000 lỗi; sự cố 960/12.000 lỗi | Tổng hợp toàn route, chưa phân loại nguyên nhân |
| E02 | Release record và route metrics theo version | v2.8 nhận 20% traffic từ 09:56; sau 10:02 cả v2.7 và v2.8 tăng lỗi | Hai nhóm chưa được ghép hoàn toàn theo loại request |
| E03 | Config history và cấu hình hiệu lực của hai nhóm version | 10:01 giảm giới hạn pool client gọi pricing từ 80 xuống 8; áp dụng cả hai version | Cần biết các pod đã nhận cấu hình khi nào |
| E04 | Telemetry chờ pool phía checkout, cùng hai version | p95 chờ pool tăng từ 18 ms lên 640 ms sau 10:01 | Percentile không gắn trực tiếp mọi request lỗi |
| E05 | Telemetry xử lý phía pricing trong vùng đang xét | p95 xử lý tăng từ 45 ms lên 47 ms; không có mức tăng tương ứng phía server | Không bao phủ thời gian trước khi request đến server |
| E06 | Hai trace chậm được giữ lại và có span đo chờ riêng | Trace A: client 850 ms, chờ pool 710 ms; trace B: client 910 ms, chờ pool 770 ms | Hai request giúp xem cơ chế, không đại diện toàn traffic |
| E07 | Mẫu 12 trace được chọn để điều tra | 10 trace chậm; 2 trace không có đủ span phía dependency | Cách chọn ưu tiên request chậm |
| E08 | Kết quả canary giả lập 10:18–10:21 | Nhóm khôi phục pool 80 có 14/2.000 lỗi; nhóm pool 8 có 156/2.000 lỗi | Cần đối chiếu traffic mix và thay đổi đồng thời |
| E09 | Route metrics 10:21–10:36 sau khi khôi phục rộng | 84/12.000 lỗi, tương đương 0,7%; chờ pool giảm | Cần xác nhận các vùng khác và lỗi còn lại |

Các số đo p95 trong bảng là những thống kê riêng. E06 cung cấp ví dụ trên request cụ thể; không dùng hiệu hai p95 trong E04 và E05 để tính thời gian của một request tưởng tượng.

Trong hồ sơ thật, mỗi E cần URL, query và người xác minh. Bảng trên dùng dữ liệu dựng sẵn nên không có URL dẫn tới tài khoản Datadog.

## 12. Đối chiếu các giả thuyết với sổ bằng chứng

### Giả thuyết H1: chỉ code v2.8 gây lỗi

E02 làm yếu cách phát biểu “chỉ v2.8”, vì v2.7 cũng tăng lỗi cùng giai đoạn. Tuy nhiên, còn khả năng version mới tạo áp lực lên tài nguyên dùng chung rồi ảnh hưởng version cũ. Muốn đánh giá khả năng đó, cần đối chiếu tải, đường gọi và tài nguyên chung; không loại bỏ mọi vai trò của deploy chỉ vì version cũ cũng có lỗi.

Cách ghi phù hợp: “Bằng chứng hiện tại mâu thuẫn với giả thuyết lỗi chỉ nằm trong request chạy v2.8. Vai trò gián tiếp của deploy chưa được xác định.”

### Giả thuyết H2: pricing xử lý chậm ở server

E05 không cho thấy mức tăng latency phía server tương ứng với latency nhìn từ client. E06 đặt phần lớn thời gian của hai request mẫu vào chờ pool phía checkout. Hai quan sát này làm giảm sức hỗ trợ cho việc quy toàn bộ sự cố cho xử lý server.

Giới hạn vẫn cần ghi: E05 không đo giai đoạn request chưa đến server; E06 chỉ có hai request. Không dùng chúng để kết luận pricing chưa từng chậm ở bất kỳ thời điểm hoặc vùng nào.

### Giả thuyết H3: pool giảm gây hàng đợi ở checkout

E03 cho biết có thay đổi cấu hình trước khi lỗi tăng, E04 cho thấy chờ pool tăng và E06 minh họa cơ chế trên request. E08 bổ sung quan sát sau can thiệp: khôi phục pool đi cùng tỷ lệ lỗi thấp hơn trong nhóm canary. E09 cho thấy cải thiện sau khi khôi phục rộng.

Chuỗi này hỗ trợ H3 mạnh hơn việc chỉ có hai sự kiện gần nhau. Nhưng cần xác nhận config hiệu lực trên các pod, tính tương đương nhóm canary và thay đổi đồng thời. Kết luận nên phản ánh những điều kiện đó.

| Nhận định ban đầu | Kết quả đánh giá trong bài |
| --- | --- |
| “v2.8 là nơi duy nhất gây lỗi” | Mâu thuẫn với E02; còn khả năng tác động gián tiếp |
| “server pricing chậm tương ứng” | Chưa được E05 hỗ trợ; E06 hướng sang chờ client |
| “pool client là ứng viên chính” | Được E03, E04, E06, E08 và E09 hỗ trợ |
| “restart checkout sẽ giải quyết” | Chưa có bằng chứng riêng cho hiệu quả restart |
| “sự cố đã hết hoàn toàn” | E09 cho thấy giảm tác động; vẫn cần xem lỗi còn lại và phạm vi khác |

Một kết luận tạm có thể viết:

```text
Trong checkout-api/prod/ap-southeast-1, giới hạn pool client
giảm từ 80 xuống 8 là ứng viên nguyên nhân được hỗ trợ mạnh nhất.
Dữ liệu cấu hình, chờ pool và hai trace phù hợp với cơ chế request
xếp hàng trước khi gọi pricing. Kết quả sau khôi phục cũng phù hợp.

Chưa xác nhận vai trò gián tiếp của deploy v2.8, mức bao phủ ngoài
region này và nguyên nhân phần lỗi còn lại. Cần đối chiếu pod nhận
config, traffic mix canary và lịch thay đổi đồng thời.
```

Đoạn kết luận cho người tiếp nhận biết cả hướng điều tra chính lẫn điều chưa được xác định.

## 13. Hỏi tiếp để làm rõ bằng chứng

Chat trong trang điều tra chạy bằng Bits Chat. Tài liệu nêu yêu cầu **Bits Chat Access**, cùng quyền xem điều tra phù hợp; quyền viết điều tra không bắt buộc để chat. Tin nhắn được tính là sử dụng Bits Chat. Chat có thể dùng chi tiết cuộc điều tra, telemetry, thông tin incident, service và tài liệu được hỗ trợ. [Chat với Bits Investigation](https://docs.datadoghq.com/bits_ai/bits_investigation/chat_bits_investigation/)

Các câu hỏi tự soạn sau giúp làm rõ điều tra giả lập:

```text
1. Với nhận định "pricing server chậm", hãy chỉ rõ bằng chứng phía
   server và phân biệt nó với thời gian phía client.

2. E02 cho thấy cả version cũ và mới tăng lỗi. Giả thuyết chỉ lỗi ở
   v2.8 cần sửa như thế nào? Còn cách giải thích gián tiếp nào?

3. Trong các truy vấn bạn đã dùng, truy vấn nào mở rộng sang region
   khác hoặc bỏ filter route? Hãy nêu lý do.

4. Không có span dependency ở hai trace nghĩa là chưa quan sát được
   điều gì? Những nguyên nhân thiếu dữ liệu nào cần kiểm tra?

5. Kết luận sẽ thay đổi như thế nào nếu nhóm canary có traffic mix
   khác nhóm đối chiếu?

6. Hãy liệt kê bằng chứng có thể bác bỏ giả thuyết pool client.
   Ưu tiên các kiểm tra ít gây thay đổi hệ thống.
```

Đừng đánh giá câu trả lời chỉ qua việc có nhắc lại các từ trong câu hỏi. Mở đường dẫn, xem truy vấn có đúng và xác nhận dữ liệu có hỗ trợ phần giải thích. Một lần hỏi thêm có thể tạo ra phát hiện mới, nhưng phát hiện đó vẫn cần được đưa vào sổ bằng chứng.

Nếu câu trả lời mới khác câu trả lời trước, giữ dấu vết phiên bản: phát biểu nào được sửa, bằng chứng nào làm thay đổi và quyết định nào bị ảnh hưởng. Sự thay đổi kết luận có thể là tiến bộ khi có dữ liệu mới.

## 14. Làm gì khi chưa đủ dữ liệu để kết luận

Một cuộc điều tra chưa đi đến kết luận vẫn có thể tạo giá trị nếu chỉ rõ điều đã loại trừ và dữ liệu cần bổ sung. Đừng ép mọi câu hỏi phải có một nguyên nhân duy nhất khi phạm vi quan sát còn thiếu.

Phân biệt các tình huống sau:

| Tình huống | Cách diễn đạt phù hợp | Bước tiếp theo |
| --- | --- | --- |
| Truy vấn đúng, nguồn đầy đủ, không có sự kiện khớp | Không thấy sự kiện theo điều kiện và thời gian đã ghi | Đánh giá điều kiện đó có kiểm tra đúng giả thuyết không |
| Query sai tên service hoặc env | Chưa kiểm tra được giả thuyết do phạm vi sai | Sửa mapping rồi chạy lại |
| Không truy cập được nguồn | Chưa quan sát nguồn này do quyền hoặc kết nối | Nhờ người có trách nhiệm xác nhận truy cập |
| Trace thiếu span | Chưa phân rã được đoạn thời gian thiếu | Kiểm tra instrumentation và nguồn bổ sung |
| Hai nguồn không khớp | Chưa giải thích được chênh lệch | So sánh định nghĩa, thời gian, sampling và filter |
| Chỉ có một request mẫu | Có ví dụ cho cơ chế ở request này | Tìm thêm nguồn phù hợp để đánh giá mức phổ biến |
| Sau can thiệp có cải thiện | Quan sát phù hợp với giả thuyết | Kiểm tra thay đổi đồng thời và độ bền của cải thiện |

Một ghi chú “cần thêm dữ liệu” nên kèm kế hoạch cụ thể:

```text
Khoảng trống: Chưa biết pod nào nhận config pool=8 trước 10:02 UTC.
Vì sao cần: Phải kiểm tra quan hệ giữa config hiệu lực và nhóm lỗi.
Nguồn cần thêm: Config revision theo pod, timestamp áp dụng,
                  metrics lỗi và chờ pool theo nhóm pod.
Người phụ trách: Chủ sở hữu checkout runtime.
Điều có thể thay đổi kết luận:
- Pod chưa nhận config vẫn chờ pool và lỗi tương tự.
- Pod nhận config không xuất hiện cơ chế dự đoán.
Mốc cập nhật: Sau khi hoàn tất đối chiếu dữ liệu lịch sử.
```

Không phải khoảng trống nào cũng cần tăng thu thập ngay lập tức. Trước hết kiểm tra dữ liệu hiện có, ý nghĩa trường và phạm vi truy vấn. Nếu cần bổ sung instrumentation hoặc retention, chọn câu hỏi cần trả lời, thời hạn thu thập, người phụ trách và lượng dữ liệu dự kiến. Giữ log hoặc trace rộng hơn có thể tăng chi phí và không khôi phục được dữ liệu chưa từng được thu trong quá khứ.

Cũng cần xác định điểm dừng: khi không còn nguồn dữ liệu lịch sử đủ để phân biệt hai giả thuyết, hãy ghi giới hạn đó và thiết kế quan sát cho lần sau. Việc chạy lại cùng câu hỏi trên cùng dữ liệu chưa chắc làm tăng hiểu biết.

## 15. Chuyển phát hiện thành hành động có thể đánh giá

Bits có thể đề xuất xử lý code, triage hoặc hạ tầng. Tài liệu hiện mô tả chế độ khuyến nghị thủ công, hành động có phê duyệt và autonomous remediation trong Preview theo guardrail. Vì vậy cần kiểm tra cấu hình thực tế, tài nguyên và chính sách đang áp dụng trước khi thao tác. Tài liệu cũng có bước **Verify Resolution**; cửa sổ monitor có thể vẫn chứa lỗi trước xử lý khiến kết quả chưa phục hồi ngay. [Bits Remediation](https://docs.datadoghq.com/bits_ai/bits_remediation/)

Trong tình huống học tập, cần tách hai quyết định:

| Quyết định | Đầu vào chính | Ví dụ |
| --- | --- | --- |
| Làm gì để giảm tác động hiện tại? | Tác động, khả năng phục hồi, rủi ro và tính đảo ngược | Khôi phục pool đã biết phù hợp trên phạm vi canary |
| Làm gì để ngăn tái diễn? | Cơ chế đã được kiểm chứng và điều kiện gây lỗi | Kiểm tra config, thử tải và quy trình triển khai |

Một restart có thể làm hàng đợi tạm giảm rồi lỗi quay lại nếu config vẫn là 8. Việc tình trạng đỡ hơn sau restart chưa chứng minh restart xử lý được nguyên nhân bền vững. Đánh giá đề xuất theo dự đoán: hành động này thay đổi yếu tố nào và vì sao điều đó phải làm tín hiệu cụ thể cải thiện?

Mẫu quyết định tự soạn, chỉ dùng để phân tích bài tập:

```text
Mục tiêu: Giảm timeout của POST /orders.
Hành động ứng viên: Khôi phục pool từ 8 về 80 trên nhóm canary.
Căn cứ: E03, E04, E06.
Điều kiện trước:
- Xác nhận dependency chịu được số kết nối dự kiến.
- Xác nhận đúng service, env, region, nhóm tài nguyên.
- Có người chịu trách nhiệm và cách quay lại nếu xấu đi.

Dự đoán:
- Chờ pool giảm.
- Tỷ lệ lỗi và latency của route cải thiện.
- Không xuất hiện áp lực kết nối quá mức ở pricing.

Xác nhận:
- So sánh cùng loại request và cửa sổ đủ dài.
- Theo dõi cả client lẫn dependency.
- Ghi thay đổi đồng thời.
- Kiểm tra lỗi còn lại và các nhóm ngoài canary.

Điều kiện dừng hoặc quay lại:
- Dependency có dấu hiệu quá tải.
- Tỷ lệ lỗi xấu đi hoặc phạm vi tác động mở rộng.
```

Mẫu không phải lệnh thực thi. Khi dùng tài khoản thật, quyết định áp dụng phải gắn với quy trình vận hành, quyền và chính sách hiện hành.

Sau xử lý, phân biệt “lệnh chạy thành công”, “cấu hình hiệu lực”, “triệu chứng giảm” và “đạt điều kiện phục hồi”. Đây là bốn việc có thể xảy ra ở bốn thời điểm khác nhau. Đánh dấu hoàn tất hành động chỉ dựa trên exit code sẽ bỏ qua việc hệ thống thực sự có cải thiện hay chưa.

Với E09, có thể báo tỷ lệ lỗi giảm từ 8,0% xuống 0,7% trong vùng được đo. Baseline là 0,5%, nên cần xem phần lỗi còn lại và thời gian quan sát trước khi tuyên bố trở về bình thường hoàn toàn.

## 16. Cải thiện ngữ cảnh và phản hồi cho lần sau

Tài liệu Datadog nêu ba nguồn kiến thức: runbook, `bits.md` và feedback/memories. `bits.md` được quản lý tại **Bits Investigation > Settings > Bits.md**, có lựa chọn phạm vi áp dụng cho Investigations và Chat. Những kết luận và phản hồi từ điều tra trước có thể được dùng làm memory; người dùng có thể xem và xóa memories trong Monitor Management. [Knowledge Sources](https://docs.datadoghq.com/bits_ai/bits_investigation/knowledge_sources/)

Datadog khuyến nghị quy tắc cụ thể về mapping tên, nguồn telemetry và runbook; phản hồi nên chỉ rõ điều đúng hoặc sai cùng bằng chứng. Có thể dùng Bits Chat kiểm tra ngữ cảnh đã cập nhật rồi chạy lại một điều tra đã biết để đánh giá tác động. [Improve Bits Investigation Accuracy](https://docs.datadoghq.com/bits_ai/bits_investigation/improve_accuracy/)

Ví dụ nội dung ngữ cảnh do bài học tự soạn, cần được chủ hệ thống xác nhận trước khi dùng:

```markdown
## Mapping phục vụ điều tra checkout
- Tên canonical: checkout-api.
- Monitor dùng service:checkout_api.
- APM và logs dùng service:checkout-api.
- Khi chuyển nguồn, ghi rõ mapping được áp dụng.

## Diễn giải số đo
- client_total_ms gồm cả thời gian chờ pool phía client.
- pricing_server_ms chỉ đo từ lúc server nhận request.
- Chênh lệch hai thống kê percentile không phải thời gian một request.

## Điều tra pool
- Đối chiếu config hiệu lực theo pod trước khi suy từ config history.
- So sánh lỗi và chờ pool theo version, region và nhóm config.
- Nếu thiếu span chờ, ghi giới hạn quan sát.
```

Đây là ví dụ tài liệu; bài học không yêu cầu tạo file cấu hình trong hệ thống thật.

Phản hồi kém hữu ích:

```text
Kết luận sai. Lần sau đừng nói database.
```

Phản hồi rõ hơn cho tình huống giả lập:

```text
Nhận định pricing server là nguyên nhân chính chưa được hỗ trợ.
E05 cho thấy server latency không tăng tương ứng. E03 và E04
cho thấy pool client giảm và thời gian chờ tăng ở cả v2.7 lẫn v2.8.
E06 minh họa chờ pool trên hai request; E08 và E09 phù hợp
với cải thiện sau khôi phục.

Lần sau hãy tách thời gian client, chờ pool và xử lý server,
đồng thời kiểm tra config hiệu lực. Vai trò gián tiếp của deploy
và tác động ngoài region này vẫn chưa xác định.
```

Nếu nguyên nhân cuối cùng chưa được xác nhận, hãy phản hồi như một hiệu chỉnh có giới hạn. Tránh biến một giả thuyết đang điều tra thành “sự thật đã biết” cho lần sau. Memory cũ cũng cần đánh giá lại khi kiến trúc, tên service hoặc cấu hình đã thay đổi.

## 17. Quản lý việc sử dụng và đánh giá hiệu quả

Gỡ quyền người dùng không tự dừng các cuộc điều tra tự động đã bật trên monitor. Muốn dừng, cần kiểm tra cấu hình Auto-Investigate hoặc điều khiển tổ chức được mô tả trong tài liệu. Audit Trail có các sự kiện liên quan đến việc khởi chạy thủ công, thực thi tool và thay đổi cấu hình điều tra. [Điều khiển sử dụng](https://docs.datadoghq.com/bits_ai/bits_investigation/configure/)

Trong một nhóm vận hành, nên theo dõi các câu hỏi sau:

- Cuộc điều tra nào trả lời được câu hỏi đang cần?
- Kết luận nào đã được người phụ trách xác minh bằng dữ liệu?
- Bao nhiêu lần phải sửa phạm vi vì thiếu tag hoặc mapping?
- Nguồn nào thường không truy cập được hoặc không đủ dữ liệu?
- Khuyến nghị nào dẫn tới giảm tác động sau khi được áp dụng?
- Chi phí phát sinh từ điều tra, chat và việc bổ sung telemetry là bao nhiêu?

Thời gian có kết luận ngắn là một chỉ số hữu ích, nhưng chưa đủ đánh giá độ đúng. Một kết luận nhanh mà quy nhầm dependency có thể khiến xử lý kéo dài. Khi so sánh hiệu quả giữa các giai đoạn, xem cả độ khó sự cố, lượng ngữ cảnh và thay đổi instrumentation.

Có thể dùng mẫu ghi nhận nội bộ:

| Mục theo dõi | Ví dụ trong bài tập |
| --- | --- |
| Câu hỏi cần trả lời | Vì sao POST /orders tăng lỗi? |
| Thời gian có hướng điều tra | Khi đã xác định chờ pool là ứng viên |
| Thời gian xác minh | Khi đối chiếu config, metrics và trace |
| Điều chỉnh của người trực | Bỏ suy luận server chậm chỉ từ client span |
| Dữ liệu bổ sung | Config hiệu lực theo pod |
| Kết quả vận hành | Tỷ lệ lỗi giảm trong phạm vi đã đo |
| Khoảng trống còn lại | Ngoài region, traffic mix, lỗi còn dư |

Bảng này giúp xem hoạt động AI có hỗ trợ quyết định thực tế hay chỉ tạo thêm văn bản. Không cần tăng số cuộc điều tra để cải thiện chỉ số nếu nguyên nhân khó khăn nằm ở dữ liệu đầu vào.

## 18. Bài thực hành và hồ sơ bàn giao

### Phần A: Đánh giá kết luận được cung cấp

Dùng E01–E09 để lập một hồ sơ gồm:

1. Phạm vi và triệu chứng chính.
2. Ba giả thuyết H1, H2, H3.
3. Bằng chứng hỗ trợ, mâu thuẫn và còn thiếu cho từng giả thuyết.
4. Kết luận hiện tại với mức khẳng định phù hợp.
5. Một bước kiểm tra tiếp theo và một hành động giảm tác động ứng viên.
6. Cách xác nhận hành động có hiệu quả.

Không cần tài khoản Datadog để hoàn thành phần này. Khi có môi trường thực hành được phép sử dụng, áp dụng cùng cách ghi với dữ liệu thật và liên kết thật.

### Phần B: Phát hiện lỗi suy luận

Giải thích vấn đề của từng câu:

| Câu cần đánh giá | Hướng trả lời |
| --- | --- |
| “10/12 trace chậm nghĩa là 83,3% traffic chậm” | Tập trace được chọn ưu tiên latency cao; không có cơ sở đại diện toàn traffic |
| “Không mở được trace ID nên log correlation cấu hình sai” | Trace có thể không được ingest hoặc retain; cần kiểm tra nguồn |
| “Deploy gần thời điểm lỗi nên rollback chắc chắn là đúng” | Cần kiểm tra phạm vi, cơ chế và các thay đổi đồng thời |
| “Pricing p95 ổn nên dependency không thể liên quan” | Số đo có phạm vi và giới hạn; có thể không đo phần chờ trước server |
| “Canary tốt lên chứng minh mọi vùng đã phục hồi” | Canary chỉ cung cấp quan sát cho nhóm và thời gian được đo |
| “Hệ thống đỡ sau restart nên đã sửa nguyên nhân” | Cần kiểm tra cấu hình còn hiệu lực, độ bền và cơ chế lỗi |
| “Kết luận có nhiều liên kết nên có thể phê duyệt ngay” | Phải mở nguồn, xác nhận phạm vi và nội dung thực sự hỗ trợ |

### Phần C: Bàn giao cho ca trực sau

Mẫu hồ sơ tự soạn:

```text
CÂU HỎI
Vì sao POST /orders của checkout-api tăng lỗi?

PHẠM VI
prod / ap-southeast-1
Baseline: 2026-11-25 09:45–10:00 UTC
Sự cố:   2026-11-25 10:00–10:15 UTC
Sau xử lý giả lập: 10:21–10:36 UTC

QUAN SÁT ĐÃ KIỂM TRA
E01: Tỷ lệ lỗi 0,5% → 8,0%.
E03: Giới hạn pool 80 → 8 trước lúc triệu chứng tăng.
E04: Chờ pool tăng ở hai version.
E06: Hai request mẫu có phần chờ pool lớn.
E09: Sau khôi phục, lỗi còn 0,7% trong phạm vi đo.

NHẬN ĐỊNH HIỆN TẠI
Pool client giảm là ứng viên nguyên nhân được hỗ trợ mạnh nhất.
Dữ liệu chưa hỗ trợ việc quy toàn bộ lỗi cho server pricing.

GIỚI HẠN
Chưa kiểm tra đầy đủ config hiệu lực theo pod.
Canary cần đối chiếu traffic mix và thay đổi đồng thời.
Chưa xác nhận ngoài region và nguyên nhân phần lỗi còn lại.

VIỆC TIẾP THEO
Chủ checkout runtime đối chiếu config revision theo pod.
Chủ service xem lỗi còn lại sau 10:21 UTC.
Người trực kiểm tra các region khác trước khi cập nhật phạm vi phục hồi.

LIÊN KẾT
Trong hồ sơ thật: URL cuộc điều tra, monitor, queries và trace.
Trong bài này: dùng mã E vì dữ liệu hoàn toàn giả lập.

LỊCH SỬ KẾT LUẬN
Ban đầu: nghi deploy làm pricing server chậm.
Sau đối chiếu: ưu tiên giả thuyết pool client.
Lý do sửa: E02, E03, E04, E05 và E06.
```

Một người tiếp nhận đạt yêu cầu khi có thể chỉ ra dữ liệu nào hỗ trợ kết luận, điều gì có thể làm kết luận thay đổi và ai đang phụ trách phần việc còn lại.

## 19. Tài liệu để đối chiếu khi thực hành

Các trang chính thức dưới đây phục vụ kiểm tra tính năng và cách điều tra; chúng không xác nhận dữ liệu giả lập của bài:

- [Bits Investigation](https://docs.datadoghq.com/bits_ai/bits_investigation/): khái niệm và phạm vi sản phẩm.
- [Investigate Issues](https://docs.datadoghq.com/bits_ai/bits_investigation/investigate_issues/): khởi chạy và đọc quá trình điều tra.
- [Integrations and Settings](https://docs.datadoghq.com/bits_ai/bits_investigation/configure/): quyền, integrations và giới hạn sử dụng.
- [Chat with Bits Investigation](https://docs.datadoghq.com/bits_ai/bits_investigation/chat_bits_investigation/): hỏi tiếp trong ngữ cảnh điều tra.
- [Knowledge Sources](https://docs.datadoghq.com/bits_ai/bits_investigation/knowledge_sources/): runbook, ngữ cảnh và memories.
- [Improve Bits Investigation Accuracy](https://docs.datadoghq.com/bits_ai/bits_investigation/improve_accuracy/): cải thiện dữ liệu và phản hồi.
- [Bits Remediation](https://docs.datadoghq.com/bits_ai/bits_remediation/): đề xuất xử lý, chế độ hành động và xác nhận.
- [Trace Retention](https://docs.datadoghq.com/tracing/trace_pipeline/trace_retention/): giới hạn của dữ liệu trace tìm kiếm được.
- [Correlate Logs and Traces](https://docs.datadoghq.com/tracing/other_telemetry/connect_logs_and_traces/): liên kết tín hiệu và trường hợp trace bị thiếu.
- [Google SRE: Effective Troubleshooting](https://sre.google/sre-book/effective-troubleshooting/): giả thuyết, kiểm chứng và giảm tác động.

Khi rời cuộc điều tra, hãy lưu câu hỏi đã trả lời, bằng chứng đã kiểm tra, giới hạn còn lại và bước tiếp theo có người chịu trách nhiệm.
