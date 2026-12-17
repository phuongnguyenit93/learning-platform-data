# Quản lý tài liệu, runbook và quyết định thiết kế cùng mã nguồn

Trong Data Engineering, một thay đổi nhỏ ở luồng nạp dữ liệu, mô hình dbt hoặc tác vụ Spark có thể làm thay đổi lịch chạy, cách tính chỉ số, hợp đồng dữ liệu và quy trình xử lý sự cố. Nếu mã nguồn được cập nhật nhưng tài liệu nằm ở một nơi khác và không có người kiểm tra, hệ thống dễ rơi vào tình trạng **mã chạy theo cách mới, tài liệu mô tả cách cũ**.

**Docs as Code** là cách quản lý tài liệu bằng các cơ chế quen thuộc của phát triển phần mềm: lưu cùng kho mã hoặc trong kho có liên kết phiên bản rõ ràng, thay đổi qua pull request, review, kiểm tra tự động, gắn với bản phát hành và ghi lịch sử. Bài học thuộc phần **Phát triển theo DataOps**, tập trung vào ba loại tài liệu cần thiết cho kho dữ liệu/lakehouse và pipeline batch hoặc streaming:

- **Tài liệu sử dụng và thiết kế:** người khác hiểu dữ liệu, kiến trúc, giao diện và cách triển khai.
- **Runbook vận hành:** người trực hệ thống biết cách kiểm tra, cô lập và khôi phục sự cố một cách có kiểm soát.
- **ADR (Architecture Decision Record):** người kế nhiệm hiểu vì sao một phương án thiết kế được chọn, những đánh đổi và khi nào nên xem xét lại.

Các tài liệu này bổ sung cho mã nguồn, kiểm thử, metadata catalog, lineage, điều phối tác vụ, kiểm tra chất lượng và hệ thống giám sát DataOps. Chúng không thay thế những cơ chế đó.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt README, tài liệu thiết kế, data contract, runbook và ADR; lựa chọn nơi lưu và người chịu trách nhiệm cho từng loại.
2. Tổ chức tài liệu theo mô hình Docs as Code để thay đổi mã, cấu hình, tài liệu và kiểm thử được review cùng một lần.
3. Soạn runbook có điều kiện kích hoạt, các bước kiểm tra an toàn, hướng khôi phục, xác nhận kết quả và chuyển cấp.
4. Viết ADR ngắn gọn nhưng có đủ bối cảnh, phương án, quyết định và hệ quả để người khác hiểu một lựa chọn kiến trúc.
5. Thiết lập kiểm tra CI/CD và quy trình sau sự cố nhằm phát hiện tài liệu sai, đường dẫn hỏng hoặc hướng dẫn không còn áp dụng.

## 2. Tài liệu nào giải quyết câu hỏi nào?

Không nên dồn mọi thông tin vào một README dài. Mỗi loại tài liệu có độc giả và chu kỳ thay đổi khác nhau.

| Loại tài liệu | Câu hỏi chính | Nội dung tối thiểu | Khi nào cập nhật |
|---|---|---|---|
| **README của dự án** | Đây là dự án gì và bắt đầu ở đâu? | Mục tiêu, kiến trúc ngắn, cấu trúc mã, yêu cầu môi trường, cách chạy kiểm tra, liên kết đến tài liệu khác | Khi cách cài đặt, điều hướng hoặc phạm vi dự án đổi |
| **Tài liệu kiến trúc / luồng dữ liệu** | Dữ liệu đi từ đâu tới đâu và vì sao thiết kế như vậy? | Nguồn, đích, lớp bronze/silver/gold, batch/stream, lineage, ranh giới quyền truy cập, SLO | Khi thêm nguồn/đích hoặc đổi cách xử lý và ranh giới hệ thống |
| **Data contract / tài liệu dataset** | Người dùng có thể tin cậy và sử dụng bảng, stream như thế nào? | Schema, ý nghĩa, khóa, đơn vị, lịch cập nhật, yêu cầu chất lượng, phiên bản, Owner | Khi schema, định nghĩa, mức độ chi tiết hoặc quy tắc chất lượng đổi |
| **Runbook** | Khi có cảnh báo hoặc cần thao tác vận hành thì làm gì? | Triệu chứng, kiểm tra trước khi làm, chẩn đoán, khắc phục, xác nhận, rollback, liên hệ | Khi thay job, hệ thống giám sát, cách khôi phục, phân quyền hoặc sau sự cố |
| **ADR** | Vì sao chọn phương án kiến trúc hiện tại? | Bối cảnh, ràng buộc, phương án, quyết định, hệ quả, trạng thái và liên kết | Khi có quyết định quan trọng; ghi ADR mới khi quyết định cũ được thay thế |
| **Sơ đồ và báo cáo tự sinh** | Hiện tại có những model, phụ thuộc, cột nào? | Catalog, dependency graph, model docs, artifact build | Tự sinh từ phiên bản mã/cấu hình tương ứng trong pipeline |

Một câu SQL cho biết **logic được cài đặt**. Tài liệu dataset cho biết **logic đó mang ý nghĩa nghiệp vụ gì**. ADR giải thích **tại sao logic được thiết kế theo cách ấy**. Runbook cho biết **làm gì khi logic không chạy đúng hoặc không tạo dữ liệu đúng hạn**.

### Nguyên tắc tránh trùng lặp

