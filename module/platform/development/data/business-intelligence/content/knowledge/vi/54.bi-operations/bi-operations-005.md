# Khôi phục dịch vụ, hiệu chỉnh dữ liệu và thông báo phạm vi ảnh hưởng

## Mục tiêu bài học

Sự cố BI có thể khiến dashboard không truy cập được, refresh thất bại, dữ liệu bị thiếu hoặc trùng, KPI sai hay một nhóm người dùng nhìn thấy phạm vi dữ liệu không đúng. Việc khôi phục cần xử lý đồng thời hai câu hỏi: dịch vụ đã hoạt động trở lại chưa và dữ liệu được công bố có còn chính xác không. Một dashboard tải được không đồng nghĩa số liệu đã được sửa; một batch chạy thành công cũng không chứng minh các báo cáo downstream đã nhận dữ liệu đúng.

Bài học này hướng dẫn **khôi phục dịch vụ, hiệu chỉnh dữ liệu và thông báo phạm vi ảnh hưởng** theo quy trình quản lý sự cố BI. Bạn sẽ phân loại mức độ nghiêm trọng, xác định phạm vi ảnh hưởng, cô lập nguyên nhân, khôi phục nền tảng hoặc pipeline, hiệu chỉnh và nạp bù dữ liệu an toàn, đối soát kết quả, kiểm tra báo cáo phụ thuộc, thông báo cho người dùng và tổ chức review sau sự cố.

Sau bài học, bạn có thể:

- Phân biệt incident dịch vụ, incident dữ liệu và incident bảo mật.
- Đánh giá mức độ nghiêm trọng theo tác động nghiệp vụ, phạm vi và thời gian.
- Xác định dashboard, KPI, dataset, kỳ dữ liệu và nhóm người dùng bị ảnh hưởng.
- Thiết lập incident owner, technical lead, data owner và communications owner.
- Bảo toàn bằng chứng và kiểm soát thay đổi trong lúc điều tra.
- Khôi phục kết nối, gateway, pipeline, semantic model và dashboard.
- Phân biệt restart, retry, rollback, replay, backfill và restatement.
- Hiệu chỉnh dữ liệu qua staging, deduplication, idempotent load và kiểm soát phạm vi.
- Đối soát row count, key, tổng measure, freshness và downstream result.
- Quyết định khi nào có thể cung cấp workaround hoặc dữ liệu tạm thời.
- Thông báo đúng người, đúng mức độ và đúng trạng thái sự cố.
- Đóng incident bằng bằng chứng phục hồi và lập hành động phòng ngừa.

Bài thuộc chương **Vận hành** của module **BUSINESS_INTELLIGENCE**: xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh, chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật báo cáo.

> **Tình huống minh họa:** Dashboard Sales Operations không cập nhật sau lần thay đổi schema ở nguồn Orders. Batch ngày 15/12 nạp thiếu 120 dòng đơn hàng. Dashboard vẫn mở được nhưng Net Revenue thấp hơn nguồn đối soát 1,7 triệu đồng. Nhóm BI cần phục hồi pipeline, nạp bù đúng phạm vi, xác minh các KPI liên quan và thông báo cho Sales, Finance cùng người dùng báo cáo.

## 1. Hai mục tiêu khôi phục cần theo dõi riêng

### 1.1. Khôi phục dịch vụ

Service recovery đưa hệ thống trở lại trạng thái có thể sử dụng:

- Người dùng truy cập được report/workspace.
- Connector và gateway hoạt động.
- Pipeline và refresh chạy được.
- Semantic model hoặc extract truy vấn được.
- Quyền truy cập và RLS hoạt động đúng.
- Dashboard tải và tương tác được.

### 1.2. Khôi phục tính đúng của dữ liệu

Data recovery đưa dữ liệu và KPI về trạng thái đúng:

- Dữ liệu thiếu được nạp bù.
- Dữ liệu trùng được xử lý theo quy tắc đã duyệt.
- Mapping hoặc transformation sai được sửa.
- Các partition/kỳ bị ảnh hưởng được tính lại.
- Metric và report downstream được refresh.
- Kết quả được đối soát với nguồn chuẩn.

Hai mục tiêu này có thể hoàn thành ở thời điểm khác nhau. Ví dụ dashboard có thể truy cập lại sau 20 phút, nhưng việc backfill và đối soát cần thêm 2 giờ. Trong thời gian đó phải thông báo rằng dịch vụ đã hoạt động nhưng dữ liệu của kỳ bị ảnh hưởng chưa được xác nhận.

### 1.3. Không tuyên bố phục hồi quá sớm

Không đóng incident chỉ vì:

- Job mới nhất báo SUCCESS.
- Dashboard mở được.
- Một visual hiển thị dữ liệu.
- Người báo lỗi không còn thấy lỗi.
- Tổng số dòng tăng trở lại.

Cần kiểm tra phạm vi, watermark, chất lượng, KPI, quyền, cache và downstream dependencies theo mức độ ảnh hưởng.

## 2. Phân loại sự cố BI

### 2.1. Các nhóm sự cố

| Nhóm | Ví dụ | Tác động thường gặp |
|---|---|---|
| Availability | BI service không truy cập được | Người dùng không mở report |
| Connectivity | Credential hết hạn, gateway offline | Query hoặc refresh thất bại |
| Pipeline | Job lỗi, dependency chưa chạy | Dữ liệu mới không được nạp |
| Data quality | Thiếu dòng, duplicate, mapping sai | KPI sai hoặc không đầy đủ |
| Semantic/model | Relationship hoặc measure sai | Tổng, subtotal hoặc filter sai |
| Performance | Query timeout, dashboard quá chậm | Người dùng không thể hoàn thành tác vụ |
| Security | RLS sai, quyền mở rộng, credential bị lộ | Lộ dữ liệu hoặc truy cập trái phép |
| Delivery | Subscription, export hoặc embed lỗi | Người nhận không có báo cáo đúng hạn |

