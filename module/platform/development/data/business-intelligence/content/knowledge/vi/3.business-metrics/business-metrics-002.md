# Xây dựng cây chỉ số gắn với mục tiêu và động lực kinh doanh

## 1. Vì sao cần cây chỉ số?

Một bảng điều khiển có thể cho biết doanh thu tháng này tăng 12%, nhưng con số đó chưa trả lời được **tăng vì đâu, bộ phận nào có thể tác động, và cần theo dõi gì để đạt mục tiêu tháng sau**. Cây chỉ số (*metric tree* hoặc *KPI tree*) giải quyết khoảng trống này bằng cách đặt một kết quả kinh doanh ở gốc, phân rã kết quả thành các thành phần đo lường được, rồi liên kết chúng với những đòn bẩy vận hành có người chịu trách nhiệm.

Trong Business Intelligence (BI), cây chỉ số là cầu nối giữa mục tiêu kinh doanh, định nghĩa dữ liệu và thiết kế báo cáo. Nhờ đó, nhóm có thể chọn đúng chỉ số cho Excel, Power BI, Tableau hoặc Looker thay vì đưa mọi trường dữ liệu lên dashboard.

Ví dụ, với một doanh nghiệp bán hàng trực tuyến, câu hỏi quản trị là: **“Muốn tăng doanh thu thuần lên ít nhất 1,2 tỷ đồng/tháng, nên ưu tiên thu hút thêm lượt truy cập, cải thiện khả năng tạo đơn, hay tăng giá trị mỗi đơn?”** Cây chỉ số giúp kiểm tra khả năng đạt mục tiêu và làm rõ giả thuyết cần thử nghiệm.

### Phân biệt các lớp trong cây

| Lớp | Câu hỏi trả lời | Ví dụ |
|---|---|---|
| **Mục tiêu kinh doanh** | Tổ chức cần đạt kết quả nào, vào thời điểm nào? | Doanh thu thuần đạt ít nhất 1,2 tỷ đồng/tháng. |
| **Chỉ số kết quả (lagging KPI)** | Kết quả đã xảy ra là bao nhiêu? | Doanh thu thuần, số đơn hoàn tất, lợi nhuận gộp. |
| **Thành phần phân rã** | Kết quả được tính từ những đại lượng nào? | Số đơn × giá trị đơn trung bình. |
| **Chỉ số dẫn dắt (leading indicator)** | Tín hiệu nào có thể dự báo hoặc ảnh hưởng kết quả? | Số phiên truy cập, tỷ suất đơn/phiên, tỷ lệ lỗi thanh toán. |
| **Đòn bẩy hành động** | Nhóm vận hành có thể thay đổi điều gì? | Cải thiện trang thanh toán, tối ưu nguồn truy cập, gợi ý sản phẩm bổ sung. |
| **Chỉ số rào chắn (guardrail)** | Điều gì không được xấu đi khi tối ưu mục tiêu? | Biên lợi nhuận gộp, tỷ lệ hoàn tiền, chi phí thu hút khách hàng. |

**Cần phân biệt hai loại liên kết:** quan hệ **đẳng thức toán học** phải đối soát được với dữ liệu; quan hệ **giả thuyết tác động** như “giảm lỗi thanh toán sẽ cải thiện tỷ suất đặt đơn” cần được kiểm chứng bằng phân tích hoặc thử nghiệm. Cây chỉ số tự nó không chứng minh quan hệ nhân quả.

## 2. Đi từ mục tiêu đến công thức phân rã

Quy trình thiết kế bắt đầu từ một quyết định kinh doanh, không bắt đầu từ danh sách trường dữ liệu sẵn có.

**Bước 1 — Phát biểu mục tiêu có phạm vi.** Ghi rõ chỉ số đích, mức đích, kỳ thời gian, kênh, đơn vị tiền và đối tượng. Ví dụ: “Doanh thu thuần từ website của các đơn được gắn với phiên truy cập trong tháng, tính bằng VND, đạt ít nhất 1.200.000.000 VND cho một kỳ tháng đã chốt dữ liệu”. Mục tiêu này cụ thể hơn câu “tăng doanh số”.