Mỗi thông tin nên có **một nguồn sự thật được chỉ định**. Ví dụ: schema có thể được khai báo trong data contract/dbt và công bố sang catalog; đừng duy trì thủ công cùng một danh sách cột ở năm tài liệu khác nhau. README nên dẫn liên kết đến schema và runbook. Các chính sách phân quyền, bí mật, lịch trực và quy định chung của tổ chức có thể nằm trong hệ thống quản lý chuyên trách; tài liệu trong repo chỉ **tham chiếu** tới nguồn đáng tin cậy thay vì sao chép giá trị dễ lỗi thời.

## 3. Tổ chức tài liệu trong repository

Giả sử dự án xử lý sự kiện đơn hàng bằng Spark, tổng hợp doanh thu bằng dbt và điều phối theo lịch. Một cấu trúc dễ tìm có thể là:

~~~text
revenue-data-platform/
├── README.md
├── docs/
│   ├── architecture/
│   │   ├── data-flow.md
│   │   └── environments.md
│   ├── decisions/
│   │   ├── README.md
│   │   └── 0007-separate-restricted-and-serving.md
│   ├── runbooks/
│   │   ├── README.md
│   │   ├── revenue-daily-late.md
│   │   └── refund-replay.md
│   └── operations/
│       ├── slo-and-alerts.md
│       └── release-and-rollback.md
├── contracts/
│   └── order-finance-event.yml
├── spark/
│   └── jobs/
│       └── normalize_orders.py
├── dbt/
│   └── models/
│       └── marts/
│           └── finance/
│               ├── fct_revenue_daily.sql
│               └── models.yml
├── orchestration/
│   └── revenue_daily_pipeline.py
└── tests/
    └── ...
~~~

Đây là cấu trúc **minh họa**, không phải chuẩn thư mục bắt buộc. Ưu tiên quy ước đang có của tổ chức; điều quan trọng là **dễ tìm, có liên kết rõ và thay đổi cùng vòng đời mã**.

### Các quy ước nên thống nhất

- **Tên ổn định:** dùng tên tài sản, sự cố hoặc quyết định dễ tìm như **revenue-daily-late.md**. Với ADR, dùng mã bất biến như **0007** để liên kết không phụ thuộc tên hiển thị.
- **Đường dẫn tương đối trong repo:** liên kết giữa các Markdown để hoạt động trong pull request và trên giao diện Git; liên kết ngoài phải có người chịu trách nhiệm cập nhật.
- **Chủ sở hữu tài liệu:** mỗi runbook và ADR có nhóm chịu trách nhiệm hoặc người phê duyệt; với tài liệu vận hành, ưu tiên nhóm trực có thể tiếp nhận yêu cầu.
- **Phiên bản:** thay đổi tài liệu đi cùng commit/pull request có liên quan; phiên bản tài liệu dùng khi trực sản xuất phải khớp phiên bản pipeline được triển khai.
- **Môi trường:** nêu rõ hướng dẫn dùng cho dev, staging hay production; tránh câu lệnh chung chung có thể tác động nhầm môi trường.
- **Thông tin nhạy cảm:** không đưa token, mật khẩu, khóa, dữ liệu cá nhân, URL chứa secret hoặc thông tin nội bộ không nên công khai vào tài liệu được phát hành rộng rãi.

### Tại sao tài liệu nên gần mã?

Một pull request đổi mô hình dbt có thể đồng thời sửa định nghĩa cột trong YAML, điều chỉnh ngưỡng cảnh báo và cập nhật runbook. Người review sẽ nhìn được **tác động kỹ thuật và tác động vận hành** trong cùng ngữ cảnh. Lịch sử commit cho biết ai thay đổi tài liệu, khi nào, liên quan thay đổi mã nào. Tuy nhiên, việc đặt tệp Markdown cạnh mã **không tự bảo đảm** tài liệu chính xác: phải có người review và quy trình xác minh.

## 4. Quản lý quyết định kiến trúc bằng ADR

**ADR** lưu một quyết định kiến trúc đủ quan trọng để người sau cần hiểu lý do. Quyết định có thể là chọn batch hay stream, cách phân tách lakehouse, cách xử lý late event, nguyên tắc retry/backfill, thiết kế khóa đối soát hoặc ranh giới truy cập dữ liệu.

ADR nên ngắn, rõ và có thể đứng độc lập. Nó không phải biên bản họp đầy đủ, cũng không phải tài liệu ghi lại mọi thay đổi nhỏ trong một pull request.

### 4.1. Các trường tối thiểu

| Trường | Nội dung cần ghi |
|---|---|
| **ID, tiêu đề** | Mã ổn định và một câu mô tả quyết định |
| **Ngày, trạng thái** | Thời điểm đề xuất/chấp thuận và trạng thái: proposed, accepted, superseded, deprecated... |
| **Owner/người phê duyệt** | Nhóm đề xuất, nhóm chịu trách nhiệm về quyết định; người duyệt phù hợp với thẩm quyền |
| **Bối cảnh** | Vấn đề đang giải quyết, yêu cầu về dữ liệu, độ trễ, chi phí, bảo mật, năng lực vận hành |
| **Phương án cân nhắc** | Ít nhất phương án chính, các phương án khả thi khác và nguyên nhân không chọn |
| **Quyết định** | Cách làm đã chọn, giới hạn áp dụng và điều kiện |
| **Hệ quả** | Lợi ích, chi phí, đánh đổi, rủi ro còn lại và tác vụ cần thực hiện |
| **Liên kết** | Data contract, sơ đồ, issue, pull request, runbook, dữ liệu đo thử |

