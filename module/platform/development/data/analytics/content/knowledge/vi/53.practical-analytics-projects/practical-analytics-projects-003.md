# Phân rã biến động doanh thu theo lượng, giá, cơ cấu và nhóm khách hàng

Doanh thu tăng không tự cho biết điều gì đã tạo ra mức tăng đó. Có thể doanh nghiệp bán được nhiều đơn vị hơn, giá bán thực nhận cao hơn, tỷ trọng sản phẩm cao cấp thay đổi hoặc cơ cấu khách hàng dịch chuyển. Những yếu tố này có thể cùng xảy ra và tác động theo các hướng khác nhau.

Một báo cáo chỉ nêu “doanh thu tăng 18,6%” chưa đủ để hỗ trợ quyết định. Nếu tăng trưởng chủ yếu đến từ lượng bán, doanh nghiệp có thể cần bảo vệ năng lực cung ứng. Nếu đến từ giá, cần xem độ bền của mức giá và ảnh hưởng đến chuyển đổi. Nếu cơ cấu khách hàng thay đổi, cần tìm hiểu nhóm nào đang đóng góp và liệu sự dịch chuyển đó có lặp lại hay không.

Bài thực hành này hướng dẫn xây dựng một cầu nối doanh thu từ kỳ gốc sang kỳ hiện tại, phân rã thay đổi thành **lượng, cơ cấu nhóm khách hàng, cơ cấu sản phẩm trong từng nhóm và giá thực nhận**. Sau đó, người học đối chiếu đóng góp theo phân khúc khách hàng và sản phẩm, kiểm tra số liệu bằng Python/SQL và chuyển kết quả thành khuyến nghị kinh doanh.

Bài **“Phân rã biến động doanh thu theo lượng, giá, cơ cấu và nhóm khách hàng”** thuộc chương **Dự án thực hành**, module **DATA_ANALYTICS**. Module chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ.

> **Tất cả tên nhóm, sản phẩm, số lượng, đơn giá và doanh thu trong bài là dữ liệu tổng hợp giả định để học tập.** Đơn vị tiền tệ minh họa là VND; không đại diện cho doanh nghiệp hoặc khách hàng thật. Mã Python và SQL là ví dụ hướng dẫn, chưa được thực thi trong lượt soạn bài. Bài phân rã biến động kế toán/mô tả; kết quả không tự chứng minh nguyên nhân nhân quả.

## 1. Mục tiêu dự án

Sau khi hoàn thành, người học có thể:

1. Chuyển câu hỏi “vì sao doanh thu thay đổi?” thành một kế hoạch phân tích có phạm vi rõ.
2. Chọn đúng định nghĩa doanh thu, grain, kỳ gốc, kỳ hiện tại và quy tắc ghi nhận.
3. Phân biệt lượng bán, giá thực nhận, cơ cấu sản phẩm và cơ cấu nhóm khách hàng.
4. Tính doanh thu theo từng ô giao giữa nhóm khách hàng và sản phẩm.
5. Xây dựng revenue bridge sao cho các thành phần cộng đúng bằng tổng biến động.
6. Giải thích vì sao kết quả phân rã phụ thuộc thứ tự phân bổ tương tác giữa các yếu tố.
7. Phân tích đóng góp theo nhóm khách hàng và sản phẩm mà không cộng trùng các lát cắt.
8. Dùng Python/pandas để tổng hợp, phân rã và kiểm tra các bất biến.
9. Dùng SQL để tạo bảng phân tích ở đúng grain.
10. Nhận diện ảnh hưởng của giảm giá, hoàn tiền, thuế, tiền tệ và thay đổi định nghĩa.
11. Phân biệt biến động mô tả với tác động của chiến dịch hoặc chính sách.
12. Viết khuyến nghị gắn với bằng chứng, giả định và giới hạn.

## 2. Câu hỏi kinh doanh và phạm vi

Giả sử ban điều hành hỏi:

> Doanh thu thuần của kỳ hiện tại thay đổi so với kỳ gốc bao nhiêu? Phần thay đổi đến từ số lượng bán, giá thực nhận, cơ cấu sản phẩm hay cơ cấu nhóm khách hàng? Nhóm khách hàng nào đóng góp nhiều nhất và cần hành động gì tiếp theo?

Trước khi truy vấn dữ liệu, cần chốt các câu hỏi sau:

| Thành phần | Quyết định trong bài tập |
| --- | --- |
| Metric chính | Doanh thu thuần từ giao dịch hợp lệ |
| Grain phân tích | Một tổ hợp kỳ × nhóm khách hàng × sản phẩm sau khi tổng hợp |
| Kỳ gốc | baseline |
| Kỳ hiện tại | current |
| Lượng | Số đơn vị bán hợp lệ, không phải số dòng event |
| Giá thực nhận | Doanh thu thuần chia cho số đơn vị |
| Nhóm khách hàng | New và Returning |
| Sản phẩm | Standard và Premium |
| Tiền tệ | VND, cùng cơ sở quy đổi giữa hai kỳ |
| Phương pháp | Cầu nối tuần tự: lượng → cơ cấu khách hàng → cơ cấu sản phẩm trong nhóm → giá trong từng ô |
| Mục đích | Mô tả và giải thích kế toán biến động doanh thu |

### 2.1. Chọn đúng định nghĩa doanh thu

“Doanh thu” có thể là GMV, gross sales, net sales, net revenue hoặc revenue đã ghi nhận theo chính sách kế toán. Những chỉ số này không thể thay thế cho nhau.

Trong bài, dùng:

\[
Revenue_{s,p,t}=Units_{s,p,t}\times RealizedPrice_{s,p,t}
\]

Trong đó:

