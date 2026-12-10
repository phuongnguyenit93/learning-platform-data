# Phân tích chỉ số theo nhóm để tránh che khuất lỗi cục bộ

**Chương:** Mô hình đo lường  
**Module:** `DATA_QUALITY`

Một pipeline xử lý 10.000 sự kiện đơn hàng trong ngày và báo cáo **98,21% sự kiện sẵn sàng trong 5 phút**. Nếu mục tiêu chung là 98%, dashboard có thể hiển thị màu xanh. Tuy nhiên, khi tách theo nguồn, luồng `WEB` đạt 99% còn luồng `POS` chỉ đạt **20%**. Đa số sự kiện đến từ WEB đã che khuất một sự cố nghiêm trọng ở POS.

Trong đánh giá chất lượng dữ liệu, số tổng hợp chỉ là **một góc nhìn**. Cần phân tích các chỉ số theo **nhóm dữ liệu có ý nghĩa nghiệp vụ** (*segmentation*, *stratification*) để tìm nơi lỗi tập trung, xác định mức độ ảnh hưởng và tránh đưa ra quyết định sai. Cách tiếp cận này áp dụng không chỉ cho **tính kịp thời**, mà còn cho **độ đầy đủ, hợp lệ, chính xác, nhất quán và duy nhất**.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao tỷ lệ đạt toàn cục có thể che giấu nhóm dữ liệu chất lượng thấp.
2. Lựa chọn chiều phân nhóm có ý nghĩa theo **nguồn, tenant, kênh, phiên bản, thời gian, loại giao dịch** và các yếu tố tác động đến quyết định nghiệp vụ.
3. Tính đúng **tử số, mẫu số và tỷ lệ ở từng nhóm**, rồi tổng hợp theo trọng số; phân biệt trung bình nhóm, trung bình trọng số và phân vị.
4. Nhận diện thay đổi cơ cấu dữ liệu có thể tạo **nghịch lý Simpson** khi so sánh các kỳ.
5. Viết SQL và Java để đo, khoanh vùng, cảnh báo và xử lý các nhóm lỗi, kể cả nhóm nhỏ hoặc thiếu dữ liệu.
6. Thiết kế báo cáo và quy tắc giám sát kết hợp chỉ số tổng thể với những nhóm nghiệp vụ quan trọng.

## 1. Vì sao chỉ số toàn cục có thể gây hiểu lầm?

Xét tập dữ liệu minh họa gồm các **sự kiện logic đã chuẩn hóa và khử lặp**. Một sự kiện được tính là đạt nếu dữ liệu sẵn sàng cho hệ thống ra quyết định **trong không quá 5 phút** sau khi phát sinh; timestamp thiếu hoặc đảo chiều được tính là **không đạt**.

| Nguồn | Tổng sự kiện đủ điều kiện | Đạt trong 5 phút | Không đạt | Tỷ lệ đạt |
| --- | ---: | ---: | ---: | ---: |
| WEB | 9.900 | 9.801 | 99 | **99,00%** |
| POS | 100 | 20 | 80 | **20,00%** |
| **Toàn bộ** | **10.000** | **9.821** | **179** | **98,21%** |

Tỷ lệ tổng thể được tính theo số sự kiện, không phải trung bình đơn giản của các phần trăm nhóm:

\[
\text{Tỷ lệ đạt chung}
=\frac{9\,801+20}{9\,900+100}\times100\%
=98{,}21\%.
\]

Nếu yêu cầu sơ bộ của toàn bộ pipeline là **ít nhất 98%**, kết quả chung **đạt**. Nhưng trong **100 sự kiện POS**, có tới **80 sự kiện không đạt**. Nếu POS đang phục vụ quyết định thanh toán tại quầy, báo cáo “pipeline đạt 98%” không đủ để quyết định hệ thống an toàn cho mục đích đó.

### Ba kết luận khác nhau từ cùng một dữ liệu

- **Mức toàn cục:** 98,21% sự kiện đạt theo định nghĩa hiện tại; nếu ngưỡng tổng thể 98% đã được phê duyệt, chỉ số chung vượt ngưỡng.
- **Mức nhóm:** POS đạt 20%, khác xa WEB đạt 99%; cần đánh giá liệu POS có yêu cầu SLA giống WEB hay có ngoại lệ được duyệt.
- **Mức tác động:** số sự kiện không đạt là 99 ở WEB và 80 ở POS. WEB có **nhiều lỗi tuyệt đối hơn**, trong khi POS có **tỷ lệ lỗi cao hơn rất nhiều**; cả hai góc nhìn đều hữu ích khi ưu tiên khắc phục.

Một chỉ số tổng thể cao **không cho phép kết luận mọi nhóm đều đạt**. Chỉ số nhóm cũng chưa chứng minh nguyên nhân: trễ ở POS có thể do thiết bị, đường truyền, lịch đồng bộ, cấu hình timestamp hoặc luồng xử lý khác.

## 2. Chọn nhóm phân tích dựa vào mục đích sử dụng

**Nhóm phân tích** là tập con xác định bởi một hoặc nhiều thuộc tính phù hợp với câu hỏi chất lượng dữ liệu. Việc phân nhóm phải phản ánh **cách dữ liệu được tạo ra, biến đổi, phục vụ nghiệp vụ và bị ảnh hưởng khi lỗi**.