### 4.2. Ví dụ ADR: tách vùng đối soát khỏi bảng phục vụ báo cáo

~~~markdown
# ADR-0007: Tách dữ liệu đối soát đơn hàng khỏi mart doanh thu

- Ngày: 2026-12-16 (ví dụ)
- Trạng thái: Accepted (minh họa)
- Owner: Data Engineering
- Đơn vị phê duyệt nghiệp vụ: Finance Data Owner
- Phạm vi: Luồng doanh thu ngày của lakehouse

## Bối cảnh
Spark cần khóa nối đơn hàng để ghép hoàn tiền và chống trùng.
Dashboard chỉ cần doanh thu ròng và số đơn theo ngày, vùng.
Việc công bố khóa nối ở mọi bảng làm tăng phạm vi dữ liệu.

## Các phương án
1. Giữ dữ liệu cấp đơn trong bảng gold dùng chung.
2. Tách bảng đối soát quyền hạn chế và bảng gold tổng hợp.

## Quyết định
Chọn phương án 2. Khóa nối và các trường đối soát chỉ tồn tại
tại vùng restricted theo thời hạn được phê duyệt.
Gold chỉ công bố ngày nghiệp vụ, vùng, số đơn và doanh thu ròng.

## Hệ quả
- Giảm dữ liệu nhận diện/liên kết được công bố rộng.
- Cần phân quyền và quản lý retention riêng cho vùng restricted.
- Khi sai số liệu, runbook phải biết cách kiểm tra cả hai lớp.
- Phải kiểm thử đối soát refund và sự kiện đến muộn.

## Liên kết
- contracts/order-finance-event.yml
- docs/runbooks/revenue-daily-late.md
- Pull request triển khai: liên kết khi có
~~~

Các tên nhóm, ngày, trạng thái và đường dẫn trên chỉ dùng để minh họa **cấu trúc**. Một ADR thực tế cần có bằng chứng, trách nhiệm và phê duyệt thật của tổ chức.

### 4.3. Khi quyết định thay đổi

Không lặng lẽ sửa nội dung một ADR đã chấp thuận để khiến nó trông như quyết định mới có từ đầu. Nên giữ lịch sử quyết định: tạo ADR mới, ghi **Supersedes ADR-0007**, đổi trạng thái ADR cũ thành **Superseded by ADR-00xx** và liên kết hai chiều. Có thể sửa lỗi chính tả hoặc bổ sung dẫn chứng theo chính sách repository, nhưng thay đổi bản chất quyết định phải được ghi nhận để truy vết được.

## 5. Runbook phải giúp vận hành an toàn

Runbook là hướng dẫn thao tác cho tình huống có thể lặp lại: pipeline không hoàn thành, dữ liệu bị trễ, kiểm thử chất lượng thất bại, bảng bị cập nhật sai phân vùng, cần backfill, ngừng luồng CDC hoặc phải chuyển sang chế độ dự phòng.

Một runbook tốt giúp người trực trả lời theo trình tự:

1. **Khi nào dùng?** Cảnh báo nào, mã tài sản nào, ngưỡng SLO nào, môi trường nào?
2. **Trước khi thao tác cần kiểm tra gì?** Quyền, ca trực, mức ảnh hưởng, điểm khôi phục, job có đang chạy không, dữ liệu có thể bị ghi trùng không?
3. **Làm sao chẩn đoán?** Mở dashboard/log nào, kiểm tra độ mới nguồn và đích, quality check, lineage và lịch sử chạy.
4. **Hành động an toàn nào được phép?** Retry, tạm ngừng, chuyển tuyến, backfill theo phạm vi và cơ chế idempotent; thao tác nào cần phê duyệt?
5. **Xác nhận phục hồi như thế nào?** Kiểm tra phân vùng, số lượng bản ghi, tiêu chí nghiệp vụ, độ mới và cảnh báo.
6. **Nếu không thành công thì sao?** Rollback, hạn chế công bố, thông báo cho người dùng, escalation và liên kết đến sự cố.

Runbook **không phải danh sách câu lệnh để chạy vô điều kiện**. Một lệnh chạy lại Spark hoặc dbt có thể ghi đè dữ liệu, tăng chi phí hoặc tạo bản ghi trùng nếu chưa xét độ an toàn khi chạy lặp.

### 5.1. Mẫu runbook nên có

| Trường | Mục đích |
|---|---|
| **Tên, asset ID, môi trường** | Tránh xử lý nhầm hệ thống |
| **Owner và support contact** | Ai tiếp nhận, ai có quyền quyết định, ai trực |
| **Cảnh báo và SLO** | Điều kiện nhận biết có sự cố |
| **Mức ảnh hưởng** | Báo cáo nào, nhóm nào, mức độ khẩn |
| **Điều kiện tiên quyết** | Quyền, dữ liệu dự phòng, thao tác cần duyệt |
| **Các bước chẩn đoán** | Lệnh chỉ đọc, đường dẫn dashboard, cách diễn giải |
| **Cách khôi phục theo nhánh** | Xử lý khác nhau giữa lỗi nguồn, lỗi biến đổi, lỗi công bố |
| **Xác minh sau xử lý** | Độ mới, kiểm thử chất lượng, kết quả nghiệp vụ |
| **Rollback và escalation** | Khi nào dừng, chuyển cấp, thông báo |
| **Lịch sử thử nghiệm/rà soát** | Phiên bản tài liệu, lần xác nhận gần nhất |