Một incident có thể thuộc nhiều nhóm. Ví dụ credential hết hạn gây refresh failure, sau đó dashboard trở nên stale và ảnh hưởng quyết định kinh doanh.

### 2.2. Severity theo tác động

Có thể dùng ma trận tham khảo:

| Mức | Mô tả | Ví dụ |
|---|---|---|
| P1 / Critical | Dữ liệu nhạy cảm bị lộ, KPI điều hành sai diện rộng hoặc dịch vụ trọng yếu ngừng | RLS bị bỏ qua; Finance report công bố sai số trọng yếu |
| P2 / High | Dashboard hoặc pipeline quan trọng không đáp ứng SLA, nhiều nhóm bị ảnh hưởng | Sales dashboard stale trong giờ họp điều hành |
| P3 / Medium | Một report hoặc một nhóm nhỏ gặp lỗi, có workaround | Một trang drill-through lỗi nhưng KPI tổng vẫn dùng được |
| P4 / Low | Lỗi trình bày hoặc yêu cầu cải tiến không cản trở quyết định | Nhãn chart sai nhưng dữ liệu và KPI đúng |

Severity phải dựa trên tác động thực tế, không chỉ số lượng ticket. Một sự cố chỉ ảnh hưởng một người nhưng làm lộ dữ liệu Restricted vẫn có thể là P1.

### 2.3. Khi nào phải nâng mức

Nâng severity khi:

- Phạm vi người dùng tăng.
- Sự cố lan sang dashboard hoặc domain khác.
- Dữ liệu đã được dùng trong quyết định quan trọng.
- Có dấu hiệu truy cập trái phép hoặc lộ dữ liệu.
- Không có workaround an toàn.
- Thời gian khôi phục dự kiến vượt SLA hoặc deadline nghiệp vụ.

Ghi lại thời điểm và lý do thay đổi severity.

## 3. Xác định phạm vi ảnh hưởng

### 3.1. Sáu chiều cần kiểm tra

1. **Tài sản:** report, page, visual, semantic model, dataset, pipeline, source.
2. **KPI:** metric nào sai hoặc không cập nhật.
3. **Thời gian:** từ batch, ngày, partition hoặc kỳ nào.
4. **Người dùng:** nhóm, workspace, khu vực hoặc đối tác nào.
5. **Dữ liệu:** loại dữ liệu, mức nhạy cảm và lượng bản ghi.
6. **Quyết định:** cuộc họp, báo cáo gửi đi hoặc quy trình nào đã sử dụng kết quả.

### 3.2. Dependency map

Dùng lineage và dependency inventory để tìm downstream:

- Bảng nguồn.
- Transformation/job.
- Curated table/view.
- Semantic model.
- Dashboard và report.
- Scheduled subscription/export.
- Embedded application.
- File extract hoặc spreadsheet đã tải xuống.

Một dashboard đã được sửa không tự động sửa các file Excel đã tải trước đó hoặc email đã gửi.

### 3.3. Phạm vi dữ liệu

Ghi rõ:

- Ngày bắt đầu và kết thúc bị ảnh hưởng.
- Partition, batch ID hoặc watermark.
- Region, channel hoặc product.
- Số dòng dự kiến và thực tế.
- KPI chênh lệch và mức chênh lệch.
- Những kỳ không bị ảnh hưởng nếu đã xác nhận.

Không mở rộng backfill sang toàn bộ lịch sử nếu chỉ một partition bị lỗi mà chưa đánh giá chi phí và tác động.

### 3.4. Impact register

| Trường | Nội dung cần ghi |
|---|---|
| Incident ID | Mã sự cố |
| Asset | Report/model/dataset/pipeline |
| Impacted period | Kỳ hoặc partition |
| KPI | Metric bị ảnh hưởng |
| Audience | Nhóm người dùng |
| Impact description | Mô tả ảnh hưởng |
| Workaround | Cách dùng tạm an toàn |
| Owner | Người xác nhận |
| Status | Investigating, Mitigating, Recovering, Resolved |

## 4. Vai trò trong xử lý incident

### 4.1. Incident Commander / Incident Owner

Điều phối sự cố, xác nhận severity, phân công việc, duy trì timeline, quyết định escalation và điều phối thông báo. Với incident nhỏ, một người có thể kiêm vai trò khác; với P1/P2 cần tách trách nhiệm rõ hơn.

### 4.2. Technical Lead

Điều tra hệ thống, connector, gateway, pipeline, model và BI platform. Đề xuất phương án khôi phục và cung cấp bằng chứng kỹ thuật.

### 4.3. Data Owner / Business Owner

Xác nhận tác động nghiệp vụ, định nghĩa metric, chấp nhận workaround, xác nhận kết quả đối soát và quyết định khi nào dữ liệu đủ điều kiện sử dụng.

### 4.4. Communications Owner

Soạn và gửi thông báo theo audience, cập nhật trạng thái, ghi nhận kênh hỗ trợ và bảo đảm thông tin nhất quán.

### 4.5. RACI tham khảo

| Hoạt động | Incident Owner | Technical Lead | Data Owner | Communications Owner |
|---|---|---|---|---|
| Phân loại severity | A/R | C | C | I |
| Điều tra kỹ thuật | C | A/R | C | I |
| Xác định KPI bị ảnh hưởng | A | R | R | I |
| Phê duyệt hiệu chỉnh nghiệp vụ | C | R | A | I |
| Khôi phục nền tảng | A | R | C | I |
| Thông báo người dùng | A | C | C | R |
| Xác nhận phục hồi | A | R | R | I |
| Post-incident review | A/R | R | R | C |

A = Accountable, R = Responsible, C = Consulted, I = Informed. Mỗi quyết định quan trọng cần một người accountable rõ ràng.