| Chiều nhóm | Câu hỏi cần trả lời | Ví dụ vấn đề có thể lộ ra |
| --- | --- | --- |
| `source_system` | Lỗi tập trung ở hệ thống nguồn nào? | POS trễ, WEB ổn định. |
| `tenant_id` / khách hàng tổ chức | Một tenant có vấn đề nhưng toàn hệ thống không? | Một đối tác gửi ID thiếu thường xuyên. |
| `channel` / phương thức tiếp nhận | API, batch hay streaming khác nhau ra sao? | Batch gửi dữ liệu đúng nhưng quá muộn cho mục đích gần thời gian thực. |
| `event_type` / loại giao dịch | Quy tắc có phụ thuộc nghiệp vụ không? | Giao dịch hoàn tiền được phép có số tiền âm. |
| Phiên bản schema/app/connector | Lỗi bắt đầu sau phiên bản nào? | Currency mới chưa được mapping. |
| Khu vực/đơn vị vận hành | Lỗi chỉ xảy ra ở điểm bán, khu vực cụ thể? | Nhóm thiết bị tại một cửa hàng mất kết nối. |
| Giờ/ngày/ca vận hành | Lỗi tăng lúc nào, có đồng bộ với job không? | Lag tăng trong cửa sổ chạy batch cuối ngày. |
| Trạng thái vòng đời | Bản ghi mới, cập nhật, hủy hay hoàn có khác nhau? | Trạng thái thanh toán không nhất quán khi cập nhật. |
| Độ tuổi và giá trị giao dịch | Lỗi có tập trung ở nhóm rủi ro cao? | Đơn giá trị cao có tỷ lệ sai đối soát lớn. |

Chọn nhóm theo ba tiêu chí: **có ý nghĩa với mục đích sử dụng**, **có khả năng dẫn đến hành động cụ thể**, và **được đo từ cột đáng tin cậy**. Không nên phân nhóm theo mọi trường có sẵn chỉ để tìm một tỷ lệ nổi bật; quá nhiều nhóm làm tăng cảnh báo ngẫu nhiên và khó xác định chủ sở hữu.

### 2.1. Phân nhóm phải gắn với đúng grain và khóa

Giả sử bảng `order_events` chứa một dòng cho mỗi **sự kiện logic**; bảng `orders_current` chứa một dòng cho mỗi **đơn hàng hiện tại**; bảng `order_lines` chứa một dòng cho mỗi **dòng sản phẩm**.

- Tỷ lệ sự kiện đến đúng hạn sử dụng mẫu số là **sự kiện logic đủ điều kiện**.
- Tỷ lệ đơn hàng trùng trong snapshot dùng khóa nghiệp vụ của **đơn hàng**, chẳng hạn `(tenant_id, source_system, order_id)`.
- Tỷ lệ dòng sản phẩm trùng phải xét khóa **dòng hàng**, có thể gồm `line_id`.
- Khi đánh giá sự kiện nhận lại từ nguồn, cần tách **số lần tiếp nhận vật lý** với **số sự kiện logic** sau khi xác minh `event_id`.

Nếu cùng một đối tượng nằm trong nhiều nhóm do dữ liệu nhiều dòng hoặc do phân loại chồng lấn, **không cộng số đối tượng phân biệt giữa các nhóm**. Ví dụ số khách hàng duy nhất theo từng kênh không thể cộng thành số khách hàng duy nhất toàn hệ thống nếu một khách mua cả trên WEB và POS.

### 2.2. Giữ riêng nhóm thiếu thông tin

Nếu `source_system` rỗng, không được loại bản ghi đó khỏi mẫu số rồi báo rằng mọi nguồn đều đạt. Hãy tạo nhóm **UNKNOWN_SOURCE**, thống kê riêng độ phủ của thuộc tính nhóm và điều tra xem nguồn nào đã gửi dữ liệu thiếu.

Nếu một nhóm **không có bản ghi** trong kỳ, tỷ lệ là **không xác định** (`NO_DATA`), không tự đặt 100%. Một nguồn hoàn toàn ngừng gửi sự kiện có thể khiến chất lượng của những nguồn còn lại trông tốt hơn, trong khi hệ thống đang thiếu dữ liệu nghiêm trọng.

## 3. Công thức tính chỉ số theo nhóm

Với nhóm \(g\), đặt:

- \(N_g\): tổng số **đối tượng đủ điều kiện** của nhóm trong kỳ đo.
- \(P_g\): số đối tượng của nhóm **đạt** đúng quy tắc đã định nghĩa.
- \(F_g=N_g-P_g\): số đối tượng **không đạt**, nếu quy tắc có đúng hai trạng thái đạt/không đạt.
- \(r_g=P_g/N_g\) với \(N_g>0\): tỷ lệ đạt của nhóm.

Khi các nhóm **rời nhau**, bao phủ hết phạm vi và mọi nhóm sử dụng **cùng định nghĩa đạt**:

\[
r_{\text{toàn bộ}}
=\frac{\sum_g P_g}{\sum_g N_g}
=\frac{\sum_g N_g r_g}{\sum_g N_g}.
\]

Đây là **trung bình trọng số theo mẫu số**, không phải trung bình cộng tỷ lệ của các nhóm. Trong ví dụ:

