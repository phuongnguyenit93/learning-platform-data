# Đánh giá OpenLineage và các cách trao đổi metadata vận hành

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vai trò của metadata vận hành trong pipeline theo lô, streaming, kho dữ liệu và lakehouse; phân biệt **lineage**, dependency, monitoring và observability.
2. Mô tả các thành phần cốt lõi của **OpenLineage**: Job, Run, Dataset, RunEvent và facets; đọc và đánh giá một sự kiện lineage.
3. So sánh OpenLineage với API/polling, artifact, event tùy biến, log/trace, CDC và cơ chế trao đổi metadata của catalog.
4. Thiết kế luồng phát, truyền, tiếp nhận, chuẩn hóa, đối soát và lưu metadata có xét đến trùng sự kiện, đến muộn, thiếu sự kiện và thay đổi phiên bản.
5. Đánh giá một giải pháp dựa trên độ phủ nguồn, mức độ chính xác, độ mới, khả năng liên kết, bảo mật, chi phí và yêu cầu vận hành.

## 1. Bài toán: trao đổi metadata vận hành giữa các hệ thống

Trong Data Engineering, dữ liệu thường đi qua hệ quản trị giao dịch, message broker, tác vụ Spark, bảng lakehouse, model dbt, bộ điều phối và công cụ BI. Ngoài bản thân dữ liệu, hệ thống vận hành cần trả lời:

- **Pipeline nào** đã tạo bảng hoặc báo cáo này?
- **Lần chạy nào** đã đọc những input nào và tạo output nào?
- Lần chạy đó bắt đầu, kết thúc hay thất bại vào lúc nào?
- Metadata được ghi nhận từ **cấu hình khai báo**, **artifact xây dựng** hay **quan sát thực thi**?
- Thay đổi schema hoặc lỗi chất lượng ở một nguồn có thể ảnh hưởng những downstream asset nào?
- Có thể liên kết chứng cứ từ Airflow, Spark, dbt, data quality và catalog mà không trùng hoặc mất lineage không?

**Metadata vận hành** mô tả việc hệ thống dữ liệu hoạt động qua thời gian: run ID, trạng thái, mốc thời gian, input/output, thông tin phiên bản, tiến trình, chất lượng, checkpoint, thống kê và lỗi. **Lineage** là phần metadata thể hiện quan hệ tạo thành/phụ thuộc giữa dữ liệu và phép xử lý. Một sự kiện có thể đóng góp cho cả hai, nhưng không phải mọi log hay run status đều chứng minh quan hệ lineage.

Ví dụ:

| Chứng cứ | Kết luận được | Chưa kết luận được |
| --- | --- | --- |
| Airflow DAG có task A trước task B | A là dependency điều phối của B | B đọc dữ liệu do A tạo ra |
| dbt manifest ghi model B dùng ref('A') | B khai báo phụ thuộc A | B đã build thành công trong một lần chạy cụ thể |
| Spark event có inputs=[bronze.orders], outputs=[silver.orders] | Run đó được công cụ quan sát là đọc bronze và ghi silver | Ghi output đã được commit đúng nếu emitter phát event sai thời điểm |
| dbt run_results ghi model thành công | Model hoàn tất theo ngữ nghĩa của adapter/lệnh dbt | Bảng vẫn mới hoặc test chất lượng vẫn đạt ở thời điểm sau |
| Tracing có span “execute SQL” 250 ms | Có phép xử lý được theo dõi, biết thời lượng | Tự động xác định chính xác mọi dataset, field và phép biến đổi |
| Schema Registry có schema version mới | Hợp đồng message được đăng ký hoặc thay đổi | Mọi consumer đã xử lý và cập nhật downstream thành công |

Vấn đề cốt lõi là **trao đổi chứng cứ** giữa nhiều producer và consumer với định danh, thời gian, ngữ nghĩa, quyền truy cập và độ tin cậy rõ ràng.

## 2. OpenLineage giải quyết phần nào?

**OpenLineage** là đặc tả mở mô tả metadata về việc thực thi job và quan hệ dữ liệu của các job đó. Các tích hợp với công cụ xử lý hoặc điều phối có thể phát **lineage event** để một backend tiếp nhận, nối thành graph và cung cấp cho catalog, phân tích tác động hoặc giám sát vận hành.

OpenLineage tạo ra một **hợp đồng trao đổi** giữa bên phát và bên nhận. Bên phát có thể là integration/agent của Spark, Airflow, dbt hoặc mã ứng dụng được instrument; bên nhận có thể là dịch vụ thu thập lineage hoặc nền tảng catalog hỗ trợ sự kiện tương ứng. Mức độ hỗ trợ khác nhau theo phiên bản engine, plugin và backend; có tích hợp chỉ thu được mức dataset, có tích hợp có thể phát thêm mức cột và thông tin run.

Ba thực thể cần nhớ:

- **Job:** định nghĩa công việc xử lý, định danh chủ yếu bằng cặp `namespace` + `name`. Ví dụ job `orders_cleaning` thuộc namespace `spark-prod`.
- **Run:** một lần thực thi của job, được nhận diện qua `runId` (thường là UUID). Một job có thể có nhiều run, retry hoặc lần chạy ở các thời điểm khác nhau.
- **Dataset:** nguồn vào hoặc đầu ra có định danh từ `namespace` + `name`; có thể là bảng database, bảng lakehouse, file collection, topic hoặc đối tượng dữ liệu phù hợp với producer.

Một **RunEvent** có thể biểu diễn trạng thái START, RUNNING, COMPLETE, FAIL, ABORT hoặc OTHER, tùy hành vi producer và phiên bản đặc tả áp dụng. Không phải tất cả emitter đều phát đầy đủ mọi loại event; backend cần chịu được các chuỗi sự kiện khuyết hoặc đến sai thứ tự.

### 2.1. Đọc một RunEvent minh họa

Ví dụ rút gọn về Spark làm sạch đơn hàng:

~~~json
{
  "eventType": "COMPLETE",
  "eventTime": "2026-12-16T01:05:30Z",
  "producer": "https://example.org/lineage/spark-collector",
  "run": {
    "runId": "ce4d66bf-0ae8-43d4-ae7d-0785be944dac"
  },
  "job": {
    "namespace": "spark-prod",
    "name": "clean_orders"
  },
  "inputs": [
    {
      "namespace": "iceberg://lakehouse-prod",
      "name": "bronze.orders_cdc"
    }
  ],
  "outputs": [
    {
      "namespace": "iceberg://lakehouse-prod",
      "name": "silver.orders"
    }
  ]
}
~~~

Đây là **payload minh họa tối giản để học**, không phải cấu hình gửi thẳng đến mọi collector: khi tích hợp thực tế phải kiểm tra cấu trúc bắt buộc, `schemaURL`/phiên bản đặc tả nếu yêu cầu, facet schema và endpoint/transport mà client cụ thể sử dụng.

Có thể đọc sự kiện trên như sau:

1. Job `spark-prod.clean_orders` có một run được nhận diện bằng UUID.
2. Emitter báo trạng thái `COMPLETE` tại `2026-12-16T01:05:30Z`.
3. Run có input `bronze.orders_cdc` và output `silver.orders`.
4. Graph có thể biểu diễn **bronze.orders_cdc → clean_orders → silver.orders**, kèm tham chiếu run làm chứng cứ.
5. Sự kiện **không** tự chứa biểu thức SQL, ánh xạ cột, kiểm thử chất lượng hoặc bảo đảm commit vật lý của mọi output. Muốn kết luận sâu hơn cần facet, integration hoặc chứng cứ bổ sung.

`producer` cho biết thành phần phát sự kiện, không đồng nghĩa với người sở hữu dữ liệu hay job. `eventTime` là thời gian sự kiện được phát/ghi nhận tại phía producer, không nhất thiết là thời gian backend nhận.

### 2.2. Facets mở rộng ngữ nghĩa mà không phá cấu trúc lõi

Một event có thể kèm **facets** để mô tả thông tin chi tiết hơn. Về mặt khái niệm:

| Phạm vi | Thông tin thường gặp | Giá trị sử dụng |
| --- | --- | --- |
| Job facets | Mô tả job, nguồn code, tài liệu, thông tin về SQL hoặc quyền sở hữu nếu integration hỗ trợ | Tìm định nghĩa pipeline và vị trí chịu trách nhiệm |
| Run facets | Parent run, công cụ thực thi, tham số, thông báo lỗi, thời điểm chạy danh nghĩa | Liên kết orchestrator với engine, điều tra lỗi |
| Dataset facets | Schema, nguồn dữ liệu, mô tả, version, thông tin lineage cột khi có | Tra cứu cấu trúc, truy dấu tác động |
| Input/output facets | Thông số gắn với một lần đọc/ghi, thống kê theo run khi được phát | Phân biệt cấu trúc dataset ổn định với quan sát riêng của lần xử lý |

Trong đặc tả thực tế, facet mang tên, cấu trúc và tham chiếu schema riêng; với custom facet cần dùng namespace/tên tránh xung đột, đồng thời khai báo nguồn phát và schema theo quy ước facet của phiên bản sử dụng. **Không tự ý thêm field tùy tiện** vào payload rồi mặc nhiên cho rằng mọi backend sẽ hiểu.

Một số nguyên tắc đọc facet:

- Schema facet có thể cho biết tên/kiểu cột, nhưng không mặc định đồng nghĩa với field lineage.
- Column lineage facet, nếu có, cần được kiểm tra khả năng trích xuất của engine và các ngoại lệ như UDF, SQL động, Python code hoặc external calls.
- Dữ liệu quality metric hay error facet có thể thiếu dù run thành công/thất bại; trạng thái thu thập phải biểu diễn giá trị “không có chứng cứ”.
- Facet gắn với run và facet mô tả dataset có vòng đời khác nhau; không gộp giá trị đo ở một run thành thuộc tính bất biến của dataset.

### 2.3. OpenLineage chuẩn hóa điều gì và không chuẩn hóa điều gì?

**Chuẩn hóa:** ngôn ngữ trao đổi để mô tả job, run, input/output dataset và facet; giúp nhiều công cụ phát dữ liệu vào một hệ thống thu thập có thể hiểu thống nhất.

**Không tự động cung cấp:** nơi lưu catalog, trải nghiệm tìm kiếm, một bộ quản trị owner/glossary hoàn chỉnh, bảo đảm delivery tuyệt đối, lineage mức cột cho mọi phép biến đổi, kiểm thử chất lượng dữ liệu, hoặc quyền truy cập dữ liệu nghiệp vụ.

OpenLineage cũng không thay thế data observability/tracing tổng quát. Nó có thể bổ sung thông tin lỗi, duration và liên kết run, nhưng metrics, traces, alerts và profiling thường cần cơ chế khác.

## 3. Đặt OpenLineage cạnh các cách trao đổi metadata khác

Không có một giao thức nào phù hợp cho mọi nguồn. Cần chọn theo **điều muốn chứng minh** và **độ mới cần đạt**.