## 5. Phản ứng ban đầu và cô lập sự cố

### 5.1. Trong giai đoạn đầu

1. Ghi thời điểm phát hiện và người báo.
2. Tạo incident ID.
3. Xác định report, KPI, batch và audience bị ảnh hưởng.
4. Phân loại severity ban đầu.
5. Chỉ định incident owner và technical lead.
6. Lưu log, run ID, query ID và thông báo lỗi.
7. Xác định có cần tạm dừng refresh, schedule hoặc phát hành không.
8. Gửi thông báo ban đầu nếu người dùng đang bị ảnh hưởng.

### 5.2. Bảo toàn bằng chứng

Thu thập:

- Pipeline run history.
- Query/job ID.
- Connector/gateway logs.
- Schema version và deployment record.
- Row counts, watermark và quality test.
- Report version và filter state.
- Audit log nếu có vấn đề bảo mật.
- Thời điểm người dùng quan sát được lỗi.

Không sửa log hoặc xóa dữ liệu lỗi trước khi lưu bằng chứng theo chính sách. Không đưa token, password hoặc dữ liệu cá nhân vào ticket.

### 5.3. Containment

Containment nhằm ngăn tác động lan rộng:

- Tạm dừng schedule gây nạp dữ liệu sai.
- Tắt hoặc gắn cảnh báo cho report có KPI sai.
- Hạn chế export hoặc chia sẻ nếu có nguy cơ lộ dữ liệu.
- Cô lập connector hoặc credential bị nghi ngờ.
- Giữ lại batch lỗi trong vùng quarantine.
- Ngăn downstream job tiếp tục dùng dữ liệu chưa được xác nhận.

Không dừng toàn bộ pipeline nếu có thể cô lập đúng thành phần; nhưng không để dữ liệu chưa kiểm chứng tiếp tục được công bố chỉ để giữ dashboard xanh.

### 5.4. Workaround an toàn

Workaround có thể là:

- Dùng bản snapshot đã được xác nhận gần nhất.
- Chuyển sang report dự phòng.
- Hiển thị banner cảnh báo và ẩn KPI bị ảnh hưởng.
- Tạm ngừng export hoặc scheduled delivery.
- Cung cấp báo cáo thủ công đã được owner đối soát.

Workaround phải ghi rõ phạm vi, timestamp, giới hạn và người phê duyệt. Không dùng file thủ công không rõ nguồn làm số liệu chính thức.

## 6. Khôi phục dịch vụ kỹ thuật

### 6.1. Khôi phục theo lớp

Kiểm tra theo thứ tự dependency:

1. Nguồn dữ liệu có sẵn không?
2. Network, private endpoint hoặc gateway có hoạt động không?
3. Credential, token hoặc certificate còn hợp lệ không?
4. Pipeline/orchestrator có chạy được không?
5. Warehouse và curated table có truy vấn được không?
6. Semantic model/extract/PDT có refresh được không?
7. Dashboard có query và render được không?
8. Viewer permission và RLS có đúng không?

Không chỉ kiểm tra dashboard ở tài khoản administrator; cần kiểm tra bằng role người dùng thực tế.

### 6.2. Retry

Retry phù hợp khi lỗi tạm thời và tác vụ có thể chạy lặp an toàn:

- Timeout ngắn.
- Kết nối tạm thời bị gián đoạn.
- API throttling có retry policy.
- Worker hoặc gateway tạm thời không sẵn sàng.

Trước retry, xác nhận job có idempotent không. Nếu retry có thể nạp trùng, hãy kiểm tra batch ID, deduplication key và trạng thái commit.

### 6.3. Restart

Restart dịch vụ hoặc gateway chỉ nên thực hiện theo runbook và quyền vận hành. Trước restart:

- Xác định workload đang chạy.
- Kiểm tra tác động tới các kết nối khác.
- Ghi lại trạng thái và log.
- Xác nhận có phương án phục hồi nếu restart không thành công.

Restart không sửa lỗi schema, permission hoặc dữ liệu đầu vào sai.

### 6.4. Rollback

Rollback phù hợp khi deployment hoặc thay đổi cấu hình mới gây lỗi. Cần xác định:

- Version tốt gần nhất.
- Thành phần cần rollback: model, report, pipeline hay schema.
- Tương thích giữa version cũ và nguồn hiện tại.
- Ảnh hưởng dữ liệu đã được ghi bởi version mới.
- Người phê duyệt và smoke test sau rollback.

Rollback report không tự đảo ngược dữ liệu đã nạp hoặc thay đổi schema ở warehouse.

### 6.5. Xác nhận service restored

Service được coi là khôi phục khi:

- Kết nối hoạt động.
- Refresh/query thành công.
- Report mở và tương tác được.
- Quyền viewer đúng.
- Không còn lỗi nghiêm trọng.
- Monitoring không ghi nhận tái phát trong khoảng quan sát đã thống nhất.

Trạng thái data correctness cần xác nhận riêng.

## 7. Phân loại cách hiệu chỉnh dữ liệu

### 7.1. Replay

Chạy lại đúng batch hoặc sự kiện đã xử lý trước đó. Dùng khi lỗi nằm ở bước thực thi nhưng dữ liệu nguồn và logic không đổi.

Điều kiện: có batch ID hoặc checkpoint rõ, quy trình replay không tạo duplicate và có thể xác định kết quả trước/sau.

### 7.2. Retry incremental load

Tiếp tục tải dữ liệu từ watermark/checkpoint đã lưu. Cần kiểm tra overlap window, late-arriving records và khả năng đọc lặp.

### 7.3. Backfill

Nạp lại một khoảng thời gian hoặc partition bị thiếu. Dùng khi pipeline bỏ sót dữ liệu hoặc logic đã được sửa và cần tính lại lịch sử.