**Bước 2 — Chọn một chỉ số gốc có định nghĩa được thống nhất.** Ở ví dụ này, doanh thu thuần là tổng giá trị đơn sau giảm giá và hoàn tiền, không tính thuế và phí giao hàng thu hộ, đối với các đơn đã thanh toán thuộc phạm vi phân tích. Đơn hủy trước khi thanh toán không được tính. Nếu một đơn đã thanh toán sau đó được hoàn toàn bộ, đơn vẫn thuộc tập đơn đã thanh toán và có giá trị thuần bằng 0 sau đối soát; cách này giữ nhất quán giữa số đơn và giá trị bình quân.

**Bước 3 — Phân rã theo đẳng thức kiểm chứng được.** Với kênh website và các đơn có thể gắn với phiên truy cập:

\[
\text{Doanh thu thuần}=\text{Số đơn hợp lệ}\times\text{AOV thuần}
\]

\[
\text{Số đơn hợp lệ}=\text{Số phiên}\times\text{Tỷ suất đơn/phiên}
\]

Do đó:

\[
\boxed{\text{Doanh thu thuần}=\text{Số phiên}\times\text{Tỷ suất đơn/phiên}\times\text{AOV thuần}}
\]

Trong đó, **AOV thuần** (*Average Order Value*) là doanh thu thuần chia cho số đơn hợp lệ; **tỷ suất đơn/phiên** là số đơn hợp lệ chia cho số phiên. Đại lượng thứ hai có đơn vị *đơn/phiên*. Khi mỗi phiên có nhiều nhất một đơn, có thể biểu diễn nó bằng phần trăm và diễn giải gần với tỷ lệ chuyển đổi phiên thành đơn. Nếu một phiên có thể tạo nhiều đơn, **không được mặc nhiên coi đơn/phiên là tỷ lệ phần trăm phiên có mua hàng**; khi cần đo tỷ lệ phiên mua hàng, phải dùng số phiên có ít nhất một đơn chia cho tổng số phiên và bổ sung nhánh “số đơn/phiên mua hàng” vào công thức.

**Bước 4 — Vẽ nhánh vận hành và rào chắn.** Tách rõ nhánh nhân tố trực tiếp trong công thức và các ý tưởng can thiệp nằm dưới từng nhân tố.

```mermaid
flowchart TD
    G["Mục tiêu: doanh thu thuần website ≥ 1,2 tỷ VND/tháng"] --> R["Doanh thu thuần"]
    R --> O["Số đơn hợp lệ"]
    R --> A["AOV thuần"]
    O --> S["Số phiên"]
    O --> C["Tỷ suất đơn/phiên"]
    S -. "Giả thuyết" .-> M["Tối ưu kênh tiếp cận khách phù hợp"]
    C -. "Giả thuyết" .-> U["Giảm lỗi và ma sát khi thanh toán"]
    A -. "Giả thuyết" .-> B["Cải thiện cơ cấu giỏ hàng"]
    R -. "Theo dõi song song" .-> H["Rào chắn: biên lợi nhuận, hoàn tiền, CAC"]
```

Sơ đồ trên dùng các nhánh từ doanh thu xuống số đơn và AOV để biểu thị phép **nhân**, từ số đơn xuống số phiên và tỷ suất đơn/phiên cũng là phép **nhân**. Đường nét đứt biểu thị giả thuyết tác động hoặc điều kiện kiểm soát, không phải phép cộng vào doanh thu.

**Bước 5 — Kiểm tra phạm vi bao phủ.** Nếu doanh nghiệp bán qua website, ứng dụng và cửa hàng, không nên dùng phiên website để giải thích *toàn bộ* doanh thu. Khi ấy, tầng gốc cần phân rã theo phép cộng:

\[
\text{Doanh thu thuần toàn doanh nghiệp}=\text{Doanh thu web}+\text{Doanh thu app}+\text{Doanh thu cửa hàng}
\]

Chỉ áp dụng công thức phiên × đơn/phiên × AOV cho nhánh web có dữ liệu gắn phiên. Các đơn web không gắn được phiên phải được xử lý theo một quy tắc phân loại rõ ràng, chẳng hạn đưa vào nhánh riêng để không làm sai phép đối soát.

## 3. Ví dụ định lượng: từ 1 tỷ đến 1,2 tỷ đồng