- Units: số đơn vị hợp lệ trong ô khách hàng \(s\), sản phẩm \(p\), kỳ \(t\).
- RealizedPrice: doanh thu thuần trên mỗi đơn vị sau giảm giá và điều chỉnh được quy định trong metric contract.
- Revenue: doanh thu thuần của ô đó.

Trước khi áp dụng cho dữ liệu thật, phải xác định rõ có trừ voucher do doanh nghiệp tài trợ, hoàn tiền, hủy, thuế, phí nền tảng và điều chỉnh sau giao dịch hay không. Cần dùng cùng chính sách ghi nhận ở cả hai kỳ. Nếu có nhiều tiền tệ, phải chọn tỷ giá và thời điểm quy đổi nhất quán, đồng thời báo riêng ảnh hưởng FX nếu đáng kể.

**Không dùng lợi nhuận thay cho doanh thu.** Giá vốn, chi phí phục vụ, marketing và chi phí vận hành thuộc phân tích margin/profitability riêng. Một thay đổi giá có thể tăng doanh thu nhưng làm giảm số lượng hoặc lợi nhuận.

## 3. Bộ dữ liệu tổng hợp

Ta có hai kỳ và hai chiều phân nhóm: nhóm khách hàng và sản phẩm. Đơn giá là giá thực nhận bình quân trong từng ô.

| Kỳ | Nhóm khách hàng | Sản phẩm | Units | Giá thực nhận (VND/đơn vị) |
| --- | --- | --- | ---: | ---: |
| Baseline | New | Standard | 100 | 100 |
| Baseline | New | Premium | 40 | 180 |
| Baseline | Returning | Standard | 160 | 95 |
| Baseline | Returning | Premium | 100 | 170 |
| Current | New | Standard | 132 | 105 |
| Current | New | Premium | 48 | 175 |
| Current | Returning | Standard | 176 | 100 |
| Current | Returning | Premium | 104 | 180 |

Doanh thu từng ô bằng Units × RealizedPrice. Ví dụ kỳ gốc, nhóm New mua Standard tạo \(100\times100=10.000\) VND; nhóm Returning mua Premium tạo \(100\times170=17.000\) VND.

### 3.1. Tổng hợp theo ô

| Kỳ | Nhóm khách hàng | Units | Revenue (VND) |
| --- | --- | ---: | ---: |
| Baseline | New | 140 | 17.200 |
| Baseline | Returning | 260 | 32.200 |
| **Baseline tổng** |  | **400** | **49.400** |
| Current | New | 180 | 22.260 |
| Current | Returning | 280 | 36.320 |
| **Current tổng** |  | **460** | **58.580** |

Doanh thu tăng \(58.580-49.400=9.180\) VND, tương đương:

\[
\frac{58.580-49.400}{49.400}\times100
\approx18,58\%
\]

Lượng bán tăng từ400 lên460 đơn vị, tương đương15%. Giá thực nhận bình quân toàn bộ tăng từ \(49.400/400=123,50\) lên \(58.580/460\approx127,35\) VND/đơn vị. Tuy nhiên, giá bình quân cũng chịu ảnh hưởng cơ cấu; chưa thể kết luận toàn bộ mức tăng đến từ việc tăng giá trong từng ô.

## 4. Phân biệt bốn thành phần

Revenue có thể được viết dưới dạng:

\[
R=Q\times
\sum_s Share_s
\left(
\sum_p Mix_{p|s}\times Price_{s,p}
\right)
\]

Trong đó:

- \(Q\): tổng lượng bán.
- \(Share_s\): tỷ trọng lượng bán thuộc nhóm khách hàng \(s\).
- \(Mix_{p|s}\): tỷ trọng sản phẩm \(p\) trong nhóm khách hàng \(s\).
- \(Price_{s,p}\): giá thực nhận trong ô nhóm khách hàng × sản phẩm.

Công thức này cho thấy doanh thu thay đổi khi một hoặc nhiều thành phần thay đổi.

### 4.1. Hiệu ứng lượng (volume effect)

Tổng lượng bán tăng hoặc giảm, giữ nguyên cơ cấu khách hàng, cơ cấu sản phẩm và giá của kỳ gốc.

Câu hỏi: nếu chỉ bán nhiều/ít đơn vị hơn theo đúng cơ cấu và giá cũ, doanh thu sẽ đổi bao nhiêu?

### 4.2. Hiệu ứng cơ cấu khách hàng (customer-segment mix)

Tỷ trọng New và Returning thay đổi, trong khi giữ cơ cấu sản phẩm trong từng nhóm và giá ở mức kỳ gốc.

Câu hỏi: nếu cùng tổng lượng và mức giá cũ, doanh thu đổi ra sao khi tỷ trọng giữa các nhóm khách hàng dịch chuyển?

### 4.3. Hiệu ứng cơ cấu sản phẩm (product mix)

Trong mỗi nhóm khách hàng, tỷ trọng Standard và Premium thay đổi, giữ giá từng ô ở mức kỳ gốc.

Câu hỏi: nhóm khách hàng đang mua nhiều sản phẩm nào hơn? Sự dịch chuyển đó làm doanh thu tăng hay giảm khi giá từng sản phẩm chưa đổi?

### 4.4. Hiệu ứng giá thực nhận (within-cell price effect)

Giá thực nhận trong từng ô khách hàng × sản phẩm thay đổi, giữ lượng và cơ cấu ở mức hiện tại.

Câu hỏi: nếu bán đúng số lượng và cơ cấu hiện tại nhưng áp dụng giá thực nhận cũ, doanh thu khác bao nhiêu so với doanh thu hiện tại?

Lưu ý: hiệu ứng giá ở đây bao gồm thay đổi giá niêm yết, mức giảm giá, voucher, ưu đãi hoặc điều chỉnh khác đã nằm trong realized_price. Muốn tách riêng các yếu tố đó cần thêm chiều dữ liệu và một cầu nối chi tiết hơn.