Backfill phải xác định chính xác phạm vi, dependency và cách thay thế dữ liệu hiện có.

### 7.4. Restatement

Tính lại KPI hoặc báo cáo lịch sử theo định nghĩa mới hoặc dữ liệu đã được hiệu chỉnh. Restatement có thể làm thay đổi số liệu của kỳ đã công bố và cần owner nghiệp vụ phê duyệt.

### 7.5. Targeted correction

Sửa một tập bản ghi cụ thể theo nguồn chuẩn đã xác nhận. Cần audit trail, reason code, người phê duyệt và khả năng truy lại giá trị trước/sau.

### 7.6. So sánh

| Phương án | Khi dùng | Rủi ro chính |
|---|---|---|
| Retry | Lỗi tạm thời, tác vụ chạy lặp an toàn | Nạp trùng nếu không idempotent |
| Replay | Chạy lại batch/event cụ thể | Lặp tác động đã commit |
| Backfill | Thiếu dữ liệu theo kỳ/partition | Ảnh hưởng downstream và chi phí |
| Restatement | Định nghĩa hoặc logic lịch sử thay đổi | Thay đổi báo cáo đã công bố |
| Targeted correction | Một tập record sai đã xác định | Sửa nhầm record hoặc thiếu audit |

Không chọn cách hiệu chỉnh chỉ vì cách đó nhanh. Chọn theo nguyên nhân, phạm vi và quy tắc dữ liệu.

## 8. Quy trình hiệu chỉnh và nạp bù an toàn

### 8.1. Xác định nguồn chuẩn

Trước khi sửa, xác nhận:

- Hệ thống nguồn có phải authoritative source không?
- Bản ghi nào là đúng?
- Có source transaction ID hoặc business key không?
- Dữ liệu đã được cập nhật ở upstream chưa?
- Có sự kiện đến muộn hoặc correction record không?
- Metric policy có yêu cầu restatement không?

Không lấy dashboard đang sai làm nguồn để sửa chính dashboard.

### 8.2. Tạo staging và giữ dấu vết

Nạp dữ liệu hiệu chỉnh vào staging/quarantine với metadata:

- Incident ID.
- Source batch ID.
- Load timestamp.
- Correction reason.
- Source record key.
- Original value và corrected value nếu được phép lưu.
- Người tạo và người duyệt.
- Logic/version dùng để xử lý.

Giữ dữ liệu gốc hoặc snapshot theo chính sách retention để có thể đối chiếu.

### 8.3. Kiểm tra trước khi merge

- Số dòng staging có nằm trong phạm vi dự kiến?
- Business key có NULL hoặc duplicate không?
- Record có thuộc partition cần sửa không?
- Có giá trị ngoài miền hợp lệ không?
- Có foreign key mồ côi không?
- Tổng amount và quantity có hợp lý không?
- Có bản ghi mới hơn đã được nạp vào target chưa?
- Logic deduplication có deterministic không?

Nếu staging chứa nhiều phiên bản cho cùng key, phải có quy tắc chọn phiên bản dựa trên source sequence, event version hoặc updated timestamp đáng tin cậy.

### 8.4. Idempotency

Một tác vụ idempotent có thể chạy lại mà không tạo thêm tác động ngoài ý muốn. Trong data pipeline, cần xác định:

- Natural/business key hoặc event ID.
- Batch ID/checkpoint.
- Quy tắc upsert.
- Quy tắc deduplication.
- Cách xử lý late-arriving updates.
- Cách đánh dấu batch đã commit.

Không dùng row number tạm thời hoặc timestamp load làm business key nếu chúng thay đổi giữa các lần chạy.

### 8.5. Ví dụ MERGE minh họa

Đoạn SQL sau chỉ minh họa ý tưởng upsert theo khóa dòng đơn hàng. Cú pháp MERGE và transaction cần điều chỉnh theo warehouse cụ thể:

~~~sql
BEGIN TRANSACTION;

MERGE INTO curated.order_lines AS target
USING staging.order_lines_correction AS source
  ON target.order_id = source.order_id
 AND target.line_id = source.line_id
WHEN MATCHED THEN
  UPDATE SET
    target.quantity = source.quantity,
    target.net_amount = source.net_amount,
    target.source_updated_at = source.source_updated_at
WHEN NOT MATCHED THEN
  INSERT (
    order_id,
    line_id,
    quantity,
    net_amount,
    source_updated_at
  )
  VALUES (
    source.order_id,
    source.line_id,
    source.quantity,
    source.net_amount,
    source.source_updated_at
  );

COMMIT;
~~~

Trước khi thực hiện, phải xác nhận staging đã duy nhất theo khóa, phạm vi chỉ gồm record được duyệt và warehouse hỗ trợ transaction theo cách đang dùng. Một số nền tảng có semantics khác với ví dụ này.

### 8.6. Không xóa hoặc ghi đè diện rộng theo phỏng đoán

Tránh:

- Xóa cả partition khi chưa có snapshot và phạm vi phục hồi.
- Chạy full refresh khi chỉ một batch bị lỗi mà chưa đánh giá tác động.
- Ghi đè target từ staging chưa deduplicate.
- Chạy backfill đồng thời với pipeline incremental nếu chưa có cơ chế khóa/điều phối.
- Thay đổi metric và dữ liệu cùng lúc khiến không thể xác định nguồn chênh lệch.

Nếu cần rebuild partition, dùng quy trình có backup/snapshot, phạm vi được phê duyệt, kiểm tra trước/sau và rollback plan.

## 9. Đối soát sau hiệu chỉnh

### 9.1. Các lớp đối soát