| Phương thức | Thông tin mạnh nhất | Độ cập nhật thường gặp | Điểm yếu cần khắc phục |
| --- | --- | --- | --- |
| **OpenLineage runtime event** | Job/run, input/output, lineage và facet | Có thể gần thời gian thực | Cần emitter; coverage và chất lượng tùy integration |
| **Artifact của dbt** | Dependency khai báo, mô tả, model, test; kết quả build theo artifact tương ứng | Sau parse/build/test/docs hoặc lịch ingest | Artifact có thể không được tạo hoặc đến trễ; manifest không chứng minh run thành công |
| **Orchestrator API/metadata DB** | DAG, task, lịch, run, retry, trạng thái | Polling hoặc webhook/integration | Quan hệ task chưa chắc là lineage dataset |
| **Engine logs, listener, query history** | Chứng cứ thực thi gốc, câu lệnh, thời lượng, input/output tùy engine | Streaming hoặc truy vấn theo kỳ | Mô hình riêng từng engine; parser và quyền truy cập phức tạp |
| **Database/catalog/BI API snapshot** | Schema hiện hành, asset inventory, owner, dashboard mapping | Phụ thuộc lịch quét | Không tự cho biết các lần chạy hay dữ liệu đã commit |
| **CDC, Schema Registry, schema-change event** | Thay đổi source/topic, schema version, dòng sự kiện nguồn | Gần thời gian thực nếu thiết lập đúng | Không thể thay thế lineage của phép biến đổi downstream |
| **OpenTelemetry logs/metrics/traces** | Lỗi, latency, resource, quan hệ lời gọi service | Theo lần xử lý/sampling | Span/correlation ID không mặc nhiên mang dataset lineage |
| **Event JSON tùy biến trên Kafka/HTTP** | Linh hoạt theo hợp đồng nội bộ | Gần thời gian thực khi có producer | Mỗi team tự quản lý schema, mapping, version và semantics |

Các cách này có thể **bổ sung** cho nhau. Ví dụ, dbt manifest là chứng cứ tốt cho dependency do `ref()` và `source()` khai báo, OpenLineage liên kết các lần chạy thực tế, snapshot của catalog cho biết schema hiện tại, còn OpenTelemetry giúp đo độ trễ và phân tích call graph.

### 3.1. OpenLineage so với API/catalog cụ thể

Các nền tảng quản lý metadata như Marquez, DataHub hoặc OpenMetadata có thể lưu hoặc hiển thị lineage ở mức độ khác nhau. **Định dạng sự kiện OpenLineage** và **API nội bộ của một catalog** là hai lớp khác nhau:

- OpenLineage phù hợp khi nhiều công cụ cần phát chứng cứ run/lineage theo định dạng chung.
- Catalog API hoặc mô hình riêng có thể cập nhật thêm owner, domain, business glossary, tag, policy, trạng thái xác minh và entity không phải job/dataset.
- Việc backend hỗ trợ ingest OpenLineage và việc một connector cụ thể phát đầy đủ các facet mong muốn là **hai điều phải kiểm thử độc lập**.

Đừng nhầm “backend nhận được event HTTP thành công” với “catalog đã tạo đúng graph”: có thể còn bước parse, chuẩn hóa ID, map quyền hoặc cập nhật search index.

### 3.2. OpenLineage so với OpenTelemetry và CloudEvents

**OpenTelemetry** có khái niệm trace/span/metric/log để theo dõi hệ thống. Nó phù hợp phân tích một yêu cầu hoặc tác vụ chạy lâu, thời gian chờ, lỗi và gọi service. Có thể gắn run ID/trace ID để liên kết hai hệ thống, nhưng một span có tên `INSERT INTO table` không đảm bảo mô hình lineage chính xác.

**CloudEvents** cung cấp quy ước envelope chung cho event, chẳng hạn kiểu, nguồn, ID và thời gian. Nó không tự định nghĩa nội dung `Job`, `Run`, `Dataset` và lineage. Nếu dùng CloudEvents để truyền payload OpenLineage, cần thiết kế rõ cách bọc payload, điều kiện tương thích phiên bản và trường nào dùng để deduplicate.

**W3C PROV** là mô hình provenance rộng hơn để mô tả entity, activity và agent. Có thể dùng làm cơ sở tư duy/ánh xạ, nhưng để phát run event trực tiếp từ Spark hoặc dbt, OpenLineage thường gần với ngữ nghĩa Data Engineering hơn. Không nên giả định hai mô hình chuyển đổi hoàn toàn không mất thông tin.

## 4. Khung đánh giá trước khi chọn giải pháp

Đánh giá phải xuất phát từ yêu cầu thực tế thay vì chỉ đếm số connector trên trang giới thiệu sản phẩm.

| Tiêu chí | Câu hỏi kiểm chứng | Cách kiểm thử |
| --- | --- | --- |
| **Độ phủ nguồn** | Có hỗ trợ đúng phiên bản Airflow, Spark, dbt, warehouse, BI đang chạy? | Thử trên các job đại diện; liệt kê asset/job chưa quan sát |
| **Độ đúng lineage** | Input/output là quan sát runtime hay suy từ cấu hình? Có thiếu SQL động/UDF? | Đối chiếu run thực với code, query history và bảng đầu ra |
| **Độ chi tiết** | Chỉ dataset hay cần field lineage, schema, quality metric, parent run? | Kiểm tra từng facet và ma trận tính năng của integration |
| **Tính kịp thời** | Từ lúc event xảy ra đến lúc truy vấn thấy trong catalog là bao lâu? | Đo `eventTime`, `receivedAt`, `visibleAt` với đồng hồ được kiểm tra |
| **Định danh** | Job/dataset ở nhiều công cụ có được gộp đúng environment và catalog? | Kiểm thử trùng tên ở dev/prod, alias và rename |
| **Tin cậy khi phân phối** | Mất mạng, gửi lại, đến trễ, sai thứ tự xử lý thế nào? | Thử replay, duplicate, timeout, DLQ và reconciliation |
| **Bảo mật** | Payload có SQL literal, path nội bộ, PII hoặc credential không? | Rà soát quyền producer/collector, filter facet, audit |
| **Khả năng mở rộng** | Xử lý được lượng event đỉnh, retention và backfill? | Load test, đo latency, queue lag và chi phí lưu |
| **Khả năng vận hành** | Ai vận hành emitter, schema, mapping, collector và cảnh báo? | Runbook, phân quyền trách nhiệm, tích hợp monitoring |
| **Khả năng thay đổi** | Đổi phiên bản engine/plugin/spec có phá ingest không? | Contract test với event fixture của phiên bản mới và cũ |

Có thể chấm mỗi tiêu chí trên thang **1–5** và gán trọng số theo ưu tiên của dự án. Ví dụ nhóm cần lineage để đánh giá tác động có thể ưu tiên độ đúng, độ phủ và định danh; nhóm cần báo lỗi trong vài chục giây sẽ ưu tiên độ trễ và tin cậy. Điểm số chỉ có giá trị khi kèm **chứng cứ đo thực tế** và phạm vi kiểm thử.