## 5. Chọn quy tắc phân bổ tương tác

Lượng, giá và cơ cấu có thể thay đổi đồng thời. Khi có tương tác, không tồn tại một cách duy nhất để phân bổ toàn bộ biến động cho từng yếu tố nếu không chọn quy tắc phân bổ.

Trong bài này, ta sử dụng **cầu nối tuần tự** với thứ tự được khóa trước:

1. Thay tổng lượng từ baseline sang current.
2. Thay cơ cấu nhóm khách hàng sang current.
3. Thay cơ cấu sản phẩm trong từng nhóm sang current.
4. Thay giá từng ô sang current.

Ở mỗi bước, chỉ một nhóm yếu tố chuyển từ giá trị baseline sang current; các yếu tố còn lại giữ nguyên theo trạng thái trước đó. Chênh lệch doanh thu giữa hai bước là hiệu ứng được phân bổ cho yếu tố vừa thay.

Thứ tự khác có thể tạo ra số phân bổ khác vì tương tác được gán vào bước thay trước hoặc sau. Cầu nối tuần tự vẫn hữu ích khi thứ tự có ý nghĩa nghiệp vụ và được công bố minh bạch. Nếu cần phân bổ đối xứng, có thể dùng Shapley decomposition: tính đóng góp của mỗi yếu tố trên mọi thứ tự thay thế rồi lấy trung bình. Phương pháp đó phức tạp hơn và phải được mô tả riêng.

**Không thay thứ tự sau khi nhìn kết quả chỉ để một thành phần trông thuận lợi hơn.** Ghi rõ thứ tự và phương pháp trong báo cáo.

## 6. Tính cầu nối doanh thu bằng số liệu

### 6.1. Bước 0 — Doanh thu baseline

Tổng lượng baseline \(Q_0=400\). Doanh thu baseline \(R_0=49.400\). Giá bình quân baseline là \(49.400/400=123,50\).

### 6.2. Bước 1 — Chỉ thay tổng lượng

Giữ nguyên cơ cấu khách hàng, cơ cấu sản phẩm và giá baseline; tăng tổng lượng từ400 lên460:

\[
R_1=460\times123,50=56.810
\]

Hiệu ứng lượng:

\[
VolumeEffect=56.810-49.400=+7.410
\]

### 6.3. Bước 2 — Thay cơ cấu nhóm khách hàng

Giữ tổng lượng460, giá baseline và cơ cấu sản phẩm baseline trong mỗi nhóm. Chỉ thay tỷ trọng New/Returning sang kỳ current.

- New có140/400=35% lượng baseline; hiện tại là180/460≈39,13%.
- Returning có260/400=65%; hiện tại là280/460≈60,87%.

Do giá baseline bình quân của New là \(17.200/140\approx122,86\), thấp hơn Returning là \(32.200/260\approx123,85\), việc tỷ trọng New tăng làm doanh thu ở bước này giảm nhẹ.

Doanh thu sau bước thay cơ cấu khách hàng:

\[
R_2=
180\times\frac{17.200}{140}
+
280\times\frac{32.200}{260}
\approx56.791,21
\]

Hiệu ứng cơ cấu khách hàng:

\[
SegmentMixEffect=R_2-R_1\approx-18,79
\]

### 6.4. Bước 3 — Thay cơ cấu sản phẩm trong từng nhóm

Giữ tổng lượng và cơ cấu khách hàng current, giá baseline; thay tỷ trọng Standard/Premium trong mỗi nhóm sang current.

Doanh thu ở trạng thái này:

- New: \(132\times100+48\times180=21.840\).
- Returning: \(176\times95+104\times170=34.400\).
- Tổng: \(R_3=56.240\).

Hiệu ứng cơ cấu sản phẩm:

\[
ProductMixEffect=56.240-56.791,21\approx-551,21
\]

Trong ví dụ, tỷ trọng Premium giảm nhẹ trong cả hai nhóm. Vì Premium có giá baseline cao hơn Standard, thay đổi cơ cấu này làm doanh thu thấp hơn so với giữ cơ cấu cũ.

### 6.5. Bước 4 — Thay giá thực nhận trong từng ô

Giữ lượng và cơ cấu current, chuyển giá baseline sang giá current:

\[
R_4=58.580
\]

Hiệu ứng giá thực nhận:

\[
PriceEffect=58.580-56.240=+2.340
\]

Có thể đối chiếu trực tiếp theo từng ô:

| Ô | Units current | Giá thay đổi | Price effect |
| --- | ---: | ---: | ---: |
| New × Standard | 132 | +5 | +660 |
| New × Premium | 48 | −5 | −240 |
| Returning × Standard | 176 | +5 | +880 |
| Returning × Premium | 104 | +10 | +1.040 |
| **Tổng** |  |  | **+2.340** |

### 6.6. Kết quả revenue bridge

| Thành phần | Tác động (VND) |
| --- | ---: |
| Doanh thu baseline | 49.400 |
| Hiệu ứng lượng | +7.410,00 |
| Hiệu ứng cơ cấu khách hàng | −18,79 |
| Hiệu ứng cơ cấu sản phẩm | −551,21 |
| Hiệu ứng giá trong từng ô | +2.340,00 |
| **Tổng biến động** | **+9.180,00** |
| **Doanh thu current** | **58.580** |

Kiểm tra:

\[
7.410-18,79-551,21+2.340=9.180
\]

và:

\[
49.400+9.180=58.580
\]

Tổng các hiệu ứng phải khớp với thay đổi doanh thu. Nếu không khớp, có thể công thức, grain, dữ liệu hoặc thứ tự cầu nối bị sai.

## 7. Phân tích đóng góp theo nhóm khách hàng và sản phẩm