1. **Row count:** số dòng nguồn, staging và target.
2. **Key integrity:** duplicate, NULL và orphan keys.
3. **Measure totals:** quantity, gross, discount, refund, net amount.
4. **Time coverage:** min/max date và watermark.
5. **Distribution:** phân bố theo Region, Channel, Status.
6. **Business rules:** trạng thái, currency, cancellation và refund.
7. **Downstream:** semantic model, dashboard, extract và scheduled report.

### 9.2. So sánh theo cùng grain

Không so tổng doanh thu toàn tháng với tổng của một ngày. Không so target tháng với revenue ở grain order line nếu chưa tổng hợp về cùng grain.

Chốt grain, filter, date basis, currency và timezone trước khi so sánh.

### 9.3. Ví dụ kiểm tra tổng

~~~sql
SELECT
  COUNT(*) AS row_count,
  COUNT(DISTINCT order_id) AS order_count,
  SUM(quantity) AS total_quantity,
  SUM(net_amount) AS net_revenue
FROM curated.order_lines
WHERE order_date >= DATE '2026-12-15'
  AND order_date < DATE '2026-12-16';
~~~

Chạy cùng điều kiện ở nguồn chuẩn và target đã hiệu chỉnh. So sánh các tổng và điều tra sai khác; không chỉ nhìn một con số tổng nếu có thể triệt tiêu giữa các nhóm.

### 9.4. Kiểm tra theo dimension

Đối chiếu theo Region, Channel, Status và ngày để phát hiện sai lệch cục bộ. Tổng toàn hệ thống có thể khớp trong khi một Region bị thiếu và Region khác bị thừa.

### 9.5. Reconciliation tolerance

Nếu tổ chức cho phép sai số do rounding, currency conversion hoặc timing, ghi tolerance và lý do. Không tự đặt sai số sau khi thấy kết quả không khớp.

Với số liệu tài chính, tolerance và người chấp nhận phải theo chính sách Finance.

## 10. Khôi phục downstream và làm mới báo cáo

### 10.1. Thứ tự phục hồi

Sau khi dữ liệu nguồn và curated layer đã đúng:

1. Chạy quality checks.
2. Cập nhật semantic model hoặc extract.
3. Rebuild aggregate/materialized view/PDT nếu phụ thuộc.
4. Refresh dashboard cache theo cơ chế nền tảng.
5. Chạy lại scheduled delivery nếu cần.
6. Kiểm tra embedded report và export.
7. Đối soát KPI trên report.
8. Xác nhận freshness metadata.

Thứ tự chính xác phụ thuộc dependency graph. Không refresh report trước khi bảng nguồn được xác nhận đúng.

### 10.2. Kiểm tra mọi bản sao

Liệt kê:

- Dashboard production.
- Report được publish ở workspace khác.
- Extract hoặc snapshot.
- Scheduled PDF/Excel delivery.
- File đã export.
- Embedded report.
- Spreadsheet kết nối tới dataset.
- Downstream model hoặc data mart.

Một số bản sao đã tải xuống nằm ngoài khả năng cập nhật tự động. Cần thông báo người nhận không tiếp tục sử dụng bản cũ nếu dữ liệu trong đó bị ảnh hưởng.

### 10.3. Kiểm tra quyền sau phục hồi

Nếu sự cố liên quan credentials, gateway hoặc access policy:

- Test connection bằng identity vận hành.
- Test report bằng viewer role.
- Test RLS/CLS theo các nhóm liên quan.
- Kiểm tra export và drill-through.
- Kiểm tra không có quyền tạm thời còn sót.

Khôi phục availability không được làm rộng quyền truy cập hơn thiết kế ban đầu.

## 11. Thông báo phạm vi ảnh hưởng

### 11.1. Mục tiêu thông báo

Thông báo phải giúp người nhận hiểu:

- Điều gì đã xảy ra?
- Báo cáo hoặc dữ liệu nào bị ảnh hưởng?
- Khoảng thời gian và KPI nào cần thận trọng?
- Có nên tiếp tục sử dụng dashboard không?
- Có workaround nào được phê duyệt?
- Ai đang xử lý?
- Khi nào có cập nhật tiếp theo?

Không suy đoán nguyên nhân khi chưa có bằng chứng. Có thể ghi “đang điều tra” và cập nhật khi xác minh được.

### 11.2. Audience theo mức độ

- Business owner: tác động tới quyết định và KPI.
- Report users: report nào cần tránh hoặc có cảnh báo.
- Data/BI operations: hành động kỹ thuật và dependency.
- Security/Compliance: sự cố quyền hoặc dữ liệu nhạy cảm.
- Management: mức độ, thời gian và rủi ro.
- External recipients: chỉ thông báo qua kênh được phê duyệt.

Không gửi log kỹ thuật hoặc dữ liệu nhạy cảm cho audience không cần thiết.

### 11.3. Thông báo ban đầu

Mẫu:

~~~text
[BI INCIDENT][P2] Sales Operations Dashboard

Thời điểm phát hiện: 15/12/2026 09:20 ICT
Trạng thái: Đang điều tra

Ảnh hưởng đã xác nhận:
- Dashboard Sales Operations chưa nhận đầy đủ dữ liệu ngày 15/12.
- Net Revenue và Completed Orders của kỳ bị ảnh hưởng có thể thấp hơn thực tế.
- Các kỳ trước hiện chưa có dấu hiệu bị ảnh hưởng.

Hướng dẫn tạm thời:
- Không dùng KPI ngày 15/12 để chốt quyết định cho đến khi có xác nhận.
- Các báo cáo khác chỉ tiếp tục sử dụng nếu không phụ thuộc dataset Sales bị ảnh hưởng.

Nhóm xử lý: BI Operations và Data Engineering
Cập nhật tiếp theo: 10:00 ICT hoặc sớm hơn nếu có thay đổi quan trọng.
~~~

Chỉ ghi các phạm vi đã xác minh. Nếu chưa biết kỳ hoặc report nào bị ảnh hưởng, ghi rõ phạm vi đang điều tra.