Một thiết kế lai thường hợp lý:

- **Runtime event (OpenLineage)** cho phép biết lần chạy nào đọc/ghi dataset nào.
- **Artifact** cho biết cấu trúc khai báo, phụ thuộc model và kết quả test ở lệnh cụ thể.
- **Snapshot/API** cho biết asset, schema hiện tại, owner và dashboard.
- **Log/trace/metrics** giúp điều tra nguyên nhân và sức khỏe hệ thống.
- **Reconciliation** giúp nhận diện khoảng trống khi sự kiện bị thiếu.

## 5. Kiến trúc thu thập, trao đổi và tích hợp

~~~mermaid
flowchart LR
    subgraph Producers["Nguồn và nơi phát"]
        A["Airflow / Spark / dbt"]
        B["Custom Python / streaming"]
        C["Catalog DB / lakehouse / BI"]
    end
    A --> D["OpenLineage clients / integrations"]
    B --> D
    D --> E["Transport HTTP / queue"]
    C --> F["API / snapshot / artifacts"]
    E --> G["Ingest gateway + validation"]
    F --> G
    G --> H["Raw event store + provenance"]
    H --> I["Dedup + normalize IDs + reconcile"]
    I --> J["Run history + lineage graph"]
    J --> K["Catalog / impact / DataOps alerts"]
~~~

**Lưu ý:** HTTP hay message broker là lựa chọn vận chuyển, không phải bảo đảm của riêng cấu trúc OpenLineage. Một triển khai có thể gửi trực tiếp tới endpoint hỗ trợ hoặc đi qua hàng đợi để kiểm soát throughput, retry, replay. Cần xác minh transport mà client/agent đang cài đặt thực sự hỗ trợ.

### 5.1. Bên phát sự kiện: đúng ngữ nghĩa và thời điểm

Với mỗi producer, cần thỏa thuận:

1. **Job identity:** namespace/name ổn định qua các run, tách môi trường dev, staging và prod.
2. **Run identity:** một UUID cho một run, không tạo UUID mới cho mỗi trạng thái START/COMPLETE của cùng run.
3. **Dataset identity:** namespace/name đại diện đúng tài sản vật lý hoặc logical dataset đã được thống nhất.
4. **Thời điểm phát:** START khi bắt đầu; COMPLETE sau mốc thành công đáng tin của công việc; FAIL/ABORT khi kết thúc không thành công theo semantics adapter.
5. **Dữ liệu bổ sung:** facet nào có chứng cứ, facet nào chỉ là suy luận; phiên bản đặc tả và producer.
6. **Ranh giới quan sát:** một job con có thể thực thi trong Spark dưới sự điều phối của Airflow; cần liên kết parent–child nếu integration hỗ trợ để không đếm nhầm thành hai lần ghi cùng một dataset.

Ví dụ sai: phát `COMPLETE` ngay sau khi enqueue một job Spark bất đồng bộ. Tại thời điểm đó job có thể còn đang chạy; event sẽ tạo bằng chứng thành công giả. Giải pháp là phát tại ranh giới hoàn thành được xác nhận hoặc mô tả riêng trạng thái “submitted”.

Với streaming vô hạn, “run thành công” không phải mốc liên tục sẵn có. Nên xác định các session, microbatch, checkpoint hoặc commit interval theo đặc thù engine và nhu cầu lineage. Offset/watermark chỉ hữu ích nếu gắn với thời gian và sink commit đã được xác minh.

### 5.2. Vận chuyển: HTTP, hàng đợi và lưu tạm

**Gửi trực tiếp qua HTTP** có độ đơn giản cao, dễ quan sát lỗi giao thức, nhưng phải quyết định fail-open hay fail-closed khi collector gặp sự cố. Nếu lineage là hệ thống phụ trợ, nhiều nền tảng chọn **fail-open có cảnh báo** để pipeline dữ liệu không dừng chỉ vì metadata; lựa chọn này đồng nghĩa có thể mất sự kiện nếu không có bộ đệm bền vững.

**Queue/Kafka** giúp hấp thụ burst và replay, nhưng đòi hỏi partitioning, retention, consumer offset, DLQ, xử lý thứ tự và quản trị quyền topic. Nên partition theo khóa giữ thứ tự cần thiết (chẳng hạn job/run nếu consumer phụ thuộc trình tự), đồng thời vẫn xử lý event đến muộn từ producer.

**Local spool/buffer** có thể giảm mất event khi mạng lỗi, nhưng cần đánh giá giới hạn dung lượng, flush, tính bền vững và việc tái gửi sau restart. Không được quảng bá “exactly-once” chỉ nhờ dùng Kafka hoặc queue; backend vẫn cần idempotency.

### 5.3. Gateway và mô hình lưu trữ

Một ingest gateway tối thiểu cần:

- Xác thực producer; phân biệt môi trường và tenant.
- Kiểm tra kích thước, cấu trúc, event type, schema version và facet hợp lệ.
- Ghi thời điểm nhận `receivedAt`, ID ingest nội bộ và thông tin nguồn truyền.
- Lưu raw payload hoặc tham chiếu an toàn để replay/debug.
- Từ chối hoặc cách ly event sai schema, có thông báo lỗi rõ ràng và tránh log secret.
- Chuẩn hóa entity thành bảng/run history/graph với provenance và version.

Backend nên lưu cả **thực thể hiện tại** để tìm kiếm và **lịch sử/sự kiện** để giải thích “tại sao graph có cạnh này”. Trạng thái cuối của run phải được xác định bằng ngữ nghĩa, ID, phiên bản, thời điểm và chính sách xung đột; không chỉ lấy bản ghi ingest cuối cùng.

## 6. Đồng bộ ID, lineage và provenance

### 6.1. Khóa canonical của asset

Không nên gộp mọi dataset tên `orders`. Ví dụ quy ước nội bộ:

- `dataset://prod/postgres/sales-prod/sales/public/orders`
- `dataset://prod/iceberg/lakehouse/bronze/orders_cdc`
- `dataset://prod/iceberg/lakehouse/silver/orders`
- `dataset://prod/warehouse/analytics/mart/daily_revenue`

Đây là **quy ước minh họa**, không phải URI chuẩn OpenLineage. Khi ingest, mapping `namespace + name` của producer sang canonical ID nên dựa trên platform, environment, instance/catalog, namespace và quy tắc phân biệt chữ hoa/chữ thường của nguồn.

Một bảng Iceberg được truy cập bằng Spark và Trino có thể có hai định danh do connector phát. Chỉ hợp nhất khi có bằng chứng cùng table ID/catalog ID hoặc mapping đã được kiểm duyệt; tên giống nhau hoặc cùng location chưa luôn đủ để kết luận.

### 6.2. Phân biệt lineage khai báo, quan sát và suy đoán

| Loại cạnh | Nguồn chứng cứ | Cách ghi |
| --- | --- | --- |
| **Declared** | dbt ref/source, cấu hình connector, hợp đồng pipeline | Lưu nguồn khai báo, version cấu hình, lúc kiểm tra |
| **Observed** | Spark/OpenLineage event, query history được parse hợp lệ | Gắn producer, run ID, thời điểm và cách trích xuất |
| **Inferred** | Quy tắc tên bảng, pattern path, heuristic | Gắn mức tin cậy và trạng thái cần xác minh |
| **Manually verified** | Owner/steward duyệt mapping | Gắn người/quy trình phê duyệt và thời điểm |

Một cạnh declared có thể đúng về thiết kế nhưng không xuất hiện trong run gần nhất do nhánh điều kiện. Một cạnh observed từ một run không chứng minh dependency sẽ tồn tại với mọi bộ tham số. Graph hữu ích nhất khi hỗ trợ **lịch sử và provenance**, thay vì coi tất cả cạnh là sự thật bất biến.

Đối với lineage mức cột, cần xác định khả năng parse/suy luận trong giới hạn ngôn ngữ và adapter. Một biểu thức như `SUM(amount)` có thể suy ra mapping đầu vào amount → đầu ra revenue nếu biết đúng SQL và ngữ cảnh. Nhưng với UDF chứa logic ngoài engine hoặc dữ liệu lấy từ API trong code Python, tự động xác định cột có thể bất khả thi. Ghi `unknown` là kết quả hợp lệ.

### 6.3. Parent run, pipeline run và quan hệ thời gian

Airflow task có thể khởi chạy Spark application, Spark lại ghi bảng được dbt model đọc ở run sau. Muốn giải thích một lần dashboard bị lỗi, cần nối được:

- Airflow DAG run → task run → Spark run (nếu có bằng chứng liên kết);
- Spark run → output dataset/snapshot;
- dbt run → model và các input/output;
- BI dashboard → mart hoặc semantic model.

Một ID correlation nội bộ có thể giúp tìm kiếm, nhưng chỉ gán quan hệ parent–child khi producer hoặc orchestration có chứng cứ. Hai run khởi chạy gần nhau không tự động có cùng nguồn gốc.

## 7. Độ tin cậy: trùng lặp, mất event và sai thứ tự

### 7.1. At-least-once và idempotency

Trong thực tế một event `COMPLETE` có thể được gửi lại sau timeout: phía phát không biết collector đã nhận. Consumer phải chống tạo bản sao vô hạn.

Khóa suy xét trùng có thể kết hợp **producer + runId + eventType + eventTime + fingerprint payload/ID truyền**, tùy event type và hợp đồng producer. **Không** chỉ dùng `runId + eventType` vì một run có thể phát nhiều sự kiện `RUNNING` với metadata khác nhau. Cần phân biệt duplicate thật với bản cập nhật có chủ ý.

Quy trình ingest gợi ý:

~~~text
receive
  -> authenticate + validate schema
  -> persist raw event with receivedAt
  -> detect exact duplicate
  -> resolve job/run/dataset identities
  -> merge event/run history according to semantics
  -> update lineage/materialized views
  -> emit ingest metrics and quality alerts
~~~

Nếu việc cập nhật graph lỗi sau khi raw event đã được lưu, consumer cần retry/replay từ vị trí an toàn. Có thể dùng transaction hoặc outbox/offset checkpoint phù hợp để giảm nguy cơ lưu event thành công nhưng cập nhật view thiếu; không đánh đồng HTTP 2xx với việc đã hiển thị xong trong search index.

### 7.2. Event đến muộn và trạng thái kết thúc

Giả sử:

- `COMPLETE` có eventTime 01:05 được ingest lúc 01:06.
- Một `RUNNING` cũ có eventTime 01:04 bị trì hoãn, ingest lúc 01:07.

Nếu cập nhật run status theo `receivedAt` lớn nhất, dashboard có thể **hạ** run từ COMPLETE về RUNNING. Cần dùng logic chuyển trạng thái và chứng cứ thời gian theo hợp đồng producer.

Một run có thể có các sự kiện bất thường hoặc mâu thuẫn do retry/bug. Thay vì lặng lẽ chọn một trạng thái bất kỳ, lưu lịch sử, hiển thị conflict và cảnh báo. Đồng hồ các hệ thống có thể lệch; không dựa duy nhất vào timestamp nếu thiếu đồng bộ.

### 7.3. Vắng mặt không có nghĩa là không tồn tại

Không thấy event từ một job có thể do:

- Chưa cài integration hoặc plugin không hỗ trợ loại tác vụ;
- Event bị mất trên mạng, nằm trong DLQ hoặc queue đang lag;
- Job không chạy trong cửa sổ khảo sát;
- Collector thiếu quyền hoặc mapping ID sai;
- Producer dùng khác namespace khiến entity không được nối đúng.

Vì vậy nên đối soát runtime metadata với danh sách job từ orchestrator, model từ dbt manifest, asset từ catalog và query history khi có. Số lượng event thấp không đủ để kết luận số job ít.