Cầu nối lượng/giá/cơ cấu trả lời “yếu tố nào tạo ra biến động”. Bảng đóng góp theo nhóm trả lời “doanh thu thay đổi ở đâu”. Đây là hai góc nhìn khác nhau.

### 7.1. Đóng góp theo nhóm khách hàng

| Nhóm | Revenue baseline | Revenue current | Thay đổi | Tăng trưởng |
| --- | ---: | ---: | ---: | ---: |
| New | 17.200 | 22.260 | +5.060 | +29,42% |
| Returning | 32.200 | 36.320 | +4.120 | +12,80% |
| **Tổng** | **49.400** | **58.580** | **+9.180** | **+18,58%** |

New đóng góp5.060 VND, Returning đóng góp4.120 VND. Hai nhóm đều tăng; New có mức tăng tương đối cao hơn trong bộ dữ liệu giả định.

### 7.2. Đóng góp theo sản phẩm

| Sản phẩm | Revenue baseline | Revenue current | Thay đổi |
| --- | ---: | ---: | ---: |
| Standard | 25.200 | 31.460 | +6.260 |
| Premium | 24.200 | 27.120 | +2.920 |
| **Tổng** | **49.400** | **58.580** | **+9.180** |

Standard đóng góp phần tăng tuyệt đối lớn hơn Premium. Tuy nhiên, đây là đóng góp theo sản phẩm; không thể cộng bảng này với bảng nhóm khách hàng vì chúng là hai cách phân loại cùng một doanh thu.

### 7.3. Đóng góp theo ô giao

| Nhóm × sản phẩm | Baseline | Current | Thay đổi |
| --- | ---: | ---: | ---: |
| New × Standard | 10.000 | 13.860 | +3.860 |
| New × Premium | 7.200 | 8.400 | +1.200 |
| Returning × Standard | 15.200 | 17.600 | +2.400 |
| Returning × Premium | 17.000 | 18.720 | +1.720 |
| **Tổng** | **49.400** | **58.580** | **+9.180** |

Bảng ô giao giúp truy ngược nơi thay đổi phát sinh. Nó không thay thế cầu nối volume/mix/price; ví dụ ô New × Standard tăng3.860 có thể đồng thời do lượng tăng và giá tăng.

## 8. Python: dựng dữ liệu và tổng hợp theo ô

### Ô 1 — Tạo fixture hai kỳ

~~~python
import numpy as np
import pandas as pd

records = [
    ("baseline", "New", "Standard", 100, 100),
    ("baseline", "New", "Premium", 40, 180),
    ("baseline", "Returning", "Standard", 160, 95),
    ("baseline", "Returning", "Premium", 100, 170),
    ("current", "New", "Standard", 132, 105),
    ("current", "New", "Premium", 48, 175),
    ("current", "Returning", "Standard", 176, 100),
    ("current", "Returning", "Premium", 104, 180),
]

df = pd.DataFrame(
    records,
    columns=[
        "period",
        "customer_segment",
        "product",
        "units",
        "realized_price",
    ],
)
df["revenue"] = df["units"] * df["realized_price"]

assert len(df) == 8
assert df["units"].gt(0).all()
assert df["revenue"].sum() == 107980
~~~

Tổng revenue trong DataFrame gồm cả hai kỳ nên bằng49.400+58.580=107.980. Không dùng tổng này làm doanh thu của một kỳ.

### Ô 2 — Tổng hợp mỗi kỳ theo nhóm khách hàng × sản phẩm

~~~python
cell = (
    df.groupby(
        ["period", "customer_segment", "product"],
        as_index=False,
    )
    .agg(
        units=("units", "sum"),
        revenue=("revenue", "sum"),
    )
)

cell["realized_price"] = (
    cell["revenue"] / cell["units"]
)

assert not cell.duplicated(
    ["period", "customer_segment", "product"]
).any()
assert cell.groupby("period")["revenue"].sum().to_dict() == {
    "baseline": 49400,
    "current": 58580,
}
~~~

Nếu dữ liệu nguồn có nhiều dòng giao dịch trong một ô, tổng hợp trước khi tính giá thực nhận. Không lấy trung bình đơn giá của các dòng nếu số lượng mỗi dòng khác nhau; dùng tổng doanh thu chia tổng lượng để có giá bình quân gia quyền.

### Ô 3 — Tạo hàm tóm tắt lượng, cơ cấu và giá

~~~python
def summarize_period(cell_data, period):
    part = cell_data.loc[
        cell_data["period"].eq(period)
    ].copy()

    if part.empty:
        raise ValueError(f"No rows for period={period}")
    if part["units"].isna().any() or part["units"].le(0).any():
        raise ValueError("Each observed cell must have positive units")

    total_units = float(part["units"].sum())
    segment_units = (
        part.groupby("customer_segment")["units"].sum()
    )
    segment_share = (
        segment_units / total_units
    ).to_dict()

    product_mix = {}
    for segment, group in part.groupby("customer_segment"):
        product_mix[segment] = (
            group.set_index("product")["units"]
            / group["units"].sum()
        ).to_dict()

    prices = {
        (row.customer_segment, row.product): row.realized_price
        for row in part.itertuples()
    }

    return {
        "total_units": total_units,
        "segment_share": segment_share,
        "product_mix": product_mix,
        "prices": prices,
    }


base = summarize_period(cell, "baseline")
current = summarize_period(cell, "current")

assert base["total_units"] == 400
assert current["total_units"] == 460
assert set(base["prices"]) == set(current["prices"])
for summary in (base, current):
    assert np.isclose(sum(summary["segment_share"].values()), 1.0)
    for mix in summary["product_mix"].values():
        assert np.isclose(sum(mix.values()), 1.0)
~~~