### 5.2. Ví dụ runbook: bảng doanh thu ngày đến trễ

**Tình huống giả định:** Báo cáo Finance dùng bảng **gold.revenue_daily**, nhận dữ liệu từ mô hình **fct_revenue_daily** trong dbt, upstream là các bảng silver do Spark tạo. SLO hoàn tất dữ liệu ngày trước **08:30 Asia/Ho_Chi_Minh**. Cảnh báo phát lúc **08:45** khi phân vùng ngày cần báo cáo chưa hoàn tất.

~~~markdown
# Runbook: revenue-daily-late

## Áp dụng
- Tài sản: gold.revenue_daily / fct_revenue_daily
- Môi trường: production
- Tín hiệu: thiếu phân vùng hoặc quality check/freshness vi phạm
- SLO: dữ liệu ngày trước sẵn sàng trước 08:30 giờ Việt Nam
- Tiếp nhận: hàng đợi hỗ trợ dữ liệu của tổ chức
- Kỹ thuật: nhóm Data Engineering trực
- Nghiệp vụ: Finance Data Owner

## Trước khi hành động
1. Mở incident/ticket, ghi thời điểm, kỳ dữ liệu và mức ảnh hưởng.
2. Kiểm tra job đang chạy hoặc có lượt retry khác hay không.
3. Xác nhận phạm vi phân vùng; kiểm tra quyền và phê duyệt
   trước thao tác ghi dữ liệu production.
4. Xác nhận có thể chạy lại an toàn hay cần quy trình backfill.

## Chẩn đoán (đọc, không sửa)
1. Kiểm tra trạng thái tác vụ điều phối và Spark ingestion.
2. Kiểm tra thời điểm nguồn cập nhật và kết quả source freshness.
3. Xem kết quả dbt build/test, mã lỗi và model phụ thuộc.
4. Kiểm tra bảng đích: phân vùng, số bản ghi, thời điểm load.
5. Phân loại: chậm nguồn / lỗi transform / lỗi publish / sai số liệu.

## Hướng xử lý
- Chậm nguồn: liên hệ nhóm nguồn, báo ETA được xác nhận.
- Lỗi transform: xử lý lỗi, chạy lại đúng phạm vi sau khi kiểm tra
  idempotency và các tác vụ đang hoạt động.
- Sai số liệu: cô lập bảng chưa đạt kiểm tra, mời Steward/Owner
  xác nhận hướng công bố; không tự phát hành dữ liệu sai.

## Xác nhận phục hồi
- Phân vùng mục tiêu hiện diện, độ mới đạt SLO hoặc ghi nhận trễ.
- Kiểm tra chất lượng và đối soát số liệu với nguồn hợp lệ đạt.
- Không có job chạy song song gây duplicate hoặc ghi đè.
- Ticket ghi thời gian phục hồi, nguyên nhân và người xác nhận.

## Nếu thất bại
- Dừng thao tác rủi ro; không retry lặp vô hạn.
- Thực hiện rollback theo runbook phát hành nếu được phê duyệt.
- Chuyển cấp theo mức ảnh hưởng; cập nhật người dùng báo cáo.

## Bảo trì
- Owner tài liệu: Data Engineering
- Lần diễn tập gần nhất: bổ sung khi đã diễn tập thực tế
- Liên kết: dashboard / lineage / issue / runbook backfill
~~~

Đây là **mẫu minh họa**, chưa gắn URL giám sát, nhóm trực và chính sách chạy lệnh thật. Trong repository thực tế, phải thay các mục giữ chỗ bằng **liên kết có hiệu lực**, đội phụ trách thực sự, quyền thao tác và dữ liệu xác minh.

### 5.3. Lệnh chẩn đoán minh họa

Các lệnh sau dùng để khám phá đối tượng và xem độ mới của nguồn trong dự án dbt đã được cấu hình. Tên model và target chỉ là ví dụ:

~~~bash
# Xem model và quan hệ phụ thuộc được chọn.
dbt ls --select +fct_revenue_daily --target prod

# Kiểm tra độ mới nguồn đã khai báo trong dự án.
dbt source freshness --target prod
~~~

Các lệnh trên cần cấu hình dự án, profile và quyền truy cập phù hợp. Tên target **prod** chỉ có ý nghĩa nếu dự án thực sự định nghĩa target đó. Không mặc định mọi tổ chức đều dùng dbt hoặc cùng cú pháp của một orchestrator.

Để kiểm tra dữ liệu đã công bố, có thể dùng truy vấn đọc trên warehouse:

~~~sql
-- Kỳ cần đối chiếu là ví dụ, thay bằng ngày bị cảnh báo.
SELECT
    revenue_date,
    COUNT(*) AS region_rows,
    SUM(order_count) AS total_orders,
    SUM(net_revenue_vnd) AS total_net_revenue_vnd
FROM gold.revenue_daily
WHERE revenue_date = DATE '2026-12-15'
GROUP BY revenue_date;
~~~