### 7.4. Schema evolution của chính metadata

OpenLineage và custom facets có version; producer/consumer cũng cập nhật theo lịch riêng. Trước khi nâng cấp:

1. Chọn phiên bản đặc tả và danh sách facet đã hỗ trợ thực tế.
2. Lưu fixture event từ Spark, dbt, orchestrator và custom producer.
3. Chạy contract test parse, normalize, run status và mapping ID trên phiên bản collector mới.
4. Kiểm tra unknown facet: bảo toàn raw khi có thể, tránh âm thầm xóa thông tin.
5. Rollout từng nguồn, theo dõi lỗi ingest, tỷ lệ facet bị bỏ và graph drift; có đường rollback tương thích.

Đổi phiên bản schema metadata là **thay đổi giao diện dữ liệu** giữa producer và consumer; cần quản trị tương tự contract của pipeline dữ liệu.

## 8. Đo lường chất lượng trao đổi metadata

Cần đo cả delivery lẫn **giá trị ngữ nghĩa**:

| Chỉ số | Công thức/quan sát | Ý nghĩa và lưu ý |
| --- | --- | --- |
| Event ingest success | Event hợp lệ được chấp nhận / event đã nhận | Chưa đo sự kiện mất trước gateway |
| Delivery delay | `receivedAt - eventTime` | Cần kiểm tra đồng hồ; dùng percentile, theo producer |
| End-to-end visibility delay | `visibleAt - eventTime` | Gồm queue, normalize, graph/index; gần với trải nghiệm người dùng |
| Run coverage | Số run kỳ vọng có event / tổng run trong orchestrator hoặc log đáng tin | Phải xác định kỳ, phạm vi, định danh matching |
| Dataset lineage coverage | Job quan trọng có input/output được xác minh / tổng job quan trọng kỳ vọng | Không đếm job chỉ có run status như đã đủ lineage |
| Identity match rate | Dataset từ event map được canonical ID / dataset đủ điều kiện | Phát hiện namespace alias sai |
| Duplicate rate | Event duplicate đúng nghĩa / tổng event được nhận | Cao bất thường báo lỗi retry/producer |
| Facet completeness | Run/asset có trường bắt buộc theo nhu cầu / số run/asset kỳ vọng | Đo riêng schema, column lineage, owner, quality |
| Reconciliation gap | Số job/asset kỳ vọng thiếu chứng cứ trong kỳ | Ưu tiên theo mức độ quan trọng |
| Collector health | Lần ingest thành công gần nhất, queue lag, DLQ, error rate | Phát hiện data lineage bị mù do tích hợp lỗi |

Ví dụ có 50 job quan trọng được xác nhận trong orchestrator, 40 job có OpenLineage events và chỉ 32 có cả input và output đã đối chiếu. Khi ấy:

- **Run/job emission coverage theo nhóm job:** `40 / 50 = 80%` nếu mỗi job có ít nhất một run trong kỳ và cách đếm được thống nhất.
- **Lineage coverage đủ input/output:** `32 / 50 = 64%`.
- Không thể coi 80% emission coverage là 80% lineage đúng.

Tham số như SLO “95% event xuất hiện trong catalog dưới 2 phút” là ví dụ cho một tổ chức tự đặt, không phải cam kết của OpenLineage. Muốn xác minh SLO phải đo trên cửa sổ và mẫu số đủ đại diện, tách theo loại nguồn.

## 9. Bảo mật và vận hành trong môi trường DataOps

Metadata không vô hại chỉ vì không chứa hàng triệu bản ghi nghiệp vụ. Lineage có thể lộ tên hệ thống nội bộ, đường dẫn storage, cấu trúc dữ liệu nhạy cảm, tên người dùng, câu SQL có literal hoặc cấu hình connector.

Các kiểm soát cần thiết gồm:

- **Least privilege:** emitter chỉ có quyền phát, collector chỉ có quyền đọc hoặc cập nhật phần metadata thuộc trách nhiệm; tách môi trường và tenant.
- **Bảo vệ kênh truyền:** TLS, cơ chế xác thực của endpoint/broker, quản lý secret, xác minh producer khi cần.
- **Redaction:** không đưa password/token/credential hoặc mẫu PII vào event, facet, log và dead-letter; cân nhắc ẩn SQL literals và tham số nhạy cảm.
- **Quyền đọc catalog:** một người biết tên dataset không có nghĩa được xem toàn bộ thông tin schema, dashboard hoặc câu truy vấn.
- **Retention/audit:** giữ raw event và lịch sử run theo chính sách, có thể truy ra phiên bản producer và lần sửa mapping; không giữ vô hạn không có mục đích.
- **Isolation khi lỗi:** lỗi pipeline thu metadata phải được theo dõi; quyết định tác động của nó tới pipeline dữ liệu phải được lập thành chính sách rõ ràng.
- **Runbook:** có quy trình điều tra “job đã chạy nhưng catalog không có lineage”, “sai namespace”, “event invalid”, “lineage từ job cũ vẫn tồn tại” và “queue lag”.

Trong vận hành dbt, Spark, Airflow và lakehouse, nên quản lý connector/integration bằng quy trình triển khai có version, CI kiểm tra fixture, monitoring event và reconciliation. Dù tên gọi là “chuẩn mở”, chất lượng lineage vẫn phụ thuộc vào việc instrument và bảo trì từng hệ thống nguồn.

## 10. Tình huống xuyên suốt: từ CDC đến dashboard doanh thu

Giả sử một hệ thống có luồng dữ liệu:

~~~mermaid
flowchart LR
    A["PostgreSQL: public.orders"] --> B["CDC: cdc.orders"]
    B --> C["Iceberg: bronze.orders"]
    C --> D["Spark: silver.orders"]
    D --> E["dbt: mart.daily_revenue"]
    E --> F["BI: Revenue dashboard"]
~~~

Hệ thống vừa chạy streaming (CDC) vừa chạy batch (Spark, dbt). Airflow điều phối batch và theo dõi trạng thái; BI API biết dashboard phụ thuộc mart.