Hàm yêu cầu các ô có lượng dương ở cả hai kỳ. Nếu một sản phẩm mới xuất hiện hoặc một ô có lượng bằng0, không thể lấy giá thực nhận cũ bằng phép chia thông thường. Cần quy tắc riêng cho entry/exit, chẳng hạn tách hiệu ứng sản phẩm mới hoặc xác định giá tham chiếu hợp lệ; không tự điền giá0.

## 9. Python: tính cầu nối tuần tự và kiểm tra

### Ô 4 — Hàm tính doanh thu ở một trạng thái kết hợp

~~~python
def revenue_at(total_units, segment_share, product_mix, prices):
    total = 0.0

    for segment, share in segment_share.items():
        segment_price = 0.0

        for product, mix_share in product_mix[segment].items():
            segment_price += (
                mix_share * prices[(segment, product)]
            )

        total += share * segment_price

    return total_units * total


r0 = revenue_at(
    base["total_units"],
    base["segment_share"],
    base["product_mix"],
    base["prices"],
)

after_volume = revenue_at(
    current["total_units"],
    base["segment_share"],
    base["product_mix"],
    base["prices"],
)

after_segment_mix = revenue_at(
    current["total_units"],
    current["segment_share"],
    base["product_mix"],
    base["prices"],
)

after_product_mix = revenue_at(
    current["total_units"],
    current["segment_share"],
    current["product_mix"],
    base["prices"],
)

r4 = revenue_at(
    current["total_units"],
    current["segment_share"],
    current["product_mix"],
    current["prices"],
)
~~~

### Ô 5 — Tạo bảng hiệu ứng và đối soát

~~~python
bridge = pd.DataFrame([
    {"component": "volume", "effect": after_volume - r0},
    {
        "component": "customer_segment_mix",
        "effect": after_segment_mix - after_volume,
    },
    {
        "component": "product_mix_within_segment",
        "effect": after_product_mix - after_segment_mix,
    },
    {
        "component": "within_cell_price",
        "effect": r4 - after_product_mix,
    },
])

baseline_revenue = r0
current_revenue = r4
revenue_change = current_revenue - baseline_revenue

assert np.isclose(baseline_revenue, 49400)
assert np.isclose(current_revenue, 58580)
assert np.isclose(revenue_change, 9180)
assert np.isclose(bridge["effect"].sum(), revenue_change)

expected_effects = {
    "volume": 7410.0,
    "customer_segment_mix": -18.7912087912,
    "product_mix_within_segment": -551.2087912088,
    "within_cell_price": 2340.0,
}
actual_effects = dict(zip(bridge["component"], bridge["effect"]))
for component, expected in expected_effects.items():
    assert np.isclose(actual_effects[component], expected)

print(bridge)
print({
    "baseline_revenue": baseline_revenue,
    "current_revenue": current_revenue,
    "revenue_change": revenue_change,
    "growth_pct": revenue_change / baseline_revenue * 100,
})
~~~

Kết quả mong đợi (sai khác nhỏ do làm tròn số thực):

| Component | Effect (VND) |
| --- | ---: |
| volume | +7.410,00 |
| customer_segment_mix | −18,79 |
| product_mix_within_segment | −551,21 |
| within_cell_price | +2.340,00 |
| **Tổng** | **+9.180,00** |

### Ô 6 — Đối chiếu đóng góp theo phân khúc và sản phẩm

~~~python
cell_revenue = (
    cell.pivot_table(
        index=["customer_segment", "product"],
        columns="period",
        values="revenue",
        aggfunc="sum",
    )
)

cell_revenue["change"] = (
    cell_revenue["current"] - cell_revenue["baseline"]
)

segment_contribution = (
    cell_revenue["change"]
    .groupby(level="customer_segment")
    .sum()
)
product_contribution = (
    cell_revenue["change"]
    .groupby(level="product")
    .sum()
)

assert segment_contribution.to_dict() == {
    "New": 5060,
    "Returning": 4120,
}
assert product_contribution.to_dict() == {
    "Premium": 2920,
    "Standard": 6260,
}
assert cell_revenue["change"].sum() == 9180
~~~

Không cộng segment_contribution và product_contribution với nhau. Mỗi bảng đều phân bổ cùng tổng biến động9.180 theo một chiều khác nhau.

## 10. Kiểm tra chất lượng và các trường hợp biên

Trước khi công bố cầu nối, kiểm tra:

- **Grain:** mỗi kỳ × nhóm khách hàng × sản phẩm chỉ có một dòng sau tổng hợp.
- **Độ phủ:** các ô có mặt ở cả hai kỳ hoặc được xử lý theo quy tắc entry/exit.
- **Lượng:** không âm; lượng bằng0 phải được xử lý riêng.
- **Giá:** đơn giá không bị thiếu, không bị tính từ một denominator bằng0.
- **Doanh thu:** cùng định nghĩa, tiền tệ và chính sách ghi nhận.
- **Tổng:** tổng các ô bằng tổng doanh thu kỳ; bridge khớp thay đổi tổng.
- **Phân loại:** nhóm khách hàng và sản phẩm không đổi định nghĩa giữa hai kỳ.
- **Thời gian:** hai kỳ có độ dài, lịch hoạt động và độ trưởng thành dữ liệu phù hợp.

### 10.1. Các trường hợp cần xử lý riêng