\[
\text{Trung bình đơn giản}=(99\%+20\%)/2=59{,}5\%
\]

khác **98,21%** vì hai nhóm không có cùng số lượng.

| Phép tóm tắt | Tính thế nào | Khi nào dùng |
| --- | --- | --- |
| **Tỷ lệ chung theo đối tượng** | Tổng số đạt / tổng số đủ điều kiện. | Đo tình trạng của **một sự kiện chọn ngẫu nhiên** trong quần thể quan sát. |
| **Tỷ lệ trung bình giữa các nhóm** | Trung bình các tỷ lệ nhóm, khi việc cho **mỗi nhóm trọng số bằng nhau** có ý nghĩa. | Theo dõi công bằng giữa nguồn/đối tác; phải ghi rõ là *macro average*. |
| **Tỷ lệ xấu nhất của nhóm trọng yếu** | Giá trị nhỏ nhất trong các nhóm được chỉ định, kèm mẫu số. | Điều kiện không cho phép một nguồn quan trọng bị lỗi nặng. |
| **Số lỗi tuyệt đối** | \(F_g\) và \(\sum_gF_g\) nếu nhóm rời nhau. | Lập kế hoạch xử lý số bản ghi lỗi/ảnh hưởng khách hàng. |
| **Phân vị độ trễ p95/p99** | Tính từ **giá trị độ trễ của các bản ghi đủ điều kiện**. | Phát hiện đuôi phân bố; **không lấy trung bình p95 của các nhóm** làm p95 toàn hệ thống. |

**Điều kiện quan trọng:** nếu mỗi nhóm dùng một ngưỡng khác nhau vì nhu cầu khác nhau (ví dụ batch 24 giờ, realtime 5 phút), cần định nghĩa chỉ số chung rõ ràng là “đạt SLA áp dụng cho bản ghi”, và báo riêng từng SLA. Không nên so tỷ lệ “đạt 5 phút” với tỷ lệ “đạt 24 giờ” như thể đo cùng mức kịp thời.

### Ba giá trị cần luôn đặt cạnh phần trăm

1. **Mẫu số và số không đạt:** nhóm có 1/2 lỗi là 50% nhưng khác 5.000/10.000 lỗi về mức ảnh hưởng.
2. **Số bản ghi không đủ điều kiện đo:** trường thời gian không hợp lệ hoặc thiếu tham chiếu không nên bị loại một cách im lặng.
3. **Thời điểm chốt và phạm vi:** các sự kiện đến muộn, backfill, thay đổi logic lọc có thể làm chỉ số đổi mà chất lượng nguồn chưa đổi.

## 4. Khi tổng thể cải thiện nhưng mọi nhóm đều xấu đi: nghịch lý Simpson

Vấn đề không chỉ xảy ra giữa các nguồn trong **cùng một kỳ**. Khi tỷ trọng nhóm thay đổi qua thời gian, tỷ lệ tổng thể có thể đi ngược chiều với từng nhóm, một hiện tượng thường gọi là **nghịch lý Simpson**.

Giả sử tỷ lệ đúng hạn của hai nguồn trong hai ngày:

| Kỳ | Nguồn | Tổng sự kiện | Đúng hạn | Tỷ lệ |
| --- | --- | ---: | ---: | ---: |
| Ngày 1 | WEB | 100 | 98 | **98%** |
| Ngày 1 | POS | 900 | 810 | **90%** |
| **Ngày 1** | **Tất cả** | **1.000** | **908** | **90,8%** |
| Ngày 2 | WEB | 900 | 873 | **97%** |
| Ngày 2 | POS | 100 | 89 | **89%** |
| **Ngày 2** | **Tất cả** | **1.000** | **962** | **96,2%** |

Từ ngày 1 sang ngày 2:

- WEB **giảm 98% → 97%**.
- POS **giảm 90% → 89%**.
- Toàn hệ thống lại **tăng 90,8% → 96,2%** vì tỷ trọng chuyển từ POS sang WEB, nhóm vốn có tỷ lệ đạt cao hơn.

Nếu chỉ nhìn tỷ lệ tổng thể, nhóm vận hành có thể tuyên bố “chất lượng cải thiện 5,4 điểm phần trăm”, trong khi **cả hai nguồn đều suy giảm 1 điểm phần trăm**.

### 4.1. So sánh theo cơ cấu cố định

Một cách bổ sung là chuẩn hóa theo **trọng số tham chiếu cố định** đã được chọn theo mục đích phân tích, ví dụ 50% WEB và 50% POS:

| Chỉ số | Ngày 1 | Ngày 2 | Biến động |
| --- | ---: | ---: | ---: |
| Tỷ lệ chung theo cơ cấu thực tế | 90,8% | 96,2% | **+5,4 điểm %** |
| Tỷ lệ chuẩn hóa: 0,5 × WEB + 0,5 × POS | **94%** | **93%** | **−1 điểm %** |

**Trọng số 50/50 chỉ dùng để minh họa.** Trong thực tế cần xác định cơ cấu tham chiếu hợp lý (ví dụ kỳ gốc, kế hoạch sản lượng, mức độ phơi nhiễm nghiệp vụ) và giữ ổn định khi so sánh. Tỷ lệ chuẩn hóa trả lời một câu hỏi **khác** tỷ lệ quan sát thực tế; nên hiển thị cả hai, kèm giải thích mục đích.