Giả định website chỉ có một đơn hợp lệ tối đa trên mỗi phiên, mọi đơn trong phạm vi đều được gắn với phiên, và các số liệu đã được chốt theo cùng quy tắc thời gian, hoàn tiền, đơn vị tiền tệ. Đây là **dữ liệu minh họa**, không phải số thực tế của doanh nghiệp.

| Chỉ số | Kỳ gốc | Kịch bản kỳ kế tiếp |
|---|---:|---:|
| Số phiên | 100.000 | 110.000 |
| Tỷ suất đơn/phiên | 2,00% | 2,10% |
| Số đơn hợp lệ = phiên × đơn/phiên | 2.000 | 2.310 |
| AOV thuần | 500.000 VND | 520.000 VND |
| **Doanh thu thuần** | **1.000.000.000 VND** | **1.201.200.000 VND** |

Tại kỳ gốc:

\[
100.000\times 0{,}02\times 500.000=1.000.000.000\ \text{VND}
\]

Ở kịch bản mới:

\[
110.000\times 0{,}021\times 520.000=1.201.200.000\ \text{VND}
\]

Kết quả dự kiến tăng **201.200.000 VND**, tương đương **20,12%** so với kỳ gốc và cao hơn mục tiêu 1,2 tỷ đồng **1.200.000 VND**. Có thể kiểm tra nhanh phép nhân các hệ số tăng: số phiên tăng 10%, tỷ suất đơn/phiên tăng tương đối 5% (từ 2,00% lên 2,10%, tức tăng 0,10 **điểm phần trăm**), AOV tăng 4%; vì vậy doanh thu nhân với \(1{,}10\times1{,}05\times1{,}04=1{,}2012\).

### Phân rã mức tăng để thảo luận ưu tiên

Một phép phân rã tuần tự giữ các yếu tố khác cố định theo từng bước:

| Bước thay đổi | Phép tính | Đóng góp tăng doanh thu |
|---|---|---:|
| Tăng số phiên từ 100.000 lên 110.000 | \((110.000-100.000)\times 2\%\times 500.000\) | 100.000.000 VND |
| Sau đó tăng tỷ suất từ 2,00% lên 2,10% | \(110.000\times(2{,}10\%-2{,}00\%)\times500.000\) | 55.000.000 VND |
| Sau đó tăng AOV từ 500.000 lên 520.000 | \(110.000\times2{,}10\%\times(520.000-500.000)\) | 46.200.000 VND |
| **Tổng** | | **201.200.000 VND** |

Phân rã tuần tự **phụ thuộc vào thứ tự thay đổi** vì các yếu tố tương tác trong phép nhân. Nó phù hợp để tạo một cầu nối số học (*waterfall*) có ghi rõ thứ tự, nhưng không cho phép kết luận rằng marketing “thực sự tạo ra” đúng 100 triệu đồng hay hoạt động nào đã gây ra phần tăng đó. Muốn phân bổ đóng góp không phụ thuộc thứ tự, có thể dùng phương pháp trung bình qua các thứ tự thay đổi (như Shapley); muốn chứng minh hiệu quả hành động, cần kiểm chứng riêng.

### Dùng cây để đặt câu hỏi quyết định

- **Số phiên tăng nhưng tỷ suất đơn/phiên giảm:** kiểm tra cơ cấu nguồn truy cập, chất lượng tệp khách hàng, tốc độ tải và lỗi thanh toán trước khi tăng ngân sách quảng cáo.
- **Tỷ suất tăng nhưng AOV giảm:** kiểm tra giảm giá sâu, phân khúc khách, giá trị sản phẩm trong giỏ và biên lợi nhuận. Không tự động xem đây là cải thiện toàn diện.
- **Doanh thu tăng nhưng tỷ lệ hoàn tiền cũng tăng:** đối chiếu doanh thu theo cohort đơn và mức hoàn tiền sau khi dữ liệu đủ tuổi, tránh đánh giá quá sớm.
- **Một chỉ số nhánh đạt mục tiêu nhưng gốc không đạt:** kiểm tra nhánh còn lại và tương tác giữa các nhân tố; không cộng trực tiếp các tỷ lệ tăng phần trăm rồi coi là tốc độ tăng doanh thu.

## 4. Biến cây chỉ số thành hệ thống đo lường đáng tin