| Trường hợp | Rủi ro | Cách xử lý |
| --- | --- | --- |
| Sản phẩm mới | Không có giá baseline để so | Tách entry effect hoặc dùng quy tắc tham chiếu được duyệt |
| Sản phẩm ngừng bán | Không có lượng current | Tách exit effect, không gán giá0 tùy tiện |
| Lượng bằng0 | Giá bình quân không xác định | Không chia0; xử lý entry/exit |
| Giá âm | Có thể là credit/adjustment hoặc lỗi | Xác minh semantics và tách adjustment |
| Hoàn tiền/hủy | Doanh thu có thể đảo chiều ở kỳ sau | Chọn recognized revenue và maturity policy |
| Thay đổi segment | Khách hàng chuyển nhóm | Chốt snapshot/assignment rule và phân tích migration riêng |
| FX | Tỷ giá thay đổi làm revenue quy đổi biến động | Tách FX effect hoặc dùng constant currency |
| Thiếu ngày dữ liệu | Kỳ current có thể chưa đầy đủ | Ghi as-of, backfill và kiểm tra completeness |
| Thay đổi giá trị thuế/phí | Hai kỳ không cùng cơ sở | Chuẩn hóa metric contract trước khi so |

Nếu nhóm khách hàng được gán theo hành vi phát sinh trong chính kỳ phân tích (ví dụ “khách mua nhiều” hoặc “khách giá trị cao”), việc phân loại có thể phụ thuộc kết quả. Nên ưu tiên segment definition có trước kỳ đo, hoặc ghi rõ đây là phân tích mô tả theo trạng thái hiện tại.

## 11. SQL: tạo bảng đầu vào đúng grain

Ví dụ dưới đây giả định bảng nguồn đã chuẩn hóa giao dịch hợp lệ, có recognized_at_utc, customer_segment, product, quantity và net_revenue. Hai kỳ có start inclusive và end exclusive.

~~~sql
WITH scoped AS (
    SELECT
        CASE
            WHEN recognized_at_utc >= :baseline_start
             AND recognized_at_utc < :baseline_end
                THEN 'baseline'
            WHEN recognized_at_utc >= :current_start
             AND recognized_at_utc < :current_end
                THEN 'current'
        END AS period,
        customer_segment,
        product,
        quantity,
        net_revenue
    FROM canonical_revenue_lines
    WHERE (
        recognized_at_utc >= :baseline_start
        AND recognized_at_utc < :baseline_end
    ) OR (
        recognized_at_utc >= :current_start
        AND recognized_at_utc < :current_end
    )
),
cell_summary AS (
    SELECT
        period,
        customer_segment,
        product,
        SUM(quantity) AS units,
        SUM(net_revenue) AS revenue,
        SUM(net_revenue) / NULLIF(SUM(quantity), 0)
            AS realized_price
    FROM scoped
    WHERE period IS NOT NULL
    GROUP BY period, customer_segment, product
)
SELECT *
FROM cell_summary
ORDER BY period, customer_segment, product;
~~~

Truy vấn chỉ tạo bảng tổng hợp đầu vào. Phần phân rã tuần tự có thể thực hiện trong Python hoặc SQL bổ sung. Cần kiểm tra quantity có đúng đơn vị tương đương không; ví dụ một gói sản phẩm không thể mặc định bằng một đơn vị lẻ nếu quy cách đóng gói thay đổi.

## 12. Excel: đối chiếu doanh thu và giá thực nhận

Nếu dữ liệu đã được tổng hợp ở cấp kỳ × nhóm × sản phẩm, bảng tính có thể dùng:

| Cột | Nội dung |
| --- | --- |
| A | Period |
| B | Customer segment |
| C | Product |
| D | Units |
| E | Net revenue |
| F | Realized price |

Công thức F2:

~~~excel
=IFERROR(E2/D2,NA())
~~~

Công thức E2 nếu có đơn giá thực nhận đầu vào ở G2:

~~~excel
=D2*G2
~~~

Dùng Pivot Table để tổng hợp E theo period, segment và product. Đối chiếu tổng baseline49.400 và current58.580 với kết quả Python/SQL. Không dùng trung bình cộng đơn giá của các dòng khi lượng mỗi dòng khác nhau; phải tính tổng net revenue chia tổng units.

## 13. Diễn giải và khuyến nghị kinh doanh

Từ ví dụ, có thể phát biểu:

- Doanh thu tăng9.180 VND, tương đương18,58%.
- Hiệu ứng lượng là thành phần dương lớn nhất trong cầu nối: +7.410 VND.
- Giá thực nhận trong từng ô đóng góp +2.340 VND.
- Cơ cấu khách hàng làm giảm khoảng18,79 VND theo thứ tự cầu nối đã chọn.
- Cơ cấu sản phẩm trong từng nhóm làm giảm khoảng551,21 VND.
- Nhóm New đóng góp +5.060 VND; Returning đóng góp +4.120 VND.
- Standard đóng góp +6.260 VND; Premium đóng góp +2.920 VND.

Từ đó, có thể đặt ra các câu hỏi tiếp theo:

1. Lượng tăng đến từ nhiều khách hàng hơn, nhiều đơn vị trên mỗi khách hàng hay thay đổi tần suất mua?
2. Giá thực nhận tăng do thay đổi giá niêm yết, giảm mức chiết khấu hay dịch chuyển trong các biến thể sản phẩm?
3. Vì sao tỷ trọng Premium giảm trong cả hai nhóm? Có thay đổi về nguồn cung, giá, tồn kho hoặc hành vi lựa chọn không?
4. Nhóm New tăng nhanh hơn có duy trì được ở các kỳ sau hay chỉ là hiệu ứng acquisition ngắn hạn?
5. Tăng trưởng volume có làm tăng chi phí phục vụ, hoàn tiền hoặc rủi ro chất lượng không?

### 13.1. Gắn khuyến nghị với bằng chứng

| Phát hiện | Hành động phân tích/kinh doanh tiếp theo | Chỉ số theo dõi |
| --- | --- | --- |
| Volume là động lực lớn | Kiểm tra nguồn tăng lượng và năng lực phục vụ | Units, active customers, fulfillment |
| Price effect dương | Tách giá niêm yết, discount và voucher | Realized price, discount rate |
| Premium mix giảm | Kiểm tra availability, conversion và price gap | Premium share, stock availability |
| New đóng góp tăng | Theo dõi retention và repeat purchase | Repeat rate, cohort revenue |
| Returning vẫn đóng góp lớn | Phân tích tần suất và giá trị vòng đời | Orders/customer, retention |