Chỉ số tổng từ bảng đích cần so với **nguồn đối soát đã được phê duyệt**, cùng cách xác định ngày và đơn vị. Một truy vấn trả về nhiều dòng hoặc không báo lỗi SQL **không đủ** để kết luận số liệu đúng. Nếu lỗi do dữ liệu đến muộn, phải kiểm tra chính sách watermark và thời điểm cuối cùng được chấp nhận trước khi backfill.

### 5.4. Retry, backfill, rollback không giống nhau

- **Retry:** chạy lại một tác vụ thất bại trong cùng điều kiện đã xác định; cần ngăn chạy trùng và có giới hạn số lần.
- **Backfill:** tính lại một khoảng dữ liệu đã qua; phải chỉ rõ phạm vi, đầu vào, ảnh hưởng đến bảng và các tác vụ downstream.
- **Rollback:** đưa triển khai/cấu hình hoặc dữ liệu về trạng thái an toàn đã biết; có thể cần phương án khác nhau cho code, schema và dữ liệu.

Với mô hình incremental, chạy lại không đồng nghĩa tự động xóa mọi bản ghi sai trước đó. Cần xác minh chiến lược incremental, khóa duy nhất, cách ghi lại partition, điều kiện lọc và các mô hình phụ thuộc. Với streaming, replay còn liên quan đến offset, checkpoint và state; việc thay checkpoint bừa bãi có thể dẫn tới mất dữ liệu hoặc xử lý trùng. Runbook phải ghi rõ **điểm dừng và yêu cầu chuyển cấp** khi người trực chưa chứng minh thao tác an toàn.

## 6. Đồng bộ tài liệu và mã trong vòng đời pull request

Khi thêm một luồng Spark, sửa hợp đồng event, đổi model dbt hoặc thay điều phối, người tạo thay đổi cần đánh giá tác động đến tài liệu ngay trong cùng pull request.

~~~mermaid
flowchart TD
    A["Yêu cầu thay đổi dữ liệu"] --> B["Sửa code, cấu hình, kiểm thử"]
    B --> C["Cập nhật contract, docs, ADR, runbook cần thiết"]
    C --> D["CI kiểm tra và review kỹ thuật/nghiệp vụ"]
    D --> E{"Đạt điều kiện?"}
    E -- "Chưa" --> B
    E -- "Đạt" --> F["Merge và triển khai có kiểm soát"]
    F --> G["Xác minh chạy thật, liên kết bản phát hành"]
    G --> H["Cập nhật sau incident, thay đổi hoặc diễn tập"]
    H --> C
~~~

### Trách nhiệm khi review

| Vai trò | Điều cần xác nhận |
|---|---|
| **Người phát triển pipeline** | Mã, tài liệu và ví dụ phản ánh cùng logic; các thao tác trong runbook khả thi |
| **Reviewer Data Engineering** | Tính đúng, khả năng khôi phục, kiểm soát duplicate, backfill, rollback, SLO |
| **Data Owner / Steward** | Định nghĩa chỉ số, hợp đồng dữ liệu, độ mới và ảnh hưởng tới người dùng |
| **Security/Platform khi liên quan** | Phân quyền, bí mật, khả năng audit, vận hành hạ tầng và đường đi dữ liệu |
| **Support/on-call** | Cảnh báo dẫn đến đúng runbook; thao tác có quyền thực hiện và đường chuyển cấp |

Không phải pull request nào cũng bắt buộc có ADR mới. ADR dành cho thay đổi **phương án kiến trúc hoặc đánh đổi cần lưu lý do**. Ngược lại, chỉnh sửa công việc hằng ngày vẫn có thể cần cập nhật mô tả model, contract hoặc runbook khi hành vi thay đổi.

### Checklist cho pull request

- [ ] Tóm tắt thay đổi và tài sản dữ liệu bị ảnh hưởng.
- [ ] Schema, định nghĩa, kiểm thử dữ liệu và lineage được cập nhật khi cần.
- [ ] SLO, cảnh báo và runbook đã được đánh giá nếu hành vi vận hành đổi.
- [ ] ADR mới hoặc liên kết ADR hiện tại nếu có quyết định kiến trúc.
- [ ] Liên kết đến bằng chứng chạy kiểm thử và cách xác minh sau triển khai.
- [ ] Kiểm tra secret và dữ liệu nhạy cảm trong tài liệu/mẫu log.
- [ ] Xác nhận người sẽ tiếp nhận sự cố sau khi triển khai.

## 7. Kiểm soát tài liệu bằng CI/CD

**Kiểm tra tự động** giúp phát hiện lỗi hình thức và sự không đồng bộ có thể xác minh, trong khi review của con người đánh giá tính đúng về nghiệp vụ và rủi ro vận hành.

| Kiểm tra | Tác dụng | Điều chưa chứng minh |
|---|---|---|
| Lint Markdown/YAML | Phát hiện cú pháp, heading, định dạng không nhất quán | Quy trình khôi phục đã đúng hay chưa |
| Kiểm tra link và file được dẫn | Phát hiện tài liệu bị di chuyển/xóa, tham chiếu nội bộ sai | URL giám sát vẫn có quyền truy cập cho người trực |
| Kiểm tra schema/data contract | Phát hiện thay đổi model/field ngoài hợp đồng | Định nghĩa nghiệp vụ đã được phê duyệt |
| Chính sách bắt buộc có runbook cho pipeline trọng yếu | Tránh thiếu tài liệu vận hành | Runbook thực sự chạy được trong production |
| Kiểm tra ADR ID và liên kết superseded | Hỗ trợ truy vết quyết định và tránh ID trùng | Lựa chọn kiến trúc có phù hợp hay không |
| Quét secret/giá trị nhạy cảm | Giảm nguy cơ commit bí mật hay dữ liệu thật | Không bảo đảm phát hiện mọi thông tin nhạy cảm |
| Build trang tài liệu hoặc catalog | Đảm bảo tệp có thể dựng và điều hướng | Người dùng hiểu đúng hoặc thao tác an toàn |