| Lớp | Chứng cứ thu thập | Kết luận có thể hình thành |
| --- | --- | --- |
| PostgreSQL + Schema Registry | Schema bảng nguồn và hợp đồng message | Biết schema, phiên bản, drift; chưa tự có lineage downstream |
| CDC connector | Mapping nguồn → topic/sink và trạng thái ingestion | Có thể xác minh quan hệ source–topic/bronze nếu cấu hình và runtime đủ rõ |
| Spark OpenLineage | Run, input bronze, output silver | Có chứng cứ dòng bronze → job → silver |
| dbt manifest và run_results | Dependency silver → mart, trạng thái model/build | Biết cấu hình quan hệ và kết quả theo run/lệnh dbt |
| BI API | Dashboard tham chiếu mart và người quản lý | Mở rộng tác động đến người dùng báo cáo |
| Airflow và telemetry | DAG/task run, parent relation nếu có, duration/error | Tìm nguyên nhân và ngữ cảnh chạy; không suy diễn thêm asset nếu không có chứng cứ |

Một backend hợp nhất cần giữ tính chất của từng cạnh: Spark quan sát runtime; dbt khai báo; BI xác nhận qua API; CDC lấy từ cấu hình và bằng chứng ingestion. Khi schema cột `amount` ở public.orders đổi kiểu, công cụ phân tích tác động có thể đi theo đường có chứng cứ để phát hiện silver, mart và dashboard cần kiểm tra. Nhưng vẫn phải báo **độ đầy đủ của đường lineage**: một mắt xích CDC chưa instrument không được tự bịa.

### Ví dụ kiểm tra hai phiên bản runtime

Giả sử `clean_orders` chạy hai lần:

- Run R1 lúc 01:00 dùng bronze.orders, ghi silver.orders và COMPLETE.
- Run R2 lúc 02:00 thử logic mới, báo FAIL trước khi xác minh commit output.

Hệ thống không nên xóa lineage lịch sử R1; cũng không nên khẳng định phiên bản output của R2 tồn tại chỉ dựa vào input/output được dự kiến. Lưu trạng thái từng run và liên kết output thực sự đã commit khi chứng cứ có. Nếu backend có graph “latest”, phải định nghĩa rõ nó thể hiện **thiết kế hiện tại**, **run thành công gần nhất** hay **mọi cạnh từng quan sát**.

Đây là điểm then chốt khi dùng OpenLineage để vận hành thay vì chỉ vẽ biểu đồ.

## 11. Thực hành: lựa chọn cơ chế và đánh giá độ tin cậy

### Đề bài

Nhóm Data Engineering vận hành 20 Spark jobs, 15 dbt models, hai connector CDC và 10 dashboard. Yêu cầu chính là xác định input/output của từng run Spark, model downstream của dbt và tác động lên dashboard. Độ trễ mục tiêu cho sự kiện runtime là **dưới 120 giây tại bước hiển thị catalog**; metadata owner/schema có thể làm mới mỗi giờ. Đây là số liệu tình huống minh họa, không phải cấu hình mặc định.

Nhóm có:

- OpenLineage integration cho 20 Spark jobs, nhưng trong 24 giờ chỉ **18 job** phát event.
- dbt manifest chứa đủ 15 model; run_results của một lần build chỉ có kết quả cho 12 model được chọn thực thi.
- BI API thu được mapping cho 9/10 dashboard; dashboard cuối không truy cập được do thiếu quyền.
- Một gateway nhận các event Spark. Bảng dưới đây là các event được cung cấp để kiểm tra thứ tự và độ trễ:

| Run / sự kiện | eventTime (UTC) | receivedAt (UTC) | Ghi chú |
| --- | --- | --- | --- |
| R1 START | 01:00:00 | 01:00:08 | clean_orders |
| R1 COMPLETE | 01:05:00 | 01:06:20 | input bronze, output silver |
| R2 COMPLETE | 01:08:00 | 01:08:05 | input silver, output mart_preview |
| R2 COMPLETE (replay) | 01:08:00 | 01:09:00 | Trùng hoàn toàn payload ở dòng trên |
| R1 RUNNING (đến trễ) | 01:04:00 | 01:09:10 | Cùng run R1, khác eventType |
| R3 FAIL | 01:12:00 | 01:12:12 | Có input bronze, output dự kiến chưa xác minh commit |

Yêu cầu:

1. Chọn cơ chế ưu tiên cho **runtime lineage Spark**, **dependency dbt**, **run result dbt**, **dashboard mapping** và **schema/source owner**. Lý giải vì sao một cơ chế duy nhất không đủ.
2. Thiết kế ID cho job/run/dataset và cách ánh xạ tên Iceberg xuất hiện qua các engine.
3. Tính delivery delay của các event duy nhất. Cho biết event nào không đạt mức **120 giây** nếu chỉ tính đến gateway; có thể kết luận đạt SLO hiển thị catalog không?
4. Xử lý replay R2 COMPLETE, R1 RUNNING đến muộn và R3 FAIL. Graph và run history phải thể hiện thế nào?
5. Ước lượng mức độ phủ theo đúng mẫu số: Spark job emission, dbt manifest, dbt run-results trong lần build, dashboard mapping.
6. Đề xuất ít nhất ba kiểm tra tích hợp tự động, một alert DataOps và một biện pháp bảo vệ metadata nhạy cảm.

### Gợi ý tự đối chiếu

**Chọn cơ chế:**

- Spark → OpenLineage run events (kèm integration/adapter đã kiểm thử) để quan sát input/output theo run.
- dbt → manifest cho dependency khai báo, run_results cho model/test có kết quả trong lần lệnh cụ thể; có thể bổ sung OpenLineage nếu tích hợp hỗ trợ.
- Dashboard → BI API/snapshot để đối chiếu quan hệ dashboard–mart.
- Schema/source owner → catalog API, system catalog và stewardship registry; không tự suy owner từ tên asset.