Cây chỉ số chỉ hữu ích khi mỗi nút có định nghĩa vận hành thống nhất. Một **từ điển chỉ số** tối thiểu nên lưu: tên và mã chỉ số, công thức, đơn vị, hạt dữ liệu (*grain*), bộ lọc, phạm vi kênh, thời điểm ghi nhận, nguồn dữ liệu, người chịu trách nhiệm, tần suất cập nhật, mục tiêu và phiên bản định nghĩa.

| Chỉ số | Công thức và hạt dữ liệu | Nguồn gợi ý | Kiểm tra chính |
|---|---|---|---|
| `web_sessions` | Đếm phiên duy nhất theo `session_id`, hạt 1 phiên | Event/web analytics | Trùng `session_id`, bot, múi giờ, phiên nội bộ |
| `paid_orders` | Đếm `order_id` duy nhất đã thanh toán, gắn với phạm vi phiên được chọn | Hệ thống đơn hàng + bảng gán phiên | Trùng đơn, đơn hủy, đơn thiếu gán phiên |
| `net_revenue_vnd` | Tổng giá trị thuần của từng đơn hợp lệ trong tập đã chọn | Dòng đơn, giảm giá, hoàn tiền | Quy đổi tiền tệ, thuế/phí, hoàn tiền, chênh đối soát |
| `orders_per_session` | `paid_orders / web_sessions` | Hai chỉ số đã chuẩn hóa | Mẫu số khác 0, cùng bộ lọc kỳ và kênh |
| `net_aov_vnd` | `net_revenue_vnd / paid_orders` | Hai chỉ số đã chuẩn hóa | Cùng tập đơn, mẫu số khác 0 |
| `gross_margin_pct` | `(net_revenue - COGS) / net_revenue` | Sổ doanh thu + giá vốn | Đồng nhất phạm vi và thời gian giá vốn |

**Quy tắc thời gian cần được chốt trước khi đưa vào dashboard.** Chẳng hạn, báo cáo theo *cohort phiên* có thể xếp đơn vào tháng bắt đầu phiên theo cửa sổ gán đơn quy định và chỉ công bố kết quả cuối cùng sau khi đủ thời gian ghi nhận đơn, hoàn tiền. Nếu một đơn phát sinh đầu tháng sau từ phiên cuối tháng trước, không thể vừa ghi đơn theo tháng thanh toán vừa ghi phiên theo tháng bắt đầu phiên rồi kỳ vọng phép nhân đối soát chính xác trong từng tháng. Kết quả kỳ chưa chốt phải gắn nhãn **tạm tính**. Chính sách hoàn tiền, giờ chốt ngày và múi giờ (ví dụ `Asia/Ho_Chi_Minh`) cần nhất quán giữa kỳ so sánh.

Khi dùng nhiều bảng fact, tránh nối trực tiếp bản ghi phiên với bản ghi dòng sản phẩm theo quan hệ nhiều-nhiều vì một đơn nhiều dòng hàng có thể bị nhân doanh thu. Nên duy trì hạt *một đơn* cho `paid_orders` và `net_revenue_vnd` sau khi tổng hợp các dòng chi tiết, còn `web_sessions` ở hạt *một phiên*. Dùng khóa gán phiên, bảng ngày và các chiều được thiết kế phù hợp để bộ lọc báo cáo có ý nghĩa trên cả hai nguồn.

### Triển khai một bản thử trong Excel hoặc công cụ BI

Trong Excel, có thể đặt `B2 = 110000` (phiên), `B3 = 2.1%` (đơn/phiên) và `B4 = 520000` (VND/đơn). Khi đó `B5 = B2*B3` cho **2.310 đơn**, `B6 = B5*B4` cho **1.201.200.000 VND**, `B7 = 1200000000` là mục tiêu và `B8 = B6-B7` cho mức vượt mục tiêu **1.200.000 VND**. Có thể thêm các ô đầu vào riêng để thử kịch bản mà không thay công thức.

Trong Power BI, sau khi chuẩn hóa mô hình và các bộ lọc, các measure DAX cơ bản có thể viết:

```dax
Paid Orders = DISTINCTCOUNT ( FactOrders[OrderId] )
Net Revenue = SUM ( FactOrders[NetAmountVND] )
Web Sessions = DISTINCTCOUNT ( FactSessions[SessionId] )
Orders per Session = DIVIDE ( [Paid Orders], [Web Sessions] )
Net AOV = DIVIDE ( [Net Revenue], [Paid Orders] )
Revenue from Tree = [Web Sessions] * [Orders per Session] * [Net AOV]
Reconciliation Gap = [Net Revenue] - [Revenue from Tree]
```