**Bài học:** khi dashboard có thay đổi lớn, kiểm tra đồng thời **tỷ lệ trong từng nhóm**, **sản lượng của nhóm** và **cơ cấu tổng thể**. Không suy ra nguyên nhân từ mỗi biểu đồ tỷ lệ chung.

## 5. Quy trình phân tích nhóm có thể tái lập

~~~mermaid
flowchart TD
    A[Mục đích sử dụng và rủi ro nghiệp vụ] --> B[Chốt grain, khóa, phạm vi, thời điểm chốt]
    B --> C[Định nghĩa tử số, mẫu số và điều kiện đạt]
    C --> D[Đo toàn cục + từng nhóm + nhóm thiếu nhãn]
    D --> E[Kiểm tra cỡ mẫu, tỷ trọng và biến động cơ cấu]
    E --> F{Có nhóm rủi ro hoặc bất thường?}
    F -->|Có| G[Khoanh vùng nguồn, phiên bản, thời gian, loại nghiệp vụ]
    F -->|Không| H[Giám sát và so sánh kỳ sau]
    G --> I[Đối soát nguồn, log, rule và nguyên nhân]
    I --> J[Ưu tiên xử lý, cách ly/sửa nguồn/nạp bù]
    J --> H
~~~

Một lần phân tích nên được ghi lại theo thứ tự:

1. **Chốt câu hỏi:** ví dụ “Mọi nguồn đang phục vụ chống gian lận có đáp ứng ngưỡng 5 phút không?”.
2. **Chốt grain và đối tượng:** một sự kiện logic duy nhất; ID gửi lặp đã được xử lý theo quy tắc, không lẫn với tổng lần nạp thô.
3. **Chốt điều kiện đạt:** thời điểm sẵn sàng trừ thời điểm phát sinh nằm trong khoảng từ 0 đến 5 phút; thiếu hoặc đảo chiều timestamp được gắn nhãn lỗi riêng.
4. **Chốt mẫu số:** tất cả sự kiện logic trong phạm vi mà **đáng lẽ phải được đánh giá**, đồng thời công bố phần chưa quan sát/không truy vết được.
5. **Phân nhóm:** bắt đầu bằng source và thời gian, mở rộng đến tenant, event_type, phiên bản nếu một nhóm có dấu hiệu lỗi.
6. **Kiểm tra khả năng so sánh:** cùng điều kiện loại trừ, múi giờ, khoảng thời gian, source contract, phiên bản rule, thời điểm chốt.
7. **Ghi bằng chứng và quyết định:** chỉ số, mẫu số, nhóm ảnh hưởng, ngưỡng được phê duyệt, người phụ trách, bước xác minh và cách giám sát sau sửa.

## 6. SQL: tính tỷ lệ toàn cục và theo nguồn bằng cùng một quy tắc

Ví dụ sử dụng PostgreSQL, bảng `order_events_dedup` có **một dòng cho mỗi sự kiện logic** và các cột:

~~~text
tenant_id TEXT
source_system TEXT
event_id TEXT
channel TEXT
event_type TEXT
event_at TIMESTAMPTZ
ready_at TIMESTAMPTZ
ingested_at TIMESTAMPTZ
order_id TEXT
customer_id TEXT
currency TEXT
total_amount NUMERIC(14,2)
~~~

**Giả định:** khóa `(tenant_id, source_system, event_id)` đã được kiểm chứng và dedup; `event_at` được hệ thống nguồn cam kết có mặt ở bảng đã chuẩn hóa này; `ready_at` là lúc dữ liệu **thực sự sẵn sàng cho hệ thống cần sử dụng**. Nếu event_at có thể thiếu, phải đo riêng **tỷ lệ thiếu event_at ở tầng tiếp nhận trước khi lọc**. Sự kiện chưa có ready_at tại thời điểm chốt được tính **không đạt**. Khoảng ngày ví dụ theo giờ Việt Nam, cuối khoảng **không bao gồm**.

### 6.1. Truy vấn tỷ lệ theo nguồn cùng hàng tổng

~~~sql
WITH scoped AS (
    SELECT
        COALESCE(
            NULLIF(BTRIM(source_system), ''),
            '__MISSING_SOURCE__'
        ) AS source_group,
        event_at,
        ready_at
    FROM order_events_dedup
    WHERE event_at >= TIMESTAMPTZ '2026-11-01 00:00:00+07'
      AND event_at <  TIMESTAMPTZ '2026-11-02 00:00:00+07'
      AND ingested_at <= TIMESTAMPTZ '2026-11-02 06:00:00+07'
), flagged AS (
    SELECT
        source_group,
        CASE
            WHEN ready_at IS NULL OR ready_at < event_at THEN 0
            WHEN ready_at <= event_at + INTERVAL '5 minutes' THEN 1
            ELSE 0
        END AS on_time,
        CASE
            WHEN ready_at IS NULL OR ready_at < event_at THEN 1
            ELSE 0
        END AS invalid_or_missing_ready_at
    FROM scoped
)
SELECT
    CASE WHEN GROUPING(source_group) = 1
         THEN '__TOTAL__' ELSE source_group END AS group_name,
    COUNT(*) AS eligible_events,
    COALESCE(SUM(on_time), 0) AS on_time_events,
    COUNT(*) - COALESCE(SUM(on_time), 0) AS failed_events,
    COALESCE(SUM(invalid_or_missing_ready_at), 0)
        AS invalid_or_missing_ready_at_events,
    ROUND(
        100.0 * SUM(on_time) / NULLIF(COUNT(*), 0), 2
    ) AS on_time_pct