### 11.4. Cập nhật tiến độ

Mỗi bản cập nhật nên có:

- Trạng thái hiện tại: Investigating, Contained, Recovering, Validating, Resolved.
- Phạm vi đã xác nhận và phạm vi còn điều tra.
- Hành động đã hoàn tất.
- Rủi ro còn lại.
- Workaround và giới hạn.
- Người/nhóm phụ trách.
- Thời điểm cập nhật tiếp theo.

Không gửi nhiều thông báo rời rạc với trạng thái mâu thuẫn. Dùng một incident record hoặc kênh cập nhật chính thức.

### 11.5. Thông báo phục hồi

Mẫu:

~~~text
[BI INCIDENT][RESOLVED] Sales Operations Dashboard

Trạng thái: Đã khôi phục và đối soát
Phạm vi: Dữ liệu Sales ngày 15/12/2026

Đã thực hiện:
- Nạp bù 120 dòng đơn hàng bị thiếu.
- Đối soát row count và Net Revenue với nguồn chuẩn.
- Refresh semantic model và dashboard.
- Kiểm tra quyền xem theo Region.

Kết quả:
- Net Revenue khớp nguồn đối soát trong phạm vi đã xác nhận.
- Data As Of: 10:35 ICT, 15/12/2026.
- Các dashboard phụ thuộc đã được kiểm tra.

Lưu ý:
- File export được tải trước 10:35 có thể chứa số liệu cũ; vui lòng tải lại nếu cần sử dụng.
- Incident owner: BI Operations.
- Báo cáo nguyên nhân và hành động phòng ngừa sẽ được cập nhật trong post-incident review.
~~~

Chỉ dùng số lượng dòng, timestamp và trạng thái cụ thể khi đã có bằng chứng xác nhận.

## 12. Tiêu chí xác nhận phục hồi và đóng incident

### 12.1. Service restored

- Endpoint và workspace truy cập được.
- Connector/gateway hoạt động.
- Query/refresh thành công.
- Report mở và tương tác được.
- Viewer permission đúng.
- Không còn lỗi nghiêm trọng trong thời gian quan sát.

### 12.2. Data corrected

- Backfill/replay/correction hoàn tất theo phạm vi.
- Key và quality checks đạt.
- KPI đối soát với nguồn chuẩn.
- Watermark tiến đúng.
- Semantic model, extract và cache đã cập nhật.
- Downstream reports đã được kiểm tra.
- Business/data owner chấp nhận kết quả.

### 12.3. Communications complete

- Người dùng bị ảnh hưởng đã được thông báo.
- Workaround được thu hồi hoặc cập nhật.
- Người nhận file export cũ đã được cảnh báo nếu cần.
- Status page/incident record có kết quả cuối.
- Support biết vấn đề đã đóng.

### 12.4. Điều kiện đóng

Incident chỉ đóng khi ba nhóm điều kiện được xác nhận hoặc phần còn lại được ghi rõ là accepted risk với người phê duyệt. Nếu service restored nhưng data corrected chưa xong, incident có thể chuyển sang trạng thái theo dõi data recovery thay vì đóng hoàn toàn.

## 13. Post-incident review và phòng ngừa

### 13.1. Timeline

Ghi lại:

- Thời điểm sự cố bắt đầu nếu xác định được.
- Thời điểm phát hiện.
- Thời điểm incident được khai báo.
- Thời điểm containment.
- Thời điểm service restored.
- Thời điểm data corrected.
- Thời điểm downstream verified.
- Thời điểm thông báo và đóng incident.

### 13.2. Root cause và contributing factors

Phân biệt:

- Root cause: nguyên nhân gốc trực tiếp hoặc lỗi thiết kế làm sự cố xảy ra.
- Contributing factor: điều kiện làm sự cố dễ xảy ra hoặc tăng tác động.
- Detection gap: vì sao monitoring không phát hiện sớm.
- Recovery gap: vì sao phục hồi chậm hoặc khó.

Tránh kết luận chung như “human error” mà không chỉ ra quy trình, guardrail hoặc thiết kế nào cần cải thiện.

### 13.3. Corrective và preventive actions

Mỗi action cần:

- Mô tả hành động.
- Owner.
- Priority.
- Due date.
- Dependency.
- Bằng chứng hoàn thành.
- Cách đo hiệu quả.

Ví dụ: thêm schema contract test, alert khi row count giảm bất thường, kiểm tra watermark, tạo idempotent backfill, bổ sung reconciliation theo Region.

### 13.4. Blameless review

Mục tiêu là hiểu hệ thống và quy trình đã cho phép sự cố xảy ra, không tìm người để đổ lỗi. Tập trung vào bằng chứng, quyết định, điều kiện và cơ hội cải tiến.

## 14. Chỉ số vận hành incident

Có thể theo dõi:

| Chỉ số | Ý nghĩa |
|---|---|
| MTTD | Mean Time to Detect: thời gian trung bình từ lúc bắt đầu đến khi phát hiện |
| MTTA | Mean Time to Acknowledge: thời gian từ phát hiện đến khi có người nhận xử lý |
| MTTR | Mean Time to Restore/Resolve: thời gian khôi phục hoặc giải quyết, cần định nghĩa rõ mốc kết thúc |
| Data Recovery Time | Thời gian từ containment đến khi dữ liệu được đối soát đúng |
| Repeat Incident Rate | Tỷ lệ sự cố lặp lại |
| SLA Breach Rate | Tỷ lệ incident vượt cam kết |
| Reconciliation Pass Rate | Tỷ lệ lần phục hồi qua đối soát |
| Communication Timeliness | Tỷ lệ cập nhật đúng thời điểm cam kết |

Nên tách MTTR dịch vụ và thời gian khôi phục tính đúng dữ liệu. Nếu chỉ đo dashboard mở lại, nhóm có thể bỏ qua thời gian số liệu vẫn sai.