Đây là **mẫu minh họa**: cần lọc `FactOrders` đúng tập đơn hợp lệ, chuẩn hóa `NetAmountVND`, dùng các chiều/kỳ thống nhất và giải quyết đơn không có phiên trước khi vận hành. Trong một bộ lọc nhất quán, `Reconciliation Gap` nên bằng 0 (hoặc sai khác rất nhỏ do làm tròn). Phép đối soát **bằng 0 một mình chưa chứng minh nguồn dữ liệu đúng**, bởi cả `Net AOV` và tỷ suất đơn/phiên đều được tính lại từ hai chỉ số gốc; cần thêm đối soát với giao dịch/nguồn độc lập.

Với Tableau hoặc Looker, áp dụng cùng logic measure và hạt dữ liệu. Trên dashboard, nên hiển thị **doanh thu thực tế so với mục tiêu**, nhánh phiên — đơn/phiên — AOV, thay đổi so với kỳ trước, xu hướng theo thời gian, ngưỡng rào chắn và thời điểm dữ liệu cập nhật gần nhất. Có thể dùng biểu đồ waterfall để giải thích biến động, nhưng phải chú thích phương pháp phân rã và thứ tự thay thế.

## 5. Gắn từng nhánh với hành động và người sở hữu

| Nhánh cần theo dõi | Nhóm có thể chịu trách nhiệm | Giả thuyết cần kiểm chứng | Rào chắn đi kèm |
|---|---|---|---|
| Số phiên đủ chất lượng | Marketing / Growth | Điều chỉnh kênh và tệp khách sẽ tăng phiên có khả năng đặt đơn | CAC, tỷ lệ truy cập không hợp lệ |
| Tỷ suất đơn/phiên | Sản phẩm / UX / Vận hành | Giảm bước nhập và lỗi thanh toán sẽ cải thiện khả năng tạo đơn | Lỗi thanh toán, đơn gian lận, hoàn tiền |
| AOV thuần | Thương mại / Pricing | Gợi ý sản phẩm liên quan giúp tăng giá trị giỏ sau giảm giá | Biên lợi nhuận, mức chiết khấu, khiếu nại |
| Dữ liệu và định nghĩa | BI / Data | Chuẩn hóa sự kiện, hạt dữ liệu và bộ lọc làm giảm sai lệch báo cáo | Chênh đối soát, dữ liệu đến muộn, tỷ lệ thiếu khóa |

Người **sở hữu chỉ số** chịu trách nhiệm định nghĩa và giải thích biến động; người **sở hữu hành động** chịu trách nhiệm thử nghiệm và cải tiến quy trình. Hai vai trò có thể khác nhau. Ví dụ, BI quản lý định nghĩa `orders_per_session`, còn nhóm sản phẩm quyết định thử nghiệm tối ưu trang thanh toán. Khi nhiều nhóm cùng ảnh hưởng một nhánh, cần chỉ định đầu mối điều phối và thống nhất cách xem kết quả.

Để tránh tối ưu lệch, doanh nghiệp có thể đặt các ngưỡng rào chắn như “biên lợi nhuận gộp không thấp hơn 25%” hoặc “tỷ lệ đơn có hoàn tiền không vượt 3%”. **Những ngưỡng này chỉ là giả định minh họa**, cần thay bằng ngưỡng do doanh nghiệp phê duyệt. Không kết luận kịch bản tăng doanh thu là tốt nếu nó vi phạm rào chắn quan trọng.

## 6. Kiểm thử cây trước khi đưa vào báo cáo định kỳ