FROM flagged
GROUP BY ROLLUP(source_group)
ORDER BY GROUPING(source_group), source_group;
~~~

**Điểm cần đọc đúng:**

- `ROLLUP(source_group)` trả về **từng nguồn và hàng tổng** từ cùng một tập `flagged` và **cùng một điều kiện đạt**; hàng tổng có nhãn `__TOTAL__`.
- Mỗi sự kiện góp **một lần vào một nhóm nguồn**. Với giả định nhóm rời nhau, tổng `eligible_events` của các nhóm bằng mẫu số hàng tổng.
- `__MISSING_SOURCE__` được giữ như nhóm riêng. Không được âm thầm loại dòng thiếu source để nâng tỷ lệ.
- `invalid_or_missing_ready_at_events` cho biết số sự kiện không thể xác nhận độ trễ vì thiếu hoặc đảo chiều thời gian; chúng nằm trong `failed_events` để tránh báo đạt giả. Có thể tách tiếp “thiếu” và “đảo chiều” thành các rule riêng.
- Với cửa sổ 1 ngày và thời điểm chốt 06:00 ngày sau, cần ghi rõ các sự kiện **chưa xuất hiện ở bảng dedup** không có trong mẫu số này; muốn đánh giá completeness bản ghi phải đối soát thêm danh sách/manifest từ nguồn.
- **Chỉ số được đo theo thời điểm phát sinh**; sự kiện đến quá muộn sau thời điểm chốt có thể làm kết quả kỳ đo thay đổi khi chạy lại. Phải ghi `as_of` và chính sách nạp bù/đóng sổ.

**Lưu ý về ngưỡng:** ngưỡng 5 phút chỉ là ví dụ. Nếu WEB và POS có hợp đồng SLA khác nhau, định nghĩa chỉ số theo từng SLA và nêu rõ trước khi dùng hàng tổng.

### 6.2. Đào sâu hai chiều: nguồn × kênh

Sau khi nhận diện POS là nhóm cần chú ý, phân tích thêm theo kênh để tìm khu vực ảnh hưởng. Đừng biến nhóm có quá ít dòng thành bằng chứng chắc chắn về nguyên nhân.

~~~sql
WITH scoped AS (
    SELECT
        COALESCE(NULLIF(BTRIM(source_system), ''),
                 '__MISSING_SOURCE__') AS source_group,
        COALESCE(NULLIF(BTRIM(channel), ''),
                 '__MISSING_CHANNEL__') AS channel_group,
        event_at, ready_at
    FROM order_events_dedup
    WHERE event_at >= TIMESTAMPTZ '2026-11-01 00:00:00+07'
      AND event_at <  TIMESTAMPTZ '2026-11-02 00:00:00+07'
      AND ingested_at <= TIMESTAMPTZ '2026-11-02 06:00:00+07'
)
SELECT
    source_group,
    channel_group,
    COUNT(*) AS n,
    COUNT(*) FILTER (
        WHERE ready_at IS NOT NULL
          AND ready_at >= event_at
          AND ready_at <= event_at + INTERVAL '5 minutes'
    ) AS passed,
    COUNT(*) FILTER (
        WHERE ready_at IS NULL OR ready_at < event_at
    ) AS bad_timestamp,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE ready_at IS NOT NULL
              AND ready_at >= event_at
              AND ready_at <= event_at + INTERVAL '5 minutes'
        ) / NULLIF(COUNT(*), 0), 2
    ) AS pass_pct,
    CASE WHEN COUNT(*) < 50 THEN 'REVIEW_SMALL_SAMPLE'
         ELSE 'SUFFICIENT_VOLUME_FOR_SCREENING'
    END AS volume_note
FROM scoped
GROUP BY source_group, channel_group
ORDER BY n DESC, source_group, channel_group;
~~~

Điểm cắt **50 bản ghi** là một **quy ước gợi ý để sàng lọc**, không phải ngưỡng thống kê có hiệu lực cho mọi bài toán. Nhóm nhỏ vẫn phải hiển thị và có thể cần điều tra ngay nếu liên quan lỗi tiền, gian lận hoặc đối tác trọng yếu. Với nhóm nhỏ, có thể dùng cửa sổ gộp nhiều ngày, khoảng tin cậy, mẫu kiểm chứng có chủ đích và bằng chứng định tính thay vì tuyên bố tỷ lệ dao động là cải thiện/suy giảm chắc chắn.

### 6.3. Phân tích các chiều chất lượng khác theo nhóm

Phương pháp giống nhau nhưng **định nghĩa đạt, grain và mẫu số khác nhau**:

| Chiều | Quy tắc gợi ý | Nhóm cần so | Điều không được suy ra |
| --- | --- | --- | --- |
| **Đầy đủ** | Đơn hàng cần liên hệ khách có `customer_id` hiện diện theo quy tắc. | Nguồn × loại khách, kênh, tenant. | NULL của khách vãng lai chắc chắn là lỗi. |
| **Hợp lệ** | `currency` thuộc danh mục hỗ trợ; amount đúng theo loại giao dịch. | Source × event_type × schema_version. | Số tiền dương là số tiền chính xác. |
| **Chính xác** | Số tiền thu khớp giao dịch đối soát trong sai số đã duyệt. | Nguồn × loại tiền × phương thức thanh toán. | Không đối soát được thì mặc nhiên đúng. |
| **Nhất quán** | Trạng thái đơn và trạng thái thanh toán không mâu thuẫn ngoài độ trễ cho phép. | Source × vòng đời × độ tuổi cập nhật. | Hai hệ thống khác nhau tại một thời điểm bất kỳ chắc chắn sai. |
| **Duy nhất** | Một khóa nghiệp vụ trong snapshot chỉ có một dòng; event replay không gây xử lý lặp. | Tenant × source_system × batch/giờ. | Một đơn có nhiều dòng hàng là đơn trùng. |
| **Kịp thời** | Sự kiện sẵn sàng trong SLA của nhóm. | Nguồn × loại luồng × giờ/phiên bản. | Dữ liệu được nạp nhanh đồng nghĩa đã sẵn sàng cho người dùng. |

Với accuracy và completeness bản ghi, nhóm đối soát ở nguồn và bảng đích **phải khớp về khóa, phạm vi và thời điểm chốt**. Nếu nguồn không có danh sách sự kiện dự kiến, không thể kết luận “đủ 100% sự kiện” bằng bảng đích.

## 7. Java: tổng hợp tỷ lệ nhóm và ghi nhận nhóm không có dữ liệu

Khi kiểm soát chất lượng trong pipeline Java, có thể tổng hợp số liệu theo nguồn sau khi các bản ghi đã được gắn kết quả **đạt/không đạt** từ một rule nhất quán. Ví dụ Java 17+:

~~~java
import java.util.List;
import java.util.Map;
import java.util.TreeMap;

record Observation(String source, boolean passed) {}

final class QualityBySource {
    static final class Counter {
        long total;
        long passed;
        void add(boolean ok) {
            total++;
            if (ok) passed++;
        }
        Double rate() {
            return total == 0 ? null : (100.0 * passed / total);
        }
    }

    static Map<String, Counter> summarize(List<Observation> events) {
        Map<String, Counter> groups = new TreeMap<>();

        // Danh sách nguồn được kỳ vọng phải có dữ liệu theo hợp đồng.
        groups.put("WEB", new Counter());
        groups.put("POS", new Counter());

        for (Observation e : events) {
            String group = (e.source() == null || e.source().isBlank())
                    ? "__MISSING_SOURCE__" : e.source();
            groups.computeIfAbsent(group, ignored -> new Counter())
                  .add(e.passed());
        }
        return groups;
    }

    static String decision(Counter c, double targetPct) {
        if (c.total == 0) return "NO_DATA";
        if (c.total < 50) return "REVIEW_SMALL_SAMPLE";
        return c.rate() >= targetPct ? "PASS" : "FAIL";
    }
}
~~~

Ý nghĩa chính:

- `Counter` giữ **tử số và mẫu số**, vì chỉ lưu phần trăm sẽ không thể tổng hợp đúng.
- Nguồn được kỳ vọng (WEB/POS) được khởi tạo với mẫu số 0; nhóm không xuất hiện được đánh dấu **NO_DATA** thay vì đạt 100%.
- Ngưỡng 50 bản ghi và `targetPct` phải được cấu hình theo quyết định nghiệp vụ; nhóm nhỏ cần người xử lý xem xét, không tự động cho qua. Với rủi ro trọng yếu, một bản ghi sai vẫn có thể kích hoạt cảnh báo.
- Hàm trên giả định **mỗi observation là một đối tượng đủ điều kiện duy nhất**. Nếu luồng nhận sự kiện gửi lại, phải kiểm chứng idempotency trước khi tổng hợp. Trong hệ thống phân tán, nhiều partition cần cơ chế cộng counter hoặc lưu trạng thái nhất quán; mã ví dụ chỉ minh họa logic ở một tiến trình.
- Việc có đủ từng nguồn không được xác nhận chỉ bằng danh sách `WEB`/`POS`: phải so số lượng và thời hạn giao dữ liệu với manifest hoặc hợp đồng nguồn khi cần kiểm tra completeness.

## 8. Thiết kế dashboard và cảnh báo tránh che khuất lỗi cục bộ

Dashboard nên đặt **tổng thể và nhóm quan trọng cạnh nhau**, đồng thời hiển thị quy mô mẫu. Cách trình bày gợi ý:

| Phần màn hình | Nội dung cần có | Câu hỏi được trả lời |
| --- | --- | --- |
| Tổng quan | Tổng đạt/lỗi, mẫu số, kỳ đo, ngưỡng và số nhóm không có dữ liệu. | Toàn hệ thống đang ở mức nào? |
| Bảng nhóm | Mỗi nguồn/tenant: tổng, đạt, không đạt, tỷ lệ, trạng thái, xu hướng. | Nhóm nào đang lỗi và ảnh hưởng bao nhiêu? |
| Nhóm trọng yếu | Nhóm bắt buộc đạt ngưỡng riêng, bất kể tỷ lệ chung. | Có điểm nóng cần chặn xuất bản hoặc điều tra ngay không? |
| Biểu đồ theo thời gian | Số sự kiện và tỷ lệ lỗi theo giờ, nhóm, phiên bản. | Lỗi bắt đầu sau thay đổi hay trong một ca? |
| Chất lượng phép đo | Nhóm UNKNOWN, thiếu timestamp, nhóm NO_DATA, số bản ghi cách ly. | Chỉ số đẹp có phải do bỏ mất dữ liệu không? |
| Khả năng truy vết | rule_id, as_of, query_version, owner, issue_id và nguồn đối chiếu. | Có tái hiện và sửa được không? |

### Cảnh báo kết hợp nhiều điều kiện

Có thể định nghĩa các loại cảnh báo sau; mọi con số trong ví dụ là **ngưỡng cần phê duyệt**, không phải chuẩn áp dụng tự động:

1. **Ngưỡng chung:** tỷ lệ đạt toàn cục dưới 98% trong cửa sổ 15 phút.
2. **Ngưỡng từng nhóm:** một nguồn **trọng yếu** có tỷ lệ đạt dưới ngưỡng của chính nó.
3. **Số lỗi tuyệt đối:** số lỗi nghiêm trọng vượt giới hạn cho phép, kể cả khi phần trăm tổng thể vẫn cao.
4. **Mất dữ liệu của nhóm:** nguồn được kỳ vọng không gửi sự kiện trong kỳ, hoặc khối lượng thấp hơn cam kết.
5. **Bất thường so với baseline:** một nhóm có tỷ lệ lỗi tăng, độ trễ p95/p99 tăng hoặc thay đổi phân bố bất thường sau triển khai.

Tránh cảnh báo quá mức bằng việc có **thời gian duy trì vi phạm**, **phân nhóm chủ sở hữu**, kiểm soát trùng cảnh báo và xác nhận điều kiện mùa vụ. Ngược lại, không nên che lỗi có tác động lớn bằng một điều kiện cỡ mẫu tối thiểu cứng nhắc.

### Ưu tiên xử lý đúng nơi lỗi phát sinh

Giả sử tổng thể 98,21%, WEB 99% và POS 20%:

- Nên điều tra **nguồn POS** trước để xác minh cơ chế đồng bộ và thời gian sẵn sàng thực tế; đây là nhóm suy giảm nghiêm trọng.
- Đồng thời phân tích **99 sự kiện không đạt ở WEB** vì số sự kiện lỗi tuyệt đối của WEB cao hơn POS. Có thể đó là một ca mất kết nối khác.
- Khi phát hiện bản ghi bị trễ hoặc lỗi nghiêm trọng, cần lưu khóa tham chiếu, nguồn, thời điểm, phiên bản quy tắc và trạng thái **quarantine/retry/backfill** phù hợp; sửa pipeline nhưng không xóa im lặng dữ liệu gốc.
- Sau khắc phục, đo lại **cùng định nghĩa**, theo nhóm và tổng thể; báo cáo thay đổi số lượng, cơ cấu, ngưỡng và mẫu số.

## 9. Những bẫy khi phân tích dữ liệu theo nhóm

| Bẫy | Hậu quả | Cách tránh |
| --- | --- | --- |
| Chỉ giám sát tỷ lệ trung bình tổng thể. | Nguồn nhỏ nhưng lỗi nặng bị che. | Theo dõi nhóm quan trọng và các điểm nóng bất kể kết quả tổng. |
| Lấy trung bình đơn giản của các tỷ lệ nhóm để báo tỷ lệ toàn tập. | Sai khi kích thước nhóm khác nhau. | Cộng **tử số/mẫu số** hoặc dùng trọng số theo mẫu số. |
| Cộng số người dùng duy nhất từ các nhóm chồng lấn. | Đếm trùng một người qua nhiều nhóm. | Chỉ tổng hợp đối tượng phân biệt từ grain gốc hoặc tập union đúng. |
| So hai kỳ mà không xem thay đổi tỷ trọng nhóm. | Nhìn thấy cải thiện tổng thể dù từng nhóm đều xấu đi. | So từng nhóm và tính thêm chỉ số cơ cấu tham chiếu. |
| Trung bình các p95/p99 để có p95/p99 toàn hệ thống. | Sai phân bố độ trễ thực tế. | Tính lại phân vị trên dữ liệu gốc hoặc dùng thuật toán sketch phù hợp. |
| Bỏ dòng thiếu `source_system`/timestamp. | Tỷ lệ đạt tăng giả; lỗi bị ẩn. | Báo nhóm UNKNOWN và số không đủ điều kiện đo. |
| Nhóm không có dữ liệu được mặc định đạt 100%. | Bỏ sót nguồn ngừng gửi dữ liệu. | Trạng thái NO_DATA và đối soát khối lượng kỳ vọng. |
| Chia đến nhóm quá nhỏ rồi kết luận từ 1–2 dòng. | Tỷ lệ dao động ngẫu nhiên. | Kèm số lượng, khoảng tin cậy hoặc gộp kỳ, xác minh rủi ro nghiệp vụ. |
| Xem mọi outlier thống kê là lỗi nghiệp vụ. | Cảnh báo giả, loại dữ liệu hợp lệ. | Đối chiếu hợp đồng và nguồn có thẩm quyền. |
| Xem kết quả 100% của các dòng đã đến là đủ bản ghi. | Không nhận diện sự kiện bị mất từ nguồn. | Đối chiếu manifest, sequence và các kỳ nạp bù. |
| Sử dụng chung một ngưỡng cho realtime và batch. | Đánh giá sai mục đích sử dụng. | Gắn SLA theo loại luồng, thời điểm cần dữ liệu và mức rủi ro. |