**Tính thời gian:** R1 START trễ 8 giây; R1 COMPLETE 80 giây; R2 COMPLETE 5 giây; R1 RUNNING đến trễ 5 phút 10 giây (310 giây); R3 FAIL 12 giây. Replay R2 COMPLETE là bản sao, không tính thêm một event duy nhất; cần ghi nhận duplicate riêng. Vì R1 RUNNING đến gateway sau 310 giây, sự kiện này chắc chắn **không đạt** mục tiêu hiển thị dưới 120 giây. Với các event còn lại, **chưa đủ dữ kiện** để kết luận đạt mục tiêu end-to-end vì thiếu `visibleAt`; còn phải đo thời gian normalize/index.

**Sự kiện và graph:**

- R1 giữ trạng thái COMPLETE dù RUNNING cũ đến sau; vẫn lưu sự kiện RUNNING vào lịch sử.
- R2 COMPLETE replay không tạo thêm run hay một cạnh lineage mới không cần thiết.
- R3 FAIL được ghi nhận thất bại; input bronze có thể hiện diện, còn output dự kiến phải phân biệt với output đã commit. Không suy diễn thành công hoặc có bảng mới.
- Các cạnh giữa dbt, dashboard và source vẫn cần nguồn chứng cứ riêng.

**Độ phủ theo kỳ:**

- Spark job có phát event: `18 / 20 = 90%` (đây là tỷ lệ job có event, chưa chứng minh 90% đủ lineage).
- Model có trong manifest: `15 / 15 = 100%` về mặt kiểm kê khai báo.
- Model có kết quả trong **lần build được khảo sát**: `12 / 15 = 80%` so với tổng model được kiểm kê; không kết luận ba model còn lại build thất bại vì có thể không nằm trong selection.
- Dashboard có mapping qua API: `9 / 10 = 90%`; trường hợp thiếu quyền cần báo “chưa quan sát được”, không kết luận dashboard không dùng mart.

**Ba kiểm tra tối thiểu:** (1) `runId` không đổi giữa START và trạng thái kết thúc cho cùng run, (2) canonical mapping phân biệt dev/prod và không gộp nhầm hai bảng, (3) replay event không làm tăng số run/cạnh, (4) event đến sai thứ tự không hạ trạng thái terminal, (5) bản thiếu schema/facet bắt buộc được cách ly và ghi lỗi. Có thể cảnh báo khi job quan trọng không phát event trong thời gian kỳ vọng hoặc queue lag làm độ trễ vượt ngưỡng. Với bảo mật, loại bỏ SQL literals, credential và thông tin nhạy cảm trong facet trước khi lưu/hiển thị.

## 12. Các lỗi đánh giá thường gặp

| Nhận định sai | Vì sao sai | Cách đánh giá đúng |
| --- | --- | --- |
| “Có OpenLineage là có lineage toàn hệ thống” | Emitter chỉ bao phủ công cụ và loại tác vụ được tích hợp | Đo coverage theo source/job/version và kiểm chứng từng cạnh |
| “Airflow DAG dependency chính là data lineage” | Task có thể không truyền dataset trực tiếp | Dựa trên input/output runtime hoặc hợp đồng mapping xác minh |
| “Run COMPLETE nghĩa là dữ liệu có chất lượng” | Thành công kỹ thuật không bảo đảm correctness/freshness | Kết hợp quality test, freshness, commit evidence |
| “Mọi facet đều được các backend hiểu như nhau” | Facet có schema/version và hỗ trợ khác nhau | Contract test producer–collector–catalog |
| “Event HTTP 2xx nghĩa là graph đã cập nhật” | Parse, normalize và index có thể chạy bất đồng bộ | Đo `visibleAt` và kiểm chứng graph truy vấn được |
| “Tên bảng giống nhau thì cùng một asset” | Dev/prod hoặc nhiều catalog có thể trùng tên | Dùng ID, alias và nguồn xác thực |
| “Event cuối cùng nhận được là trạng thái mới nhất” | Trễ, retry và sai thứ tự phổ biến | Giữ history, transition semantics và provenance |
| “OpenTelemetry có thể thay OpenLineage” | Span thông thường thiếu input/output dataset semantics | Dùng telemetry để bổ sung giám sát và correlation |
| “Không thấy event nghĩa là job không chạy” | Có thể thiếu quyền, plugin hoặc queue đang lag | Đối soát với orchestrator, artifacts và inventory |

## 13. Câu hỏi ôn tập

1. Một OpenLineage RunEvent `COMPLETE` mang inputs/outputs giúp chứng minh điều gì, và chưa chứng minh điều gì?
2. Vì sao cần phân biệt Job, Run và Dataset identity? Điều gì xảy ra nếu dùng tên `orders` làm ID?
3. OpenLineage, dbt manifest, Airflow API và OpenTelemetry cung cấp các lớp bằng chứng khác nhau như thế nào?
4. Vì sao backend phải lưu `eventTime`, `receivedAt` và provenance thay vì chỉ ghi trạng thái cuối?
5. Khi nhận lại `COMPLETE` giống hệt hoặc nhận `RUNNING` đến trễ, những nguyên tắc nào bảo vệ graph và run history?
6. Khi nào có thể khẳng định lineage mức cột, và khi nào phải ghi “unknown”?
7. Một giải pháp có 95% job phát event nhưng chỉ 60% job có input/output được xác minh: chỉ số nào phù hợp để đánh giá khả năng impact analysis?
8. Cần kiểm thử những gì khi nâng cấp emitter, collector hoặc facet schema?

**Ghi nhớ:** OpenLineage hữu ích nhất như **hợp đồng sự kiện về job/run/dataset và lineage**, được kết hợp với artifact, API, event nguồn và observability. Một hệ thống trao đổi metadata vận hành đáng tin phải nêu rõ **nguồn chứng cứ, định danh, thời điểm, mức độ chính xác, khoảng trống và quy tắc hợp nhất**. Khi các yếu tố này được kiểm soát, data catalog và DataOps mới có thể truy vết, đánh giá tác động và điều tra pipeline trên kho dữ liệu hay lakehouse một cách có cơ sở.