## 15. Ví dụ xử lý sự cố Sales Dashboard

### 15.1. Phát hiện

Ngày 15/12/2026 lúc 09:20 ICT, monitoring cảnh báo batch Orders có 1.120 dòng thay vì 1.240 dòng dự kiến. Dashboard vẫn truy cập được nhưng Net Revenue thấp hơn nguồn đối soát.

Dữ kiện điều tra:

- Số dòng dự kiến: 1.240.
- Số dòng đã nạp: 1.120.
- Thiếu: 120 dòng.
- Net Revenue hiện tại: 18,4 triệu đồng.
- Net Revenue nguồn chuẩn sau xác nhận: 20,1 triệu đồng.
- Chênh lệch: 1,7 triệu đồng.
- Thay đổi gần nhất: schema source thêm trường trạng thái và pipeline mapping chưa được cập nhật.

### 15.2. Containment

- Đánh dấu dashboard có dữ liệu ngày 15/12 chưa đầy đủ.
- Tạm dừng scheduled delivery của bản tổng hợp bị ảnh hưởng.
- Giữ nguyên dữ liệu batch lỗi và log để điều tra.
- Thông báo Sales và Finance không dùng KPI ngày 15/12 để chốt số.
- Xác nhận các kỳ trước chưa có dấu hiệu bị ảnh hưởng.

### 15.3. Khôi phục pipeline

- Cập nhật mapping theo schema đã được source owner xác nhận.
- Chạy test trên staging.
- Xác nhận trạng thái đơn và business key.
- Tạo tập correction chỉ gồm 120 dòng thiếu.
- Kiểm tra key uniqueness và phạm vi ngày.
- Nạp bù theo quy trình idempotent.

### 15.4. Đối soát

| Chỉ tiêu | Trước correction | Sau correction |
|---|---:|---:|
| Số dòng | 1.120 | 1.240 |
| Net Revenue | 18,4 triệu | 20,1 triệu |
| Chênh lệch so nguồn chuẩn | 1,7 triệu | 0 theo đối soát mẫu |

Ngoài tổng, nhóm kiểm tra số dòng và Net Revenue theo Region, Channel, Order Status. Các giá trị trong bảng là dữ kiện giả lập của tình huống thực hành.

### 15.5. Khôi phục report và thông báo

- Refresh semantic model.
- Kiểm tra dashboard bằng Regional Manager và Sales Director.
- Xác nhận watermark và freshness status.
- Kiểm tra scheduled delivery sau khi được mở lại.
- Gửi thông báo phục hồi, nhắc người nhận tải lại export cũ.
- Ghi nguyên nhân, thời gian ảnh hưởng và action phòng ngừa.

### 15.6. Phòng ngừa tái diễn

- Thêm schema contract test.
- Alert khi row count lệch baseline vượt ngưỡng được duyệt.
- Thêm reconciliation theo Region và Channel.
- Ghi owner cho source schema change notification.
- Tự động ngăn report-ready khi quality test bắt buộc thất bại.

## 16. Checklist khôi phục và thông báo

### Incident control

- [ ] Có incident ID và incident owner.
- [ ] Severity được xác định và cập nhật theo tác động.
- [ ] Bằng chứng và timeline được lưu.
- [ ] Phạm vi tài sản, KPI, kỳ và audience được ghi.
- [ ] Containment ngăn dữ liệu sai tiếp tục được công bố.

### Service recovery

- [ ] Source, network, gateway và credentials hoạt động.
- [ ] Pipeline/model/report được khôi phục đúng thứ tự.
- [ ] Viewer access và RLS/CLS được kiểm tra.
- [ ] Refresh/query và report interaction đạt.
- [ ] Có workaround được phê duyệt nếu cần.

### Data correction

- [ ] Nguồn chuẩn và correction scope được xác nhận.
- [ ] Staging có incident ID và audit metadata.
- [ ] Key uniqueness và deduplication đạt.
- [ ] Replay/backfill/restatement được chọn đúng mục đích.
- [ ] Tác vụ có idempotency hoặc cơ chế kiểm soát chạy lặp.
- [ ] Row count, totals, dimension breakdown và watermark được đối soát.
- [ ] Downstream model, report, cache và export được kiểm tra.

### Communication and closure

- [ ] Thông báo ban đầu có phạm vi và hướng dẫn sử dụng.
- [ ] Status update có owner và thời điểm cập nhật tiếp theo.
- [ ] Thông báo phục hồi có bằng chứng và giới hạn.
- [ ] Người nhận export cũ được cảnh báo khi cần.
- [ ] Data owner/business owner xác nhận số liệu.
- [ ] Post-incident actions có owner và deadline.
- [ ] Incident record được đóng theo tiêu chí.

## 17. Bài tập thực hành

Dùng tình huống Sales Dashboard ở mục 15.

### Bài 1 — Phân loại sự cố

Dashboard mở được nhưng dữ liệu thiếu 120 dòng và Net Revenue thấp hơn nguồn chuẩn. Phân loại nhóm incident và severity ban đầu. Nêu dữ kiện cần xác minh trước khi chốt severity.

### Bài 2 — Xác định phạm vi

Lập impact register gồm report, KPI, kỳ, Region/Channel, audience, file export và downstream dependencies cần kiểm tra.

### Bài 3 — Chọn phương án phục hồi

Phân biệt khi nào dùng retry, replay, backfill, restatement và targeted correction trong tình huống này. Chọn phương án và giải thích.

### Bài 4 — Thiết kế correction an toàn

Nêu các bước staging, deduplication, key validation, idempotency, merge và audit trail trước khi cập nhật curated table.

### Bài 5 — Đối soát

Tính số dòng thiếu và chênh lệch Net Revenue từ dữ kiện tình huống. Nêu thêm ít nhất bốn phép kiểm tra ngoài tổng toàn hệ thống.