## 10. Bài tập thực hành

Hệ thống có ba nguồn sự kiện trong một ngày. Quy tắc minh họa: một sự kiện logic đạt tính kịp thời nếu dữ liệu sẵn sàng trong tối đa **5 phút**; các nguồn được giả định cùng phục vụ một tác vụ và cùng dùng ngưỡng.

| Nguồn | Tổng sự kiện | Đúng hạn |
| --- | ---: | ---: |
| WEB | 8.000 | 7.920 |
| POS | 150 | 75 |
| PARTNER | 850 | 816 |

**Câu hỏi**

1. Tính tỷ lệ đạt của từng nguồn và toàn hệ thống; số sự kiện không đạt ở mỗi nguồn.
2. Giả sử ngưỡng chung **97%** và yêu cầu mỗi nguồn trọng yếu cũng phải đạt **97%**. Kết luận của ngưỡng chung và ngưỡng từng nguồn có giống nhau không?
3. Nếu PARTNER đột ngột không gửi sự kiện nhưng hai nguồn còn lại đạt tốt, có thể kết luận pipeline đang bình thường vì tỷ lệ đạt chung cao không? Cần đo thêm gì?
4. Chọn hai chiều nhóm tiếp theo để khoanh vùng vấn đề của POS. Nêu vì sao các chiều đó giúp hành động cụ thể.
5. Khi so sánh tỷ lệ giữa hai ngày mà tỷ trọng WEB/POS thay đổi mạnh, hãy nêu cách tránh diễn giải nhầm.
6. Giải thích vì sao việc cộng `COUNT(DISTINCT customer_id)` theo nguồn có thể không bằng số khách hàng duy nhất toàn hệ thống.

### Gợi ý đáp án

1. WEB: 7.920/8.000 = **99%**, **80** sự kiện không đạt. POS: 75/150 = **50%**, **75** không đạt. PARTNER: 816/850 = **96%**, **34** không đạt. Toàn hệ thống: tổng **9.000** sự kiện, **8.811** đúng hạn, tỷ lệ **97,90%**, có **189** không đạt.
2. **Ngưỡng chung đạt** vì 97,90% ≥ 97%; ngưỡng nhóm không đạt ở **POS** (50%) và **PARTNER** (96%). Kết luận tổng thể không thay thế điều kiện các nhóm trọng yếu.
3. **Không.** Phải biết nguồn nào **được kỳ vọng có dữ liệu**, số sự kiện/manifest từ PARTNER, thời hạn giao, trạng thái kết nối và số bản ghi bị cách ly. Không có dữ liệu không phải 100% đạt.
4. Có thể phân theo **giờ phát sinh** để xem POS trễ ở ca nào và theo **phiên bản connector/điểm bán** để tìm nhóm vừa triển khai hoặc mất mạng. Mỗi nhóm cần kèm mẫu số và thời điểm chốt.
5. So tỷ lệ **trong từng nguồn**, số lượng và tỷ trọng của nguồn qua hai ngày; tính thêm chỉ số theo **trọng số tham chiếu cố định** nếu mục đích là tách ảnh hưởng của thay đổi cơ cấu.
6. Vì một khách có thể xuất hiện ở nhiều nguồn; các tập khách hàng theo nguồn **chồng lấn**, nên cộng số `DISTINCT` riêng lẻ sẽ tính cùng một khách nhiều lần.

## Ghi nhớ

- Một chỉ số **toàn cục đạt ngưỡng** không chứng minh **mọi nhóm nghiệp vụ quan trọng đều đạt**.
- Luôn báo cùng lúc **tử số, mẫu số, tỷ lệ, số lỗi tuyệt đối, phạm vi, thời điểm chốt và nhóm thiếu dữ liệu**.
- Tỷ lệ toàn tập phải được tính từ **tổng số đạt/tổng số đủ điều kiện** trong các nhóm rời nhau; không lấy trung bình phần trăm nhóm tùy tiện.
- **Cơ cấu nhóm thay đổi** có thể làm tỷ lệ tổng thể tăng dù chất lượng **mọi nhóm đều giảm**; phải xem thêm tỷ lệ nhóm và cơ cấu tham chiếu.
- Phân vị độ trễ cần tính trên **phân bố gốc**, còn tính đầy đủ bản ghi, chính xác và nhất quán cần thêm **hợp đồng và dữ liệu đối soát nguồn**.
- Trong `DATA_QUALITY`, phân nhóm hỗ trợ phát hiện bất thường, ưu tiên nguồn lỗi, kiểm tra quy tắc bằng **SQL/Java**, quản lý bản ghi lỗi và giám sát pipeline theo đúng **mục đích sử dụng**.