Ví dụ một **chính sách kiểm tra dạng YAML giả định** để diễn đạt ý định; tên khóa dưới đây không thuộc một công cụ CI phổ quát:

~~~yaml
documentation_policy:
  required_for_critical_pipeline:
    - readme
    - runbook
    - owner
    - slo_reference
  checks:
    - markdown_lint
    - broken_relative_links
    - secrets_scan
    - data_contract_validation
    - runbook_reference_validation
  review_when_changed:
    - pipeline_schedule
    - source_schema
    - transformation_logic
    - quality_rules
    - production_permissions
~~~

Để thực thi, nhóm phát triển phải ánh xạ chính sách này sang công cụ CI thực tế, ví dụ GitHub Actions/GitLab CI, các bước kiểm tra tài liệu và công cụ quản lý contract đã chọn. Không nên gắn nhãn **“đã kiểm tra”** khi workflow thực tế chỉ lint Markdown.

### Tạo tài liệu từ metadata và code

Với dự án dbt, mô tả model/cột, tests, dependencies và artifacts có thể tạo thành trang tài liệu và biểu đồ phụ thuộc; một số quy trình dùng lệnh:

~~~bash
# Chạy trong dự án dbt đã có profile và quyền tương ứng.
dbt docs generate
~~~

Kết quả phụ thuộc phiên bản công cụ và adapter đang dùng; tài liệu được sinh phải khớp code đã triển khai. **Tài liệu tự sinh** giảm việc chép tay schema và lineage kỹ thuật, nhưng không tự viết được lý do kiến trúc, tác động nghiệp vụ, quyết định mức rủi ro hoặc hướng khôi phục an toàn. Những nội dung này cần ADR, data contract và runbook do người có trách nhiệm duy trì.

Đối với Spark hoặc hệ thống điều phối, có thể trích xuất metadata job, lịch, tên bảng nguồn/đích và kiểm tra chất lượng vào catalog. Cần phân biệt **metadata suy ra từ code** với **điều đã được xác nhận ở production**, vì một pipeline mới merge chưa chắc đã được triển khai hoặc chạy thành công.

## 8. Liên kết tài liệu với quan sát, lineage và sự cố

Người trực thường bắt đầu từ **cảnh báo**, không bắt đầu từ repository. Vì vậy, cảnh báo nên có liên kết đến tài sản và runbook cụ thể, còn runbook dẫn đến dashboard, hệ thống log, lineage, lịch sử deploy, ticket và người phụ trách.

Một đường đi chẩn đoán hợp lý:

1. **Alert:** biết tài sản và SLO nào bị ảnh hưởng, mức ưu tiên, thời điểm phát hiện.
2. **Runbook:** biết điều kiện áp dụng, việc nên kiểm tra trước, cách xử lý an toàn và đường chuyển cấp.
3. **Lineage/catalog:** tìm nguồn, phép biến đổi và sản phẩm downstream bị ảnh hưởng.
4. **Code/commit/deploy:** xác định bản thay đổi mới có liên quan, không tự kết luận mã mới là nguyên nhân chỉ vì triển khai gần thời điểm lỗi.
5. **Incident record:** ghi diễn tiến, thao tác đã làm, bằng chứng kiểm thử, người phê duyệt và thời điểm phục hồi.
6. **Follow-up PR:** cập nhật kiểm thử, giám sát, runbook hoặc ADR nếu rút ra kiến thức/đánh đổi mới.

Đối với lỗi chất lượng dữ liệu, **không dùng thành công của một tác vụ kỹ thuật làm bằng chứng duy nhất rằng báo cáo đã đúng**. Cần so sánh theo quy tắc nghiệp vụ, kiểm tra freshness, completeness, uniqueness hoặc reconciliation phù hợp. Khi nghi ngờ số liệu ảnh hưởng quyết định tài chính, Data Owner/Steward tham gia xác nhận việc công bố.

### Sau sự cố: biến bài học thành thay đổi cụ thể

Giả sử dữ liệu revenue_daily trễ do nguồn hoàn tiền có bản ghi đến sau khung xử lý thông thường. Sau khi khắc phục:

- **Runbook:** bổ sung nhánh chẩn đoán “nguồn hoàn tiền đến trễ”, tiêu chí thực hiện backfill và ngưỡng escalation.
- **Kiểm thử:** thêm dữ liệu sát ranh giới ngày và dữ liệu hoàn tiền trễ, xác minh không bị bỏ sót hoặc tính trùng.
- **Giám sát:** điều chỉnh tín hiệu đo trễ nguồn và phân biệt lỗi dữ liệu với lỗi job nếu có bằng chứng.
- **ADR:** chỉ lập mới hoặc cập nhật quan hệ supersede khi tổ chức thực sự thay đổi chiến lược xử lý late event, chẳng hạn quyết định chuyển từ cửa sổ cố định sang thiết kế có correction/reconciliation.
- **Catalog:** cập nhật SLO, người phụ trách hoặc ghi chú về điều kiện độ mới nếu những cam kết này được thay đổi và phê duyệt.