Không nên lập tức đề xuất tăng giá hoặc cắt khuyến mãi chỉ từ cầu nối này. Cần kiểm tra độ co giãn, lợi nhuận, retention, đối thủ, năng lực cung ứng và có thể cần thử nghiệm để ước lượng tác động.

## 14. Giới hạn của phương pháp

- **Phân rã là kế toán/mô tả:** nó phân bổ thay đổi quan sát được, không xác định nguyên nhân.
- **Phụ thuộc thứ tự:** cầu nối tuần tự phân bổ tương tác theo thứ tự đã chọn. Ghi rõ thứ tự; Shapley là một lựa chọn nếu cần đối xứng.
- **Giá thực nhận tổng hợp nhiều yếu tố:** muốn tách list price, discount, voucher và FX phải mở rộng mô hình.
- **Thay đổi mix có thể nội sinh:** khách hàng chọn sản phẩm theo giá, tồn kho, marketing và hành vi; không diễn giải mix effect như tác động can thiệp.
- **Entry/exit cần quy tắc:** ô mới hoặc biến mất không có giá tham chiếu ở cả hai kỳ.
- **Kỳ so sánh có thể không tương đương:** mùa vụ, số ngày, campaign, downtime và maturity cần được kiểm tra.
- **Doanh thu không phải lợi nhuận:** cần phân tích chi phí và margin trước khi kết luận giá trị kinh tế.
- **Rounding:** làm tròn từng thành phần có thể tạo sai lệch nhỏ; đối soát trên số đầy đủ rồi mới làm tròn khi trình bày.

Nếu cần kết luận rằng một thay đổi giá hoặc chiến dịch gây ra biến động, hãy thiết kế randomized experiment hoặc phương pháp nhân quả phù hợp. Cầu nối doanh thu có thể giúp chọn giả thuyết và metric cho bước tiếp theo.

## 15. Bài tập thực hành

**Bài 1 — Xác định metric contract.** Viết định nghĩa doanh thu dùng trong dự án. Nêu rõ lượng, giá thực nhận, giảm giá, hoàn tiền, thuế, tiền tệ, grain và hai kỳ so sánh.

**Bài 2 — Đối soát tổng.** Tính doanh thu baseline và current từ bốn ô dữ liệu. Tính chênh lệch tuyệt đối và phần trăm tăng trưởng.

**Bài 3 — Hiệu ứng lượng.** Tính giá bình quân baseline và hiệu ứng khi tăng tổng lượng từ400 lên460, giữ nguyên cơ cấu và giá baseline.

**Bài 4 — Hiệu ứng cơ cấu khách hàng.** Tính tỷ trọng New/Returning ở hai kỳ. Giải thích vì sao hiệu ứng segment mix trong cầu nối tuần tự hơi âm.

**Bài 5 — Hiệu ứng cơ cấu sản phẩm.** Tính tỷ trọng Premium trong từng nhóm ở hai kỳ. Giải thích vì sao thay đổi này làm giảm doanh thu ở giá baseline.

**Bài 6 — Hiệu ứng giá.** Tính chênh lệch giá từng ô nhân với units current. Đối soát tổng price effect.

**Bài 7 — Đóng góp theo nhóm.** Tính thay đổi doanh thu của New và Returning. Nhóm nào đóng góp nhiều hơn về số tuyệt đối?

**Bài 8 — Không cộng trùng.** Vì sao không cộng bảng đóng góp theo nhóm khách hàng với bảng đóng góp theo sản phẩm? Nêu một ví dụ phân tích double counting.

**Bài 9 — Thứ tự phân rã.** Giải thích vì sao thay cơ cấu trước volume có thể cho phân bổ khác. Khi nào nên dùng Shapley decomposition?

**Bài 10 — Trường hợp sản phẩm mới.** Một sản phẩm chỉ xuất hiện ở current, không có giá baseline. Đề xuất cách xử lý và nêu vì sao không được tự gán giá baseline bằng0.

**Bài 11 — Kiểm tra SQL/Python.** Nêu ít nhất năm kiểm tra chất lượng trước khi chạy cầu nối và hai assertion để xác nhận tổng bridge khớp revenue change.

**Bài 12 — Khuyến nghị.** Từ kết quả minh họa, viết ba giả thuyết tiếp theo cần kiểm tra trước khi đề xuất thay đổi giá, mix hoặc ngân sách marketing.

## 16. Đáp án tự đối chiếu

1. **Bài 1:** Metric contract cần xác định net/gross revenue, chính sách giảm giá/voucher/refund/tax, currency/FX, recognized timestamp, grain giao dịch và cách canonicalize. Lượng là đơn vị bán; giá thực nhận = net revenue/units. Kỳ baseline/current phải có mốc và timezone rõ.

2. **Bài 2:** Baseline =10.000+7.200+15.200+17.000=49.400 VND. Current =13.860+8.400+17.600+18.720=58.580 VND. Chênh lệch +9.180 VND; growth =9.180/49.400≈18,58%.

3. **Bài 3:** Giá bình quân baseline =49.400/400=123,50 VND/đơn vị. Volume effect =(460−400)×123,50=+7.410 VND.

4. **Bài 4:** New share từ140/400=35% lên180/460≈39,13%; Returning từ65% xuống≈60,87%. Giá bình quân baseline của New≈122,86 thấp hơn Returning≈123,85; tỷ trọng New tăng làm average baseline price theo segment giảm nhẹ. Segment mix effect≈−18,79 VND.