### Bài 6 — Thông báo người dùng

Viết nội dung thông báo ban đầu cho Sales/Finance và thông báo phục hồi sau khi đã xác nhận dữ liệu.

### Bài 7 — Tiêu chí đóng incident

Nêu điều kiện service restored, data corrected và communications complete. Giải thích vì sao refresh SUCCESS chưa đủ để đóng incident.

### Bài 8 — Post-incident review

Đề xuất ít nhất bốn corrective/preventive actions có owner và bằng chứng hoàn thành.

## 18. Gợi ý tự đối chiếu

### Bài 1

Đây là pipeline/data quality incident; dashboard availability vẫn còn. Có thể là P2 nếu ảnh hưởng dashboard Sales quan trọng và quyết định trong ngày. Nếu số liệu đã được dùng cho báo cáo tài chính hoặc gây quyết định trọng yếu, cần đánh giá nâng severity. Cần xác minh số dòng, kỳ, KPI, audience và các dashboard phụ thuộc.

### Bài 2

Impact register phải có Sales Operations Dashboard, Net Revenue, Completed Orders, ngày 15/12, các Region/Channel bị ảnh hưởng, Sales Director, Regional Manager, Finance, scheduled delivery, export đã tải và semantic model downstream. Chỉ đánh dấu kỳ trước không ảnh hưởng sau khi đã đối soát.

### Bài 3

Nếu batch thất bại tạm thời và chưa commit, retry có thể phù hợp. Nếu batch cụ thể cần chạy lại, dùng replay. Nếu thiếu toàn bộ một khoảng dữ liệu, dùng backfill. Nếu logic KPI lịch sử thay đổi, dùng restatement. Nếu chỉ 120 record đã được xác nhận thiếu, targeted correction hoặc backfill partition là lựa chọn phù hợp sau khi kiểm tra dependency. Trong tình huống này, correction scope 120 dòng thiếu cần được xác nhận theo source key và nạp idempotent.

### Bài 4

- Giữ batch lỗi và log.
- Lấy 120 dòng từ source chuẩn vào staging.
- Gắn incident ID và source batch ID.
- Kiểm tra key không NULL/trùng.
- Kiểm tra record thuộc ngày và phạm vi đã duyệt.
- Xác nhận staging có đúng 120 dòng.
- Deduplicate theo business key và source version.
- Merge/upsert theo khóa ổn định.
- Lưu audit trail và kiểm tra số dòng sau commit.
- Chỉ tiếp tục refresh model khi quality tests đạt.

### Bài 5

Số dòng thiếu = 1.240 − 1.120 = 120. Chênh lệch Net Revenue = 20,1 − 18,4 = 1,7 triệu đồng.

Các kiểm tra khác: duplicate key; orphan key; tổng theo Region; tổng theo Channel; phân bố Order Status; min/max order date; watermark; số lượng đơn distinct; refund/discount totals.

### Bài 6

Thông báo ban đầu nêu dashboard và kỳ bị ảnh hưởng, KPI có thể thấp hơn thực tế, yêu cầu không dùng số ngày 15/12 để chốt quyết định, nhóm đang xử lý và thời điểm cập nhật tiếp theo. Thông báo phục hồi nêu 120 dòng đã nạp bù, Net Revenue đã đối soát, watermark, report đã refresh và yêu cầu tải lại export cũ.

### Bài 7

Service restored: kết nối, pipeline, model và dashboard hoạt động; quyền đúng. Data corrected: 120 dòng đã nạp, quality và KPI khớp nguồn, watermark tiến, downstream được refresh. Communications complete: người dùng và người nhận export cũ đã được thông báo. Refresh SUCCESS chỉ xác nhận job chạy xong, không chứng minh dữ liệu đầy đủ hoặc đúng.

### Bài 8

Ví dụ:

- Data Engineering: thêm schema contract test; bằng chứng test chạy trong pipeline.
- BI Operations: alert row count và watermark; bằng chứng cảnh báo được kiểm thử.
- Data Owner: quy trình thông báo schema change; bằng chứng owner và SLA được ghi.
- BI Developer: reconciliation theo Region/Channel; bằng chứng test case pass.
- Release Owner: report-ready gate khi quality test fail; bằng chứng deployment test.

## Ghi nhớ để áp dụng

Xử lý sự cố BI phải theo dõi riêng service recovery và data recovery. Trước hết phân loại severity, xác định tài sản/KPI/kỳ/người dùng bị ảnh hưởng, bảo toàn bằng chứng và containment để dữ liệu sai không tiếp tục được công bố. Sau đó khôi phục nguồn, kết nối, pipeline, model và report theo dependency.

Chọn retry, replay, backfill, restatement hoặc targeted correction theo nguyên nhân. Hiệu chỉnh qua staging có audit metadata, khóa ổn định, deduplication và idempotency; đối soát row count, key, tổng measure, phân bố theo dimension và watermark. Kiểm tra downstream report, cache, scheduled delivery và export đã phát hành.

Thông báo cần nói rõ phạm vi, trạng thái, workaround, owner và thời điểm cập nhật tiếp theo. Chỉ đóng incident khi dịch vụ hoạt động, dữ liệu đã được xác nhận, báo cáo phụ thuộc đã cập nhật và người dùng bị ảnh hưởng đã được thông báo. Post-incident review phải tạo hành động có owner, deadline và bằng chứng.

Trước khi kết thúc sự cố, hãy xác nhận: **dịch vụ đã hoạt động chưa? dữ liệu đã đúng ở cùng grain chưa? các report và export phụ thuộc đã được kiểm tra chưa? người dùng có biết phạm vi ảnh hưởng và trạng thái phục hồi không? nguyên nhân và hành động phòng ngừa đã được ghi nhận chưa?**