Không nhất thiết mọi sự cố đều cần sửa toàn bộ loại tài liệu. Điều quan trọng là biến những thay đổi **có ý nghĩa sử dụng lại** thành sửa đổi có reviewer và bằng chứng, thay vì để chúng chỉ nằm trong tin nhắn của ca trực.

## 9. Quản lý vòng đời tài liệu

Một tài liệu tốt cũng có vòng đời:

| Trạng thái | Ý nghĩa | Hành động |
|---|---|---|
| **Draft / Proposed** | Chưa được phê duyệt hoặc chưa có hiệu lực | Ghi rõ người review và giới hạn dùng |
| **Active / Accepted** | Áp dụng cho phiên bản hệ thống được xác định | Dẫn từ README, catalog, alert và dashboard |
| **Needs review** | Có thay đổi code, người phụ trách hoặc hệ thống khiến nội dung có thể sai | Phân công xác minh trước khi dùng cho thao tác rủi ro |
| **Superseded / Deprecated** | Được thay thế bởi tài liệu hoặc quyết định mới | Ghi liên kết đến bản mới và lý do thay thế |
| **Archived** | Không dùng vận hành hiện tại nhưng giữ lịch sử | Bỏ khỏi điều hướng chính, vẫn truy vết được khi cần |

Không nên xóa sạch ADR cũ chỉ vì phương án đã thay đổi; lịch sử giúp hiểu ràng buộc và quyết định trước đây. Với runbook cho pipeline đã ngừng hoạt động, cần đánh dấu hết hiệu lực và dỡ liên kết khỏi cảnh báo đang chạy để tránh chỉ dẫn nhầm.

### Tần suất rà soát và tác nhân kích hoạt

Có thể lập lịch rà soát, chẳng hạn **mỗi quý đối với runbook của tài sản trọng yếu**; con số này chỉ là ví dụ quản trị. Quan trọng hơn là **kích hoạt rà soát theo sự kiện**: thay lịch điều phối, đổi SLO, bổ sung nguồn, thay quyền truy cập, thay adapter dbt, thay nền tảng Spark, sau incident, chuyển nhóm trực hoặc sau một lần diễn tập thất bại.

Trường **last_reviewed_at** có ích nhưng không thay bằng chứng. Nên ghi người rà soát, phiên bản deploy liên quan, thao tác/đường dẫn đã thử và phần nào chưa được xác minh. Một tài liệu vừa đổi ngày nhưng link tới dashboard đã chết vẫn là tài liệu kém chất lượng.

## 10. Bài thực hành: tài liệu hóa thay đổi pipeline doanh thu

### Tình huống

Một pipeline giả định có luồng:

1. **Spark ingestion** đọc sự kiện đơn hàng và hoàn tiền vào vùng silver.
2. **dbt model fct_revenue_daily** tổng hợp doanh thu ròng theo ngày và vùng vào bảng **gold.revenue_daily**.
3. **Orchestrator** chạy mỗi ngày; dữ liệu của ngày trước cần hoàn tất trước **08:30 Asia/Ho_Chi_Minh**.
4. **Finance** sử dụng dashboard; **Data Engineering** phụ trách vận hành; nhóm dữ liệu Finance phê duyệt định nghĩa chỉ số.

Hiện tại README chỉ nói “chạy job hằng ngày”. Không có runbook khi dữ liệu trễ; một thay đổi mới định sử dụng cửa sổ nạp bổ sung để nhận sự kiện hoàn tiền đến muộn. Thành viên đề xuất sửa Spark và dbt, nhưng chưa ghi tác động tới thời hạn xử lý, đối soát, chi phí hay rollback.

### Nhiệm vụ

1. Đề xuất ít nhất **bốn tệp hoặc mục tài liệu** nên tạo/cập nhật cùng pull request; nêu người review phù hợp.
2. Viết **bốn mục trọng tâm** của ADR về quyết định thay đổi cách xử lý late refund, gồm ít nhất hai phương án và một đánh đổi có thể đo.
3. Thiết kế **runbook cho cảnh báo 08:45**: điều kiện kích hoạt, ba kiểm tra chỉ đọc, hai nhánh xử lý, điều kiện dừng/chuyển cấp và ba tiêu chí xác nhận phục hồi.
4. Chọn ít nhất **ba kiểm tra CI/CD** liên quan đến thay đổi này. Giải thích kiểm tra nào cần con người xác nhận.
5. Sau khi triển khai, mô tả cách xác định runbook đang đọc tương ứng với phiên bản pipeline chạy tại production.

Hãy tự làm trước khi xem gợi ý.

### Gợi ý tự đối chiếu

**Tài liệu liên quan:** README cập nhật điểm vào và lịch chạy; data contract/model YAML mô tả trường, mức chi tiết và chất lượng; tài liệu kiến trúc thể hiện luồng và late refund; runbook hướng kiểm tra trễ và backfill; ADR lưu lý do chọn chiến lược xử lý; tài liệu SLO/cảnh báo có thể cần sửa nếu cam kết thay đổi. Reviewer gồm Data Engineering, Finance Owner/Steward, nhóm vận hành hoặc bảo mật khi có tác động tương ứng.