5. **Bài 5:** New Premium share từ40/140≈28,57% xuống48/180≈26,67%. Returning Premium share từ100/260≈38,46% xuống104/280≈37,14%. Premium có giá baseline cao hơn Standard trong từng nhóm; tỷ trọng Premium giảm nên product mix effect≈−551,21 VND.

6. **Bài 6:** New Standard:132×5=660; New Premium:48×(−5)=−240; Returning Standard:176×5=880; Returning Premium:104×10=1.040. Tổng=+2.340 VND.

7. **Bài 7:** New:22.260−17.200=+5.060 VND. Returning:36.320−32.200=+4.120 VND. New đóng góp nhiều hơn về số tuyệt đối trong fixture.

8. **Bài 8:** Hai bảng là hai lát cắt của cùng tổng revenue change. Mỗi bảng đều cộng thành9.180 VND. Cộng cả hai thành18.360 sẽ đếm cùng thay đổi hai lần.

9. **Bài 9:** Các yếu tố tương tác. Khi thay cơ cấu trước, lượng được áp dụng trên average price khác; vì vậy phần tương tác được phân bổ khác. Dùng Shapley khi cần phân bổ đối xứng, không phụ thuộc một thứ tự đơn lẻ và có thể chấp nhận tính toán phức tạp hơn.

10. **Bài 10:** Không có giá baseline cho ô mới. Tách new-product/entry effect, dùng một reference price có cơ sở nghiệp vụ hoặc trình bày phần không thể phân bổ riêng. Giá0 sẽ tạo một price effect giả và có thể làm sai tổng phân rã.

11. **Bài 11:** Kiểm tra grain/duplicate, missing segment/product, units dương, giá hợp lệ, currency nhất quán, revenue definition, kỳ đủ dữ liệu, returns/refunds, tổng nguồn và độ phủ ô. Assertion: np.isclose(bridge["effect"].sum(), revenue_change) và np.isclose(baseline_revenue + bridge["effect"].sum(), current_revenue).

12. **Bài 12:** Ví dụ giả thuyết: volume tăng do số khách active tăng hay frequency tăng; giá thực nhận tăng do discount giảm hay list price tăng; Premium mix giảm do stock availability hoặc conversion giảm. Cần kiểm tra dữ liệu theo cohort/market, margin, elasticity và thiết kế thử nghiệm nếu muốn kết luận tác động.

## 17. Checklist bàn giao dự án

### Phạm vi và dữ liệu
- [ ] Metric contract xác định net/gross revenue, currency và thời điểm ghi nhận.
- [ ] Grain, nhóm khách hàng, sản phẩm và kỳ so sánh đã thống nhất.
- [ ] Returns, cancellations, discounts, taxes và FX có quy tắc.
- [ ] Baseline/current có cùng định nghĩa và mức độ hoàn chỉnh.
- [ ] Các ô entry/exit hoặc lượng bằng0 được xử lý rõ.

### Phân rã và đối soát
- [ ] Đã công bố thứ tự cầu nối volume → segment mix → product mix → price.
- [ ] Các tỷ trọng trong mỗi nhóm cộng bằng1.
- [ ] Giá thực nhận được tính từ tổng revenue/tổng units.
- [ ] Tổng cell revenue khớp tổng kỳ.
- [ ] Tổng các hiệu ứng khớp revenue change.
- [ ] Phân tích đóng góp theo segment/product không bị cộng trùng.
- [ ] Rounding chỉ áp dụng sau khi đối soát số đầy đủ.

### Diễn giải và bàn giao
- [ ] Tách phát hiện mô tả khỏi giả thuyết nguyên nhân.
- [ ] Nêu giả định, giới hạn và các thay đổi cấu trúc.
- [ ] Không suy ra lợi nhuận chỉ từ doanh thu.
- [ ] Khuyến nghị gắn với chỉ số theo dõi và bước xác minh tiếp theo.
- [ ] Lưu truy vấn, code, phiên bản metric và thời điểm dữ liệu.

## 18. Ghi nhớ

- Doanh thu là lượng nhân giá thực nhận ở grain đã xác định; định nghĩa net/gross phải nhất quán giữa các kỳ.
- Biến động doanh thu có thể đến từ lượng, giá, cơ cấu khách hàng và cơ cấu sản phẩm.
- Cơ cấu khách hàng và cơ cấu sản phẩm là hai chiều khác nhau; khi phân rã đồng thời cần quy tắc để không đếm trùng.
- Cầu nối tuần tự dễ giải thích nhưng phụ thuộc thứ tự phân bổ tương tác; hãy khóa và công bố thứ tự.
- Đóng góp theo nhóm và đóng góp theo sản phẩm là hai lát cắt của cùng tổng, không cộng hai bảng với nhau.
- Giá thực nhận bình quân phải được tính bằng tổng doanh thu chia tổng lượng, không phải trung bình đơn giá không trọng số.
- Sản phẩm mới, sản phẩm ngừng bán và ô có lượng bằng0 cần quy tắc entry/exit riêng.
- Doanh thu tăng không đồng nghĩa lợi nhuận tăng; cần xem margin, chi phí và chất lượng giao dịch.
- Revenue bridge giải thích cấu trúc thay đổi quan sát được, không chứng minh chiến dịch hoặc thay đổi giá gây ra kết quả.
- Một khuyến nghị tốt nêu bằng chứng, giả định, giới hạn, chỉ số theo dõi và phép kiểm chứng tiếp theo.

Quy trình **“chốt metric contract → tổng hợp đúng grain → đối soát baseline/current → phân rã lượng → phân rã cơ cấu khách hàng → phân rã cơ cấu sản phẩm → phân rã giá → kiểm tra tổng → diễn giải theo phân khúc → đề xuất bước xác minh”** giúp DATA_ANALYTICS giải thích biến động doanh thu có hệ thống và đưa ra khuyến nghị kinh doanh có căn cứ.