1. **Kiểm tra đẳng thức:** `doanh thu thuần = số đơn × AOV thuần` và `số đơn = phiên × đơn/phiên` ở cùng kỳ, kênh, đơn vị; đối soát trực tiếp với tổng giao dịch.
2. **Kiểm tra tính cộng được:** doanh thu các kênh cộng ra toàn doanh nghiệp khi các kênh không chồng lặp; tránh cộng tỷ lệ chuyển đổi hoặc AOV giữa các nhóm. Tỷ lệ gộp phải tính từ tổng tử số và tổng mẫu số.
3. **Kiểm tra phân khúc:** khi lọc theo ngày, kênh, chiến dịch, thiết bị hoặc khách hàng mới/cũ, số đơn và phiên phải còn tương thích. Chú ý các bộ lọc áp dụng được cho đơn nhưng không áp dụng được cho phiên.
4. **Kiểm tra tình huống biên:** không có đơn, không có phiên, trả hàng toàn bộ, đơn không gắn phiên, nhiều đơn/phiên, dữ liệu đến muộn, một đơn có nhiều dòng sản phẩm và hoàn tiền xuyên kỳ.
5. **Kiểm tra tín hiệu ra quyết định:** mỗi KPI có câu hỏi quản trị, một người chịu trách nhiệm, ngưỡng cảnh báo và phương án điều tra cụ thể. Nếu không ai dùng một nút trong cây, cân nhắc bỏ khỏi dashboard chính.
6. **Kiểm tra tính cập nhật:** mô tả lịch đồng bộ, thời gian chốt số, cảnh báo trễ dữ liệu và phiên bản định nghĩa. Khi thay đổi công thức, ghi nhận thay đổi và làm rõ có cần tính lại lịch sử hay không.

Một mẫu theo dõi hàng tháng có thể ghi `KPI gốc → thực tế → mục tiêu → chênh lệch → nhánh đóng góp → giả thuyết → hành động/owner → ngày kiểm tra lại`. Như vậy dashboard trở thành phần đầu của một vòng ra quyết định, thay vì chỉ là trang hiển thị số.

## 7. Bài tập áp dụng và tự đối chiếu

Giả sử trong một kỳ tháng đã chốt, website có **105.000 phiên**, tỷ suất **0,022 đơn/phiên**, AOV thuần **510.000 VND/đơn**. Mục tiêu là **ít nhất 1.200.000.000 VND**. Giữ nguyên cách định nghĩa đơn và kỳ như phần ví dụ.

**Yêu cầu:** (a) tính số đơn và doanh thu dự kiến; (b) xác định mức thiếu so với mục tiêu; (c) nếu hai nhân tố còn lại giữ nguyên, tính AOV tối thiểu hoặc số phiên tối thiểu cần có để đạt mục tiêu; (d) đề xuất một giả thuyết cải tiến và một chỉ số rào chắn.

### Đáp án tự đối chiếu

- Số đơn: `105.000 × 0,022 = 2.310` đơn.
- Doanh thu: `2.310 × 510.000 = 1.178.100.000 VND`.
- Thiếu mục tiêu: `1.200.000.000 − 1.178.100.000 = 21.900.000 VND`.
- AOV tối thiểu, nếu giữ 2.310 đơn: `1.200.000.000 / 2.310 ≈ 519.480,52 VND/đơn`; nếu đo bằng đồng nguyên, cần **ít nhất 519.481 VND/đơn**.
- Số phiên tối thiểu, nếu giữ tỷ suất 0,022 và AOV 510.000 VND: `1.200.000.000 / (0,022 × 510.000) ≈ 106.951,87`; cần **ít nhất 106.952 phiên** theo mô hình kỳ vọng. Số đơn thực tế là số nguyên và phụ thuộc chuyển đổi thực; không bảo đảm đạt doanh thu chỉ nhờ đạt số phiên dự báo.
- Ví dụ giả thuyết: thử nghiệm rút ngắn biểu mẫu thanh toán để cải thiện tỷ suất đơn/phiên; theo dõi thêm tỷ lệ lỗi thanh toán và tỷ lệ hoàn tiền.

## 8. Ghi nhớ khi xây dựng cây chỉ số

Một cây chỉ số có chất lượng cần thỏa mãn đồng thời **ba điều kiện**: (1) nút gốc gắn với mục tiêu và quyết định kinh doanh; (2) các nhánh phân rã có công thức, đơn vị và phạm vi đối soát được; (3) các đòn bẩy vận hành có giả thuyết kiểm chứng, người chịu trách nhiệm và chỉ số rào chắn. Khi ba điều kiện này rõ ràng, Excel hay bất kỳ công cụ BI nào cũng có thể triển khai cùng một logic báo cáo nhất quán.