**ADR:** bối cảnh là hoàn tiền đến muộn làm lệch số liệu; phương án A là giữ cửa sổ cũ và làm correction thủ công, phương án B là mở cửa sổ xử lý/reconciliation tự động có kiểm soát. So sánh tỷ lệ sự kiện trễ bị bỏ sót, độ trễ hoàn tất, chi phí chạy lại và nguy cơ trùng bản ghi; quyết định phải nêu điều kiện idempotency và khi nào cần đánh giá lại.

**Runbook:** kiểm tra job có còn chạy không, freshness của nguồn hoàn tiền và kết quả dbt/test; phân biệt **chậm nguồn** với **lỗi biến đổi**. Không retry khi đang có lần chạy đồng thời hoặc chưa biết liệu ghi lại partition có tạo trùng. Sau xử lý, xác minh phân vùng mục tiêu đầy đủ, chỉ số khớp đối soát và người dùng nhận thông báo về thời gian trễ.

**CI/CD:** lint/link check tài liệu, data contract/schema check, test với sự kiện late refund và kiểm tra runbook cho pipeline trọng yếu. CI không tự xác nhận định nghĩa doanh thu hay mức độ chấp nhận rủi ro; Finance Owner và người vận hành cần review. Sau triển khai, liên kết runbook với release/commit đã deploy và xác nhận link từ alert trỏ đến bản tài liệu phù hợp.

## 11. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Tài liệu chỉ viết lúc dự án bắt đầu | Mã thay đổi nhưng hướng dẫn cũ | Đặt cập nhật tài liệu trong định nghĩa hoàn thành và checklist PR |
| README chứa toàn bộ lệnh vận hành | Khó tìm đúng nhánh xử lý, khó rà soát | Tách runbook theo sự cố, README chỉ dẫn tới nơi cần đọc |
| ADR chỉ ghi “chọn Spark/dbt vì phổ biến” | Không biết vì sao phương án phù hợp với yêu cầu | Nêu ràng buộc, phương án, bằng chứng và đánh đổi |
| Sửa ADR cũ thành quyết định mới | Mất lịch sử kiến trúc | Tạo ADR mới, liên kết supersedes và giữ dấu vết |
| Runbook đưa lệnh ghi dữ liệu nhưng không có tiền kiểm | Dễ ghi đè, chạy trùng, tác động sai môi trường | Ghi điều kiện, phạm vi, phê duyệt, xác minh và rollback |
| Link đến dashboard/ticket cá nhân | Người trực khác không truy cập được | Dùng đường dẫn nhóm, thử quyền truy cập trong diễn tập |
| Chỉ lint Markdown và coi là đủ | Câu chữ hợp lệ nhưng logic khôi phục sai | Có reviewer nghiệp vụ/vận hành và diễn tập tình huống |
| Nhân bản schema/Owner thủ công ở nhiều nơi | Các bản mô tả chênh nhau | Chỉ định nguồn sự thật, sinh/đồng bộ metadata tự động khi phù hợp |
| Đưa secret và payload thật vào ví dụ lỗi | Lộ thông tin nhạy cảm qua repo và trang tài liệu | Dùng dữ liệu giả lập, quét secret và quản lý đường dẫn an toàn |
| Runbook không gắn phiên bản | Chỉ dẫn có thể áp dụng cho code chưa triển khai | Liên kết commit, tag, release hoặc phiên bản docs với deploy |

## 12. Checklist áp dụng trong dự án Data Engineering

- [ ] README trả lời được dự án làm gì, chạy/kiểm tra thế nào và tìm tài liệu sâu ở đâu.
- [ ] Dataset, luồng nạp, phép biến đổi và data product có contract hoặc metadata rõ ràng.
- [ ] Pipeline trọng yếu có runbook truy cập được từ cảnh báo, chứa điều kiện tiên quyết và cách escalation.
- [ ] Mọi thao tác retry/backfill/rollback có phạm vi, tiền kiểm, kiểm chứng và đường dừng an toàn.
- [ ] ADR lưu các quyết định kiến trúc có đánh đổi; quyết định thay thế có liên kết lịch sử.
- [ ] Quy trình PR yêu cầu đánh giá tác động lên docs, test, SLO, lineage và người dùng.
- [ ] CI kiểm tra cú pháp, liên kết, secret và các ràng buộc contract có thể tự động hóa.
- [ ] Người review kỹ thuật, nghiệp vụ và vận hành được phân công phù hợp với nội dung đổi.
- [ ] Tài liệu production phản ánh đúng bản mã và cấu hình đã triển khai, không chỉ commit mới nhất.
- [ ] Sau incident hoặc diễn tập, bài học được chuyển thành cập nhật runbook, kiểm thử hoặc ADR khi cần.
- [ ] Tài liệu hết hiệu lực được đánh dấu và không còn là điểm đến của cảnh báo đang hoạt động.

**Ghi nhớ:** quản lý tài liệu cùng mã nguồn giúp Data Engineering biến kiến thức thiết kế và kinh nghiệm vận hành thành tài sản có phiên bản, review và kiểm chứng. README giúp người mới tìm đường; ADR giữ lý do quyết định; runbook dẫn cách xử lý sự cố; data contract và metadata mô tả điều có thể tin cậy. Khi cùng đi qua vòng đời DataOps, chúng làm cho thay đổi pipeline **dễ hiểu, có thể vận hành và có thể truy vết**.
