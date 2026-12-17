# So sánh số người dùng hoạt động theo kỳ lịch và cửa sổ trượt

## 1. Cùng một sản phẩm, vì sao có nhiều số “người dùng hoạt động”?

Một nhà quản lý hỏi: “Tháng 2 có bao nhiêu người dùng hoạt động?” Analyst trả lời **8 người**. Một dashboard khác hiển thị **10 người hoạt động trong 30 ngày gần nhất** tính tới ngày 28/02. Cả hai số có thể **đúng**, dù cùng xuất phát từ dữ liệu sự kiện và cùng một định nghĩa hoạt động.

Khác biệt nằm ở **cửa sổ thời gian**:

- **Theo kỳ lịch (calendar period):** đếm unique users trong một tháng, tuần hay ngày theo ranh giới cố định, ví dụ **01/02–28/02/2026**.
- **Theo cửa sổ trượt (rolling/trailing window):** đếm unique users trong **N ngày liên tiếp kết thúc tại một ngày tham chiếu**, ví dụ **30/01–28/02/2026**, tức 30 ngày.

Ở ngày 02/03, March month-to-date mới có hai ngày, còn rolling 30D vẫn quan sát hầu hết tháng 2. So hai chỉ số rồi nói “engagement giảm mạnh đầu tháng” là sai vì bộ đếm tháng lịch vừa **reset**.

Trong **DATA_ANALYTICS**, nhiệm vụ không chỉ tạo ra biểu đồ. Ta phải biến câu hỏi kinh doanh thành **hợp đồng metric có định nghĩa active, grain, timezone, mốc kỳ, độ đầy đủ dữ liệu**, sau đó dùng Python, R hoặc SQL để phân tích, kiểm tra giả thuyết và đề xuất hành động có căn cứ.

**Nguyên tắc:** một con số không có nhãn **cửa sổ bắt đầu/kết thúc, active rule và trạng thái nguồn** chưa phải KPI đủ để ra quyết định.

Mọi số liệu và user trong bài là **dữ liệu giả định để học tập**, không phải dữ liệu công ty thực.

## 2. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt calendar DAU/WAU/MAU, weekly/monthly-to-date và rolling 7/28/30-day active users.
2. Định nghĩa event nào biểu thị hành vi có giá trị, không gọi mọi app open hoặc push là active.
3. Tính distinct user theo ngày, tháng, tuần và cửa sổ N ngày mà không cộng đúp.
4. Xác định đúng kỳ hoàn chỉnh, kỳ còn dở, nguồn INCOMPLETE và lịch sử lookback thiếu.
5. Xử lý timezone, mốc 00:00, ranh giới tháng 28–31 ngày, late event và identity.
6. Xem **user vào/ra cửa sổ**, không chỉ nhìn hai rolling totals bằng nhau.
7. Dựng và đối soát metrics bằng Python, R, SQL; trực quan hóa có chú thích rõ.
8. Chọn chỉ số theo mục tiêu activation, engagement, theo dõi vận hành hoặc báo cáo theo lịch.

## 3. “Active” trước hết là một quy tắc nghiệp vụ

Một ứng dụng đặt thuê có thể ghi rất nhiều loại event. Nhưng sự kiện kỹ thuật hoặc push notification không nhất thiết cho thấy user chủ động tương tác với giá trị cốt lõi.

| Event | Có được tính là active trong bài này? | Lý do |
| --- | --- | --- |
| **search_completed** | **Có** | Người dùng chủ động tìm kiếm, hệ thống hoàn thành tìm kiếm hợp lệ |
| **listing_saved** | **Có** | Người dùng chủ động lưu sản phẩm quan tâm |
| **booking_request_accepted** | **Có** | Hệ thống chấp nhận yêu cầu đặt thuê |
| **app_opened** | **Không** | Chỉ mở ứng dụng chưa đủ cho định nghĩa có ý nghĩa này |
| **push_received** | **Không** | Thiết bị nhận thông báo không chứng minh user sử dụng sản phẩm |
| **background_sync** | **Không** | Tác vụ nền không phải hành vi chủ động |

Gọi tập event được chấp nhận là:

\[
\mathcal E_{\mathrm{active}}=
\{\mathrm{search\_completed},\mathrm{listing\_saved},
\mathrm{booking\_request\_accepted}\}.
\]

Định nghĩa:

\[
\boxed{
\mathrm{ActiveUsers}(W)=
\left|\left\{u:\exists e\text{ hợp lệ của }u,\ 
\mathrm{type}(e)\in\mathcal E_{\mathrm{active}},\
\mathrm{time}(e)\in W\right\}\right|.
}
\]

Một user có ba event hợp lệ trong cùng ngày được tính **1 active user-day** và **1 unique active user** trong bất kỳ cửa sổ bao gồm ngày đó.

**Đây là lựa chọn minh họa, không phải chuẩn áp cho mọi sản phẩm.** Ứng dụng học tập có thể dùng lesson_completed, app âm nhạc dùng content_played, sản phẩm giao dịch có thể dùng order_submitted. Chọn event dựa trên **giá trị người dùng nhận được**, không dựa vào event nào nhiều nhất hoặc dễ ghi log nhất.

## 4. Hợp đồng dữ liệu xuyên suốt

| Thành phần | Quy ước trong ví dụ |
| --- | --- |
| Product | Nền tảng tìm kiếm và đặt thuê giả định |
| Grain người dùng | **canonical_user_id**, không phải session/device/event |
| Qualifying events | search_completed, listing_saved, booking_request_accepted |
| Retry/dedup | Khóa **producer + event_id** của cùng occurrence |
| Grain trung gian | **user_id × local_date** sau lọc và dedup |
| Timezone | **Asia/Ho_Chi_Minh** |
| Tuần lịch | **Thứ Hai–Chủ Nhật** |
| Tháng lịch | Ngày 1 00:00 tới trước ngày 1 tháng kế tiếp |
| Rolling N ngày | N **ngày lịch địa phương** tính cả ngày cuối |
| Hai ngày báo cáo | **28/02/2026** và **02/03/2026** |
| As-of | Sau khi **02/03/2026 kết thúc** và nguồn đã COMPLETE |
| Lịch sử có sẵn | **30/01–02/03/2026**, giả định đầy đủ |
| Giới hạn lịch sử | Không đủ nguồn để báo **full January MAU** |

Trên dữ liệu thật phải kiểm tra source completeness theo ngày, clock skew, ingestion lag, schema version và identity mapping, chứ không thể suy nguồn đủ chỉ vì bảng có dòng.

## 5. Calendar DAU, WAU, MAU là gì?

**DAU (daily active users):** số người duy nhất có event đủ điều kiện trong **ngày lịch D**, theo timezone đã chốt:

\[
\mathrm{DAU}_D=
|\{u:\mathrm{active\ on\ local\ date\ }D\}|.
\]

**Calendar WAU:** số người duy nhất có activity trong **tuần lịch**, theo bài này từ **Thứ Hai 00:00 tới trước Thứ Hai tiếp theo**. Chữ “tuần” phải có định nghĩa: ISO Monday–Sunday, Sunday–Saturday hay lịch tài chính riêng.

**Calendar MAU:** số người duy nhất có activity từ ngày đầu tháng đến **trước ngày đầu tháng sau**:

\[
\mathrm{MAU}_m=
|\{u:\mathrm{active\ in\ calendar\ month\ }m\}|.
\]

**Không cộng DAU để ra WAU, hoặc cộng bốn WAU để ra MAU**. Một người có thể xuất hiện ở nhiều ngày/tuần và chỉ được tính một lần trong toàn kỳ.

Calendar MAU tháng 02/2026 có **28 ngày**; calendar MAU tháng 03/2026 có **31 ngày**. Khoảng quan sát khác độ dài, dù đều được gọi là “một tháng”.

## 6. Rolling 7/28/30 ngày được xác định ra sao?

Với \(D\) là local date cuối cùng và \(N\) là số ngày lịch:

\[
W_N(D)=\{D-(N-1),D-(N-2),\ldots,D\}.
\]

Khi biểu diễn timestamp, dùng khoảng **nửa mở**:

\[
\boxed{
W_N(D)=
[\operatorname{midnight}(D+1)-N\text{ ngày lịch},
\ \operatorname{midnight}(D+1)).
}
\]

Trong timezone có DST, **N ngày lịch** không nhất thiết bằng đúng \(24N\) giờ; cần tính ranh giới local date rồi đổi sang UTC nếu truy vấn timestamp lưu UTC.

| Chỉ số | Ngày kết thúc | Ngày đầu nằm trong cửa sổ | Ngày cuối |
| --- | --- | --- | --- |
| **Rolling 7D** | 28/02 | **22/02** | **28/02** |
| **Rolling 7D** | 02/03 | **24/02** | **02/03** |
| **Rolling 28D** | 28/02 | **01/02** | **28/02** |
| **Rolling 30D** | 28/02 | **30/01** | **28/02** |
| **Rolling 30D** | 02/03 | **01/02** | **02/03** |

**Rolling 30 ngày không đồng nghĩa một tháng lịch.** Tại 28/02, nó chứa thêm 30–31/01. Tại 02/03, nó có cả tháng 2 và hai ngày tháng 3.

## 7. Tên MAU phải nói rõ calendar hay rolling

Không nên chỉ đặt tên cột **mau** hoặc thẻ dashboard **Monthly active users** khi các nhóm có thể hiểu khác nhau.

| Tên nhãn đầy đủ | Cửa sổ thực tế |
| --- | --- |
| **February 2026 calendar MAU** | 01–28/02 |
| **March MTD active users, as of 02/03** | 01–02/03, kỳ **chưa hoàn chỉnh** |
| **Rolling 28D active users ending 28/02** | 01–28/02 |
| **Rolling 30D active users ending 28/02** | 30/01–28/02 |
| **Rolling 30D active users ending 02/03** | 01/02–02/03 |

Metric catalog cần ghi **active event set**, **canonical identity**, **reporting timezone**, **period alignment**, **source completeness** và **as-of**. Đừng thay rolling thành calendar qua một lần chỉnh dashboard rồi so chuỗi cũ/mới như cùng một KPI.

## 8. Bộ dữ liệu nhỏ gồm 12 user đi qua ranh giới tháng

Giả sử bảng sau liệt kê những **ngày đã có ít nhất một active event hợp lệ**. Mọi ngày đều thuộc năm 2026, theo Asia/Ho_Chi_Minh.

| User | Những ngày active hợp lệ |
| --- | --- |
| **U01** | 30/01, 01/02, 28/02, 01/03 |
| **U02** | 31/01, 02/02, 02/03 |
| **U03** | 31/01 |
| **U04** | 01/02, 15/02, 02/03 |
| **U05** | 08/02, 28/02 |
| **U06** | 14/02 |
| **U07** | 20/02, 01/03 |
| **U08** | 27/02 |
| **U09** | 28/02 |
| **U10** | 01/03 |
| **U11** | 02/03 |
| **U12** | 30/01 |

U05 có **hai event active khác nhau vào 08/02**, nhưng bảng ngày hoạt động chỉ liệt kê 08/02 một lần. Số event occurrences **không bằng số user-days**. Trong phần Python sẽ bổ sung event retry và một vài event không qualifying để luyện lọc.

Các user U03 và U12 **chỉ active ở tháng 1** trong bộ ví dụ. U10 và U11 **chỉ active ở tháng 3**. Hai nhóm này giúp thấy sự khác nhau giữa calendar và rolling.

## 9. Calendar MAU tháng 02/2026

Từ 01/02 đến hết 28/02, tập active unique là:

\[
S_{\mathrm{Feb}}=
\{\mathrm{U01,U02,U04,U05,U06,U07,U08,U09}\}.
\]

\[
\boxed{\mathrm{Calendar\ Feb\ MAU}=|S_{\mathrm{Feb}}|=\mathbf{8}.}
\]

U03/U12 không có event active trong tháng 2; U10/U11 bắt đầu active tháng 3. Một người có hai hay ba ngày hoạt động trong tháng vẫn **chỉ đếm một lần**.

Vì nguồn bắt đầu từ 30/01, nếu tính 4 người active từ 30–31/01 thì chỉ được ghi **partial January active users**, **không** được gọi đó là full January MAU.

## 10. Rolling 30D kết thúc 28/02

Cửa sổ 30 ngày gồm **30/01–28/02**. Nó chứa tập tháng 2 cùng **U03 và U12** từ cuối tháng 1:

\[
S_{\mathrm{R30,Feb28}}=
S_{\mathrm{Feb}}\cup\{\mathrm{U03,U12}\}.
\]

\[
\boxed{\mathrm{R30}_{28/02}=\mathbf{10}.}
\]

| Tại 28/02 | User unique | Độ dài và giới hạn |
| --- | ---: | --- |
| **Calendar February MAU** | **8** | 01–28/02, 28 ngày |
| **Rolling 28D** | **8** | 01–28/02, 28 ngày |
| **Rolling 30D** | **10** | 30/01–28/02, 30 ngày |

Chênh giữa 10 và 8 là \( (10-8)/8=\boxed{25\%} \), **nhưng không phải tăng trưởng engagement 25%**: hai cửa sổ **không cùng độ dài và không cùng ngày bắt đầu**.

## 11. March MTD và rolling 30D tại ngày 02/03

**Calendar March MTD 01–02/03** có:

\[
S_{\mathrm{Mar,MTD}}=
\{\mathrm{U01,U02,U04,U07,U10,U11}\},
\quad \boxed{|S_{\mathrm{Mar,MTD}}|=6}.
\]

**Rolling 30D tại 02/03** (01/02–02/03) có tám user từng active trong tháng 2 cộng hai người U10/U11:

\[
S_{\mathrm{R30,Mar2}}=
\{\mathrm{U01,U02,U04,U05,U06,U07,U08,U09,U10,U11}\},
\]

\[
\boxed{\mathrm{R30}_{02/03}=\mathbf{10}.}
\]

| Kỳ báo cáo | Số active unique | Trạng thái |
| --- | ---: | --- |
| Full calendar February | **8** | 28 ngày, COMPLETE |
| March MTD tới 02/03 | **6** | Chỉ 2 ngày của tháng |
| Rolling 30D at 28/02 | **10** | Đủ 30 ngày |
| Rolling 30D at 02/03 | **10** | Đủ 30 ngày |

**Không diễn giải 8→6 là “MAU giảm 25% từ tháng 2 sang tháng 3”.** Chỉ số tháng 3 **chưa đủ kỳ**; so một tháng đầy đủ với hai ngày không có ý nghĩa tăng trưởng.

## 12. Rolling totals bằng nhau nhưng user vào/ra khác nhau

Tại 28/02:

\[
S_0=
\{\mathrm{U01,U02,U03,U04,U05,U06,U07,U08,U09,U12}\}.
\]

Tại 02/03:

\[
S_1=
\{\mathrm{U01,U02,U04,U05,U06,U07,U08,U09,U10,U11}\}.
\]

| Loại thay đổi | Số người | ID |
| --- | ---: | --- |
| Giao của hai tập | **8** | U01, U02, U04, U05, U06, U07, U08, U09 |
| Chỉ có ở snapshot 28/02 | **2** | U03, U12 |
| Chỉ có ở snapshot 02/03 | **2** | U10, U11 |
| Union | **12** | U01–U12 |

\[
|S_0|=|S_1|=10,\quad |S_0\cap S_1|=8,
\quad |S_0\cup S_1|=12.
\]

**Overlap từ tập trước** \(8/10=\boxed{80\%}\); **Jaccard similarity** \(8/12=\boxed{66,67\%}\).

**Không gọi 80% là day-2 retention.** Hai rolling-30-day windows tại 28/02 và 02/03 **chồng lấn 28 ngày**, vì vậy một người chỉ active một lần giữa tháng 2 có thể có mặt trong cả hai tập. Retention cần cohort và quy tắc quay lại được thiết kế riêng.

## 13. Tuần lịch và rolling 7D

Với tuần từ **Thứ Hai đến Chủ Nhật**:

- Calendar WAU **23/02–01/03**: U01, U05, U07, U08, U09, U10 ⇒ **6 người**.
- Calendar current-week WTD **02/03–02/03** (tuần 02/03–08/03 chưa kết thúc): U02, U04, U11 ⇒ **3 người tạm tính**.
- Rolling 7D **22/02–28/02**: U01, U05, U08, U09 ⇒ **4 người**.
- Rolling 7D **24/02–02/03**: U01, U02, U04, U05, U07, U08, U09, U10, U11 ⇒ **9 người**.

| Chỉ số | Cửa sổ | Unique users |
| --- | --- | ---: |
| **Calendar WAU** | 23/02–01/03, tuần hoàn chỉnh | **6** |
| **Current-week WTD** | 02/03, chưa phải full week | **3** |
| **Rolling 7D at 28/02** | 22/02–28/02 | **4** |
| **Rolling 7D at 02/03** | 24/02–02/03 | **9** |

Calendar WAU và rolling 7D đều dài bảy ngày khi đủ kỳ, nhưng **ranh giới không mặc định trùng**. Không thể so 6 với 9 mà không nêu các ngày thực tế.

## 14. DAU và tỷ số stickiness chỉ là các proxy

Ngày 02/03 có ba người active hợp lệ: U02, U04, U11.

\[
\boxed{\mathrm{DAU}_{02/03}=3.}
\]

Tại cùng ngày, rolling 7D=9 và rolling 30D=10:

\[
\mathrm{DAU/R7D}=3/9=\boxed{33,33\%},
\]

\[
\mathrm{DAU/R30D}=3/10=\boxed{30\%}.
\]

Các tỷ số DAU/WAU/MAU thường được dùng làm **stickiness proxy**, nhưng **không phải xác suất retention** và không trực tiếp là số ngày sử dụng trung bình. Chúng nhạy với ngày được chọn, mùa vụ, traffic mix, active event contract và coverage.

Muốn đo **tần suất**, nên tính thêm active days per user và phân phối 1, 2, 3+ ngày trong cùng kỳ. Muốn đo **giữ chân**, phải theo cohort cố định qua những kỳ sau.

## 15. Vì sao không cộng DAU hay WAU để ra MAU?

U01 hoạt động 01/02 và 28/02; U05 hoạt động 08/02 và 28/02. Cộng DAU tháng 2 sẽ **đếm mỗi người hai lần**; February MAU chỉ tính mỗi người một lần.

\[
\sum_{d\in W}\mathrm{DAU}_d
=\sum_u\text{số ngày active của user }u\text{ trong }W,
\]

nhưng:

\[
\mathrm{ActiveUsers}(W)=
\sum_u\mathbb{1}\{\text{số ngày active của }u\text{ trong }W>0\}.
\]

Ba chỉ số trả lời ba câu hỏi khác nhau:

- **Total active user-days:** tổng người-ngày hoạt động.
- **Unique active users:** bao nhiêu người hoạt động ít nhất một lần.
- **Active days per active user:** tổng người-ngày chia unique users trong **cùng cửa sổ**.

Tương tự, một user có thể active ở bốn tuần trong tháng; cộng bốn WAU không phải MAU.

## 16. Chọn loại cửa sổ theo mục đích

| Nhu cầu | Metric nên cân nhắc | Hạn chế cần ghi |
| --- | --- | --- |
| Báo cáo kinh doanh/tháng kế toán | **Full calendar MAU** | Tháng 28/29/30/31 ngày |
| Theo dõi theo tuần vận hành | **Calendar WAU closed week** | Quy tắc week start |
| Giám sát hàng ngày | **Rolling 7D/28D/30D** | Các điểm liên tiếp chồng lấn mạnh |
| So những khoảng 4 tuần đồng nhất | **Rolling 28D** | Không giống mọi tháng lịch |
| Một tháng liên tục gần nhất | **Rolling 30D** | Không phải full calendar month |
| Theo dõi tiến độ tháng hiện hành | **MTD active users** | Chưa phải kết quả cả tháng |
| Kích hoạt người mới | **New-user cohort activation within N days of signup** | Khác active toàn user base |
| Giữ chân theo tuổi cohort | **Cohort retention** | Không thay bằng rolling-window overlap |

Nếu sản phẩm có mùa vụ theo thứ trong tuần, rolling 28D luôn gồm bốn tuần nguyên vẹn khi cửa sổ tính đủ 28 local dates; rolling 30D chứa số thứ trong tuần không đồng đều. Nhưng **chọn 28D chỉ vì uplift đẹp hơn** cũng là lựa chọn metric hậu nghiệm thiếu minh bạch.

## 17. Active count không bằng active rate

Một ví dụ **độc lập** với bộ 12 user:

| Kỳ | Eligible users | Active users | Active/eligible |
| --- | ---: | ---: | ---: |
| **P1** | 1.000 | 300 | **30%** |
| **P2** | 2.000 | 450 | **22,5%** |

Active users tăng 300→450, tức **+50% số người**; nhưng active/eligible giảm 30%→22,5%, tức **−7,5 điểm phần trăm**.

Không có mâu thuẫn: **quy mô người tham gia tăng**, nhưng **tỷ lệ tham gia trên quần thể đủ điều kiện giảm**. Khi cần đánh giá engagement, có thể cần cả số người và tỷ lệ, với denominator nhất quán theo business definition.

Đừng dùng “tất cả tài khoản từng tồn tại” làm mẫu số nếu đã có những người không còn quyền truy cập hoặc không thuộc thị trường; phải ghi rõ eligible population và snapshot.

## 18. Activation khác engagement theo kỳ

**Activation** thường là người dùng mới đạt một **milestone giá trị** trong N ngày **tính từ signup hoặc lần đủ điều kiện đầu tiên**:

\[
\mathrm{ActivationRate}_{7d}=
\frac{\text{new eligible users đạt milestone trong 7 ngày từ t0}}
{\text{new eligible users đã đủ 7 ngày quan sát}}.
\]

**Engagement theo kỳ** hỏi có bao nhiêu người thuộc mọi nhóm tuổi tài khoản hoạt động trong một tuần/tháng/rolling window.

Một user đăng ký **28/02** và hoàn thành tìm kiếm có giá trị vào **02/03** có thể:

- Được tính vào **March MTD** và rolling 30D tại 02/03.
- Không thuộc February calendar MAU vì **không có active event trong tháng 2**.
- Vẫn được tính **activated within 7 days of signup**, nếu hành động đúng milestone.

Không dùng MAU thay trực tiếp activation và không gọi overlap giữa hai rolling windows là retention.

## 19. Kỳ đang diễn ra, nguồn chưa hoàn chỉnh và thiếu lịch sử

| Tình trạng | Ví dụ | Cách báo |
| --- | --- | --- |
| **Full calendar month** | February đã kết thúc và source COMPLETE | Báo February MAU |
| **Partial calendar month** | March mới có 01–02/03 | Ghi March MTD, không gọi full MAU |
| **Complete rolling window** | R30D 01/02–02/03 đủ nguồn | Báo rolling 30D as of 02/03 |
| **Source INCOMPLETE** | SDK lỗi ngày 01/03 | Không coi user thiếu log là inactive |
| **Insufficient lookback** | Có data từ 01/02, muốn R30D tại 28/02 | Thiếu 30–31/01, phải báo NA/warm-up |
| **Late arrival** | Offline event 27/02 tới collector 04/03 | Backfill và phiên bản as-of |

**Một tháng đã kết thúc không có nghĩa nguồn đã đủ.** Một ngày không có event có thể là ngày không ai hoạt động hoặc là ngày pipeline hỏng; nếu nguồn chưa được xác minh COMPLETE, không được tự điền số 0.

**Rolling N ngày cần N ngày lịch sử hoàn chỉnh.** Những ngày đầu không đủ lookback không phải ngày hoạt động thấp; phải tách khỏi phần số liệu chính thức.

## 20. Timezone: một phút có thể làm đổi tháng

Một người ở Việt Nam tìm sản phẩm lúc **00:15 ngày 01/03/2026 (Asia/Ho_Chi_Minh)**; UTC timestamp tương ứng là **17:15 ngày 28/02/2026**:

\[
\text{2026-02-28 17:15 UTC}
\Longleftrightarrow
\text{2026-03-01 00:15 UTC+07}.
\]

Nếu group theo UTC month thì event vào February; theo reporting timezone Việt Nam thì vào March. Do đó:

1. Lưu timestamp gốc theo UTC với timezone rõ ràng.
2. Chuyển về timezone báo cáo **trước khi** tách local date.
3. Dùng khoảng nửa mở \([start,end)\) trong SQL để tránh trùng mốc 00:00.
4. Đối soát client occurred_at với server received_at để phát hiện clock skew.
5. Giải quyết event đến muộn trước khi gắn vào cohort/ngày.
6. Với thị trường có daylight saving time, **30 local dates không nhất thiết bằng 720 giờ**.

Không trộn timezone của thị trường, thiết bị và warehouse mà không có hợp đồng định nghĩa ngày rõ ràng.

## 21. Identity, replay và coverage có thể tạo ra tăng trưởng giả

- **Retry cùng event_id:** làm tăng raw records nhưng không có thêm occurrence thật.
- **Anonymous → login:** một người bị đếm thành hai nếu thiếu identity mapping.
- **Nhiều thiết bị trên một người:** device ID không phải canonical user.
- **Overmerge:** người khác nhau nhưng dùng chung thiết bị bị tính là một.
- **Bot/test/internal accounts:** tạo traffic không đại diện quần thể mục tiêu.
- **App background, push received:** tạo event nhưng không phải hoạt động có giá trị theo contract.
- **SDK lỗi, consent, ad blockers:** event vắng mặt **không chứng minh** user không tương tác.
- **JOIN fanout:** ghép lịch sử identity có nhiều bản ghi và nhân event.
- **Schema drift:** tên sự kiện thay đổi sau release, số active giảm giả.

Nên tạo một bảng chuẩn **canonical_user_id × local_date** sau khi lọc active events, deduplicate, chuẩn hóa identity/timezone và kiểm tra nguồn. Cùng một bảng chuẩn nên phục vụ cả calendar và rolling metrics.

## 22. Python — tạo raw events, khử retry và tính user-days

Trong bộ 12 user, có **22 qualified event occurrences**; U05 ngày 08/02 có hai events khác nhau. Thêm một replay trùng event_id và ba events không đủ điều kiện active, tổng cộng **26 raw records**. Code tự chứa, dùng pandas/NumPy, **chưa chạy trong giai đoạn biên soạn**.

~~~python
import pandas as pd
import numpy as np

qualified = [
    ("U01", "2026-01-30", "search_completed"),
    ("U01", "2026-02-01", "listing_saved"),
    ("U01", "2026-02-28", "search_completed"),
    ("U01", "2026-03-01", "booking_request_accepted"),
    ("U02", "2026-01-31", "search_completed"),
    ("U02", "2026-02-02", "search_completed"),
    ("U02", "2026-03-02", "listing_saved"),
    ("U03", "2026-01-31", "listing_saved"),
    ("U04", "2026-02-01", "search_completed"),
    ("U04", "2026-02-15", "listing_saved"),
    ("U04", "2026-03-02", "booking_request_accepted"),
    ("U05", "2026-02-08", "search_completed"),
    ("U05", "2026-02-08", "listing_saved"),
    ("U05", "2026-02-28", "search_completed"),
    ("U06", "2026-02-14", "search_completed"),
    ("U07", "2026-02-20", "booking_request_accepted"),
    ("U07", "2026-03-01", "search_completed"),
    ("U08", "2026-02-27", "listing_saved"),
    ("U09", "2026-02-28", "search_completed"),
    ("U10", "2026-03-01", "search_completed"),
    ("U11", "2026-03-02", "listing_saved"),
    ("U12", "2026-01-30", "search_completed"),
]
raw = pd.DataFrame(
    qualified, columns=["user_id", "active_date", "event_name"]
)
raw["producer"] = "domain_service"
raw["event_id"] = [
    f"event-{i:03d}" for i in range(1, len(raw) + 1)
]

# Một replay cùng occurrence của U01 ngày 28/02.
retry = raw.loc[
    raw["user_id"].eq("U01")
    & raw["active_date"].eq("2026-02-28")
].iloc[[0]].copy()

# Event kỹ thuật không đủ điều kiện tính active.
noise = pd.DataFrame([
    ("U03", "2026-03-01", "app_opened",
     "client", "noise-001"),
    ("U09", "2026-02-28", "app_opened",
     "client", "noise-002"),
    ("U12", "2026-03-02", "push_received",
     "notification_service", "noise-003"),
], columns=[
    "user_id", "active_date", "event_name",
    "producer", "event_id"
])
raw = pd.concat([raw, retry, noise], ignore_index=True)
raw["active_date"] = pd.to_datetime(
    raw["active_date"]
).dt.normalize()
assert len(qualified) == 22
assert len(raw) == 26

# Không được lặng lẽ drop event_id có payload mâu thuẫn.
keys = ["producer", "event_id"]
for col in ["user_id", "active_date", "event_name"]:
    assert (
        raw.groupby(keys)[col].nunique(dropna=False).max() == 1
    )
events = raw.drop_duplicates(keys).copy()
assert len(events) == 25

active_names = {
    "search_completed",
    "listing_saved",
    "booking_request_accepted",
}
active_events = events.loc[
    events["event_name"].isin(active_names)
].copy()
assert len(active_events) == 22

# Chuẩn hóa grain: một user × một ngày địa phương.
user_days = (
    active_events[["user_id", "active_date"]]
    .drop_duplicates()
    .sort_values(["active_date", "user_id"])
    .reset_index(drop=True)
)
assert len(user_days) == 21
assert user_days["user_id"].nunique() == 12
assert not user_days.duplicated(
    ["user_id", "active_date"]
).any()
print(user_days)
~~~

**Đối soát:** 26 raw records → 25 unique occurrences → 22 qualified events → 21 unique user-days → 12 unique users toàn lịch sử. Không một con số nào được gọi MAU trước khi **lọc đúng tháng và distinct users**.

## 23. Python — tính calendar month và rolling N ngày

Code tiếp nối user_days ở mục 22. Hàm chỉ tính **số học distinct**, không tự kiểm tra source completeness hoặc số ngày lookback có đủ hay không.

~~~python
import pandas as pd
import numpy as np

def active_inclusive(day_table, start, end):
    start = pd.Timestamp(start).normalize()
    end = pd.Timestamp(end).normalize()
    if end < start:
        raise ValueError("end phải >= start")
    mask = (
        day_table["active_date"].ge(start)
        & day_table["active_date"].le(end)
    )
    return int(day_table.loc[mask, "user_id"].nunique())

def rolling_n(day_table, end_day, n_days):
    if not isinstance(n_days, int) or n_days < 1:
        raise ValueError("n_days phải là số nguyên dương")
    end = pd.Timestamp(end_day).normalize()
    first = end - pd.Timedelta(days=n_days - 1)
    return active_inclusive(day_table, first, end)

def calendar_month(day_table, year, month):
    first = pd.Timestamp(year=year, month=month, day=1)
    next_month = first + pd.offsets.MonthBegin(1)
    mask = (
        day_table["active_date"].ge(first)
        & day_table["active_date"].lt(next_month)
    )
    return int(day_table.loc[mask, "user_id"].nunique())

feb_mau = calendar_month(user_days, 2026, 2)
mar_mtd = active_inclusive(
    user_days, "2026-03-01", "2026-03-02"
)
r28_feb = rolling_n(user_days, "2026-02-28", 28)
r28_mar = rolling_n(user_days, "2026-03-02", 28)
r30_feb = rolling_n(user_days, "2026-02-28", 30)
r30_mar = rolling_n(user_days, "2026-03-02", 30)
r7_feb = rolling_n(user_days, "2026-02-28", 7)
r7_mar = rolling_n(user_days, "2026-03-02", 7)
dau_mar = active_inclusive(
    user_days, "2026-03-02", "2026-03-02"
)
assert feb_mau == 8
assert mar_mtd == 6
assert r28_feb == 8 and r28_mar == 10
assert r30_feb == r30_mar == 10
assert r7_feb == 4 and r7_mar == 9
assert dau_mar == 3

print({
    "calendar_Feb_MAU": feb_mau,
    "March_MTD_to_02Mar": mar_mtd,
    "R28_Feb28": r28_feb,
    "R30_Feb28": r30_feb,
    "R30_Mar02": r30_mar,
    "R7_Feb28": r7_feb,
    "R7_Mar02": r7_mar,
    "DAU_Mar02": dau_mar
})
~~~

Trên dữ liệu production, gọi hàm rolling chỉ sau khi **availability/watermark table xác nhận N ngày đầy đủ**. Nếu không, kết quả thấp có thể đơn giản là **thiếu lịch sử**, không phải hoạt động thấp thật.

## 24. Python — tuần lịch hoàn chỉnh, WTD và rolling 7D

~~~python
import pandas as pd

calendar_week = active_inclusive(
    user_days, "2026-02-23", "2026-03-01"
)
current_wtd = active_inclusive(
    user_days, "2026-03-02", "2026-03-02"
)
trailing_week = rolling_n(
    user_days, "2026-03-02", 7
)
assert calendar_week == 6
assert current_wtd == 3
assert trailing_week == 9

days_week = user_days.copy()
days_week["week_start"] = (
    days_week["active_date"]
    - pd.to_timedelta(
        days_week["active_date"].dt.weekday, unit="D"
    )
)
weekly = (
    days_week.groupby("week_start")["user_id"]
    .nunique().rename("unique_users").reset_index()
)
row = weekly.loc[
    weekly["week_start"].eq(pd.Timestamp("2026-02-23"))
]
assert int(row["unique_users"].iloc[0]) == 6

print(weekly)
print("Full calendar week 23Feb-01Mar:", calendar_week)
print("WTD on 02Mar, partial week:", current_wtd)
print("Rolling 7D on 02Mar:", trailing_week)
~~~

Chỉ gọi **calendar WAU** cho tuần đã kết thúc; giá trị của tuần 02/03–08/03 đến hết 02/03 phải mang nhãn **WTD**. Nếu ngày 02/03 chưa đủ nguồn, cả WTD lẫn rolling cũng cần trạng thái cảnh báo.

## 25. Python — phân rã audience khi rolling totals không đổi

~~~python
import pandas as pd

def user_set(day_table, start, end):
    mask = (
        day_table["active_date"].ge(pd.Timestamp(start))
        & day_table["active_date"].le(pd.Timestamp(end))
    )
    return set(day_table.loc[mask, "user_id"])

s0 = user_set(
    user_days, "2026-01-30", "2026-02-28"
)
s1 = user_set(
    user_days, "2026-02-01", "2026-03-02"
)
shared = s0 & s1
left_window = s0 - s1
entered_window = s1 - s0

assert len(s0) == len(s1) == 10
assert shared == {
    "U01", "U02", "U04", "U05",
    "U06", "U07", "U08", "U09"
}
assert left_window == {"U03", "U12"}
assert entered_window == {"U10", "U11"}
assert len(s0 | s1) == 12
assert len(shared) / len(s0) == 0.8
print({
    "shared": sorted(shared),
    "left_window": sorted(left_window),
    "entered_window": sorted(entered_window),
    "overlap_pct": 100 * len(shared)/len(s0),
    "jaccard_pct": 100 * len(shared)/len(s0|s1)
})
~~~

Chú ý cách dùng từ: U03 và U12 **rời cửa sổ rolling**, chứ không có bằng chứng họ “churn” hoặc ngừng dùng sản phẩm vĩnh viễn. User có thể quay lại sau nhiều ngày.

## 26. Python — biểu đồ rolling 7D và 30D

Chỉ vẽ từ **28/02** vì đây là ngày đầu có đủ 30 ngày lịch sử kể từ **30/01** trong bộ ví dụ:

~~~python
import pandas as pd
import matplotlib.pyplot as plt

plot_days = pd.date_range(
    "2026-02-28", "2026-03-02", freq="D"
)
series = pd.DataFrame({"day": plot_days})
series["rolling_7d"] = [
    rolling_n(user_days, d, 7) for d in plot_days
]
series["rolling_30d"] = [
    rolling_n(user_days, d, 30) for d in plot_days
]

fig, ax = plt.subplots(figsize=(9, 4.5))
ax.plot(
    series["day"], series["rolling_7d"],
    marker="o", label="Rolling 7D"
)
ax.plot(
    series["day"], series["rolling_30d"],
    marker="s", label="Rolling 30D"
)
ax.set_title("Unique active users theo cửa sổ trượt")
ax.set_xlabel("Ngày kết thúc cửa sổ (2026)")
ax.set_ylabel("Số người dùng duy nhất")
ax.set_ylim(bottom=0)
ax.grid(axis="y", alpha=0.2)
ax.legend()
fig.autofmt_xdate()
fig.tight_layout()
plt.show()
print(series)
~~~

Các điểm rolling 30D kề nhau **chồng lấn 29/30 ngày**, nên một đường trông mượt không tự chứng minh hành vi ổn định. Đây chỉ có ba mốc có đủ lookback; không suy xu hướng dài hạn hoặc tác động causal từ nó.

## 27. SQL — tính rolling unique users không gây JOIN fanout

Trong warehouse PostgreSQL-style, giả định đã có bảng **active_user_days** với một dòng trên tổ hợp **canonical user và local date** sau QA. Dùng hai subqueries riêng cho hai độ dài cửa sổ rồi ghép theo ngày, tránh tích chéo hai tập events.

~~~sql
WITH dates AS (
    SELECT x::date AS report_date
    FROM generate_series(
        DATE '2026-02-28',
        DATE '2026-03-02',
        INTERVAL '1 day'
    ) AS x
),
seven AS (
    SELECT d.report_date,
           COUNT(DISTINCT u.canonical_user_id) AS r7d
    FROM dates AS d
    LEFT JOIN active_user_days AS u
      ON u.local_date >= d.report_date - INTERVAL '6 days'
     AND u.local_date <= d.report_date
    GROUP BY d.report_date
),
thirty AS (
    SELECT d.report_date,
           COUNT(DISTINCT u.canonical_user_id) AS r30d
    FROM dates AS d
    LEFT JOIN active_user_days AS u
      ON u.local_date >= d.report_date - INTERVAL '29 days'
     AND u.local_date <= d.report_date
    GROUP BY d.report_date
)
SELECT d.report_date, s.r7d, t.r30d
FROM dates AS d
JOIN seven AS s USING (report_date)
JOIN thirty AS t USING (report_date)
ORDER BY d.report_date;
~~~

**Calendar February MAU** trực tiếp trên cùng bảng:

~~~sql
SELECT COUNT(DISTINCT canonical_user_id) AS feb_mau
FROM active_user_days
WHERE local_date >= DATE '2026-02-01'
  AND local_date < DATE '2026-03-01';
~~~

Kết quả giả định của query calendar là **8**. Query rolling vẫn có thể tốn chi phí trên dữ liệu lớn; materialized user-day, incremental sets/bitmaps hoặc approximate sketches có sai số được báo rõ có thể phù hợp hơn.

**Không** thay COUNT DISTINCT rolling bằng tổng DAU. Query cũng chưa có điều kiện source COMPLETE: trước khi chạy cho báo cáo thật, cần gate source availability và N ngày lookback để không phát sinh số thấp giả.

## 28. R base — đối chiếu kết quả từ ngày active hợp lệ

Đoạn R độc lập với Python và không cần file ngoài:

~~~r
user_dates <- list(
  U01=c("2026-01-30","2026-02-01",
        "2026-02-28","2026-03-01"),
  U02=c("2026-01-31","2026-02-02","2026-03-02"),
  U03=c("2026-01-31"),
  U04=c("2026-02-01","2026-02-15","2026-03-02"),
  U05=c("2026-02-08","2026-02-28"),
  U06=c("2026-02-14"),
  U07=c("2026-02-20","2026-03-01"),
  U08=c("2026-02-27"),
  U09=c("2026-02-28"),
  U10=c("2026-03-01"),
  U11=c("2026-03-02"),
  U12=c("2026-01-30")
)
d <- do.call(rbind, lapply(names(user_dates), function(u) {
  data.frame(user_id=u, day=as.Date(user_dates[[u]]))
}))
row.names(d) <- NULL
stopifnot(nrow(d)==21, length(unique(d$user_id))==12)

active_inclusive <- function(x, start, end) {
  v <- x$user_id[
    x$day >= as.Date(start) & x$day <= as.Date(end)
  ]
  length(unique(v))
}
rolling <- function(x, end, n) {
  stopifnot(n>=1, n==as.integer(n))
  last_day <- as.Date(end)
  active_inclusive(x, last_day-(n-1), last_day)
}

feb <- active_inclusive(d, "2026-02-01", "2026-02-28")
mar_mtd <- active_inclusive(d, "2026-03-01", "2026-03-02")
r30_feb <- rolling(d, "2026-02-28", 30)
r30_mar <- rolling(d, "2026-03-02", 30)
r7_feb <- rolling(d, "2026-02-28", 7)
r7_mar <- rolling(d, "2026-03-02", 7)
dau_mar <- active_inclusive(d, "2026-03-02", "2026-03-02")
stopifnot(
  feb==8, mar_mtd==6,
  r30_feb==10, r30_mar==10,
  r7_feb==4, r7_mar==9, dau_mar==3
)
print(c(
  Feb_MAU=feb, March_MTD=mar_mtd,
  R30_Feb28=r30_feb, R30_Mar02=r30_mar,
  R7_Feb28=r7_feb, R7_Mar02=r7_mar
))
~~~

Python và R cùng số cho thấy phép tính nhất quán, **không chứng minh nguồn thực đã đầy đủ hoặc các user ID được liên kết đúng**. Dữ liệu thực cần source contract, timezone conversion, identity và watermark.

## 29. Gợi ý dashboard giúp ra quyết định đúng

| Thành phần | Nhãn minh họa | Trạng thái |
| --- | --- | --- |
| Calendar MAU đã chốt | **February 2026 — 8 active users** | COMPLETE, 28 ngày |
| Current-month MTD | **01–02 March 2026 — 6 users** | PARTIAL MONTH |
| Rolling 30D | **01 February–02 March — 10 users** | 30 local dates hoàn chỉnh |
| Rolling 7D | **24 February–02 March — 9 users** | 7 local dates hoàn chỉnh |
| Calendar WAU | **23 February–01 March — 6 users** | Tuần Thứ Hai–Chủ Nhật đã đóng |
| Current-week WTD | **02 March — 3 users** | Tuần mới bắt đầu |
| Audience changes | **2 users vào, 2 users ra R30D** | Quy mô bằng nhau, cấu trúc đổi |

Caption cần nêu: **“Calendar February MAU không phải rolling 30D; March MTD chưa tương đương full February; không so hai thẻ như tăng trưởng cùng định nghĩa.”**

Nếu dashboard có nhiều vùng thị trường hoặc kênh, event definition, timezone và unit phải nhất quán trước khi so. Người xem ảnh tĩnh vẫn cần nhìn thấy as-of, cửa sổ và source status; không đặt tất cả điều kiện quan trọng trong tooltip.

## 30. Tình huống ra quyết định: “Engagement tháng 3 đang giảm?”

Người quản lý thấy February MAU bằng **8**, March MTD chỉ **6** tính đến 02/03 và đề xuất chiến dịch khuyến mãi vì “hoạt động giảm 25%”.

Phân tích:

1. February được đo **28 ngày**, March MTD mới **hai ngày** — không phải so sánh cùng độ dài.
2. Rolling 30D at 28/02 và at 02/03 đều **10** trong dữ liệu giả định, chưa thấy giảm về quy mô rolling.
3. Tuy nhiên **hai user ra khỏi tập** và **hai user mới vào tập**; count giữ nguyên không đồng nghĩa audience giống nhau.
4. Rolling 7D đi từ **4 tới 9** nhưng cửa sổ khác ngày; chưa đủ chứng cứ kết luận do release, chiến dịch hay mùa vụ.
5. Nếu business thực sự quan tâm tỷ lệ gắn bó, cần thêm **eligible user base**, cohort signup, activation, retention và **active days per user**.
6. Trước suy luận nguyên nhân, cần kiểm tra identity, nguồn dữ liệu, active event semantics, ngày nghỉ và marketing mix.

**Khuyến nghị:** không kết luận “full-month engagement giảm 25%” từ February full so March partial. Theo dõi sau khi tháng 3 đóng hoặc dùng các rolling windows **cùng N ngày và cùng contract**, rồi thiết kế kiểm định phù hợp cho giả thuyết nghiệp vụ.

## 31. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách phòng tránh |
| --- | --- | --- |
| Gọi R30D là calendar MAU | Nhầm cửa sổ | Ghi start/end và N rõ ràng |
| So February full với March MTD | Giảm giả đầu tháng | So cùng stage hoặc chờ chốt |
| Cộng DAU/WAU thành MAU | Đếm trùng người | Unique canonical users trong kỳ |
| Đếm event/session thành active users | Phóng đại activity | Chọn grain đúng |
| Tính push_received thành active | Không đo hành vi giá trị | Active-event contract |
| Group theo UTC nhưng báo tháng Việt Nam | Sai ranh giới ngày | Đổi timezone trước khi group |
| Rolling 30D có chỉ 28 ngày history | Undercount | Lookback gate và warm-up |
| Một ngày nguồn lỗi trở thành 0 | Sụt giảm giả | INCOMPLETE/NA và backfill |
| Không dedup replay | Tăng event count giả | Producer + stable event_id |
| Guest/login là hai user | Overcount | Identity mapping as-of |
| Shared device gộp hai người | Undercount | Kiểm tra overmerge |
| Gọi R30 overlap là retention | Sai estimand | Cohort retention riêng |
| Xem DAU/R30 là xác suất quay lại | Suy diễn quá mức | Gọi stickiness proxy |
| Chỉ nhìn tổng rolling | Không thấy audience rotation | Tập giao, thêm, bớt |
| Đường rolling mượt được xem ít biến động thật | Cửa sổ chồng lấn | Báo thêm daily/calendar series |
| Đổi 28D/30D để có growth đẹp | Selective reporting | Chốt metric trước khi nhìn kết quả |
| Active count tăng đồng nghĩa active rate tăng | Quên denominator | Báo eligible base nhất quán |
| JOIN event và identity nhiều dòng rồi COUNT(*) | Fanout | Distinct canonical ID theo ngày |
| Dùng received_at thay occurred_at | Gán nhầm ngày/cohort | Event-time và watermark |
| Không công bố snapshot/as-of | Con số thay đổi sau backfill khó giải thích | Version dữ liệu và policy restatement |

## 32. Quy trình xây KPI có thể kiểm toán

~~~mermaid
flowchart TD
    A["Business question: engagement hay activation?"] --> B["Chốt qualifying active events và canonical user"]
    B --> C["Chuẩn hóa source, timestamp, timezone và identity"]
    C --> D["Dedup event theo producer và event_id"]
    D --> E["Tạo user × local_date"]
    E --> F["QA: source COMPLETE và đủ lookback"]
    F --> G{"Chọn kỳ đo"}
    G -->|"Calendar"| H["Tháng hoặc tuần lịch cố định"]
    G -->|"Rolling"| I["N local dates kết thúc tại as-of"]
    H --> J["Đếm distinct users"]
    I --> J
    J --> K["Audit audience overlap, entries/exits, denominator"]
    K --> L["Lưu metric version, window, timezone và snapshot"]
    L --> M["Diễn giải business, đánh giá giả thuyết và quyết định"]
~~~

Trong pipeline production cần thêm owner, SLA cập nhật, schema version, quality alerts, khả năng restate sau backfill và giới hạn quyền riêng tư. Với nhiều kỳ báo cáo, hãy đối chiếu số user unique từ một tập user-days thống nhất thay vì mỗi dashboard có một query lọc event riêng.

## 33. Bài tập thực hành độc lập

Bộ dữ liệu **khác**, tuyệt đối không cộng với U01–U12 của phần chính. Tất cả ngày dưới đây thuộc năm **2026** và là ngày địa phương trong cùng timezone. Nguồn active **COMPLETE tới hết 06/05**, nhưng lịch sử chỉ từ **27/04**.

| User | Ngày active hợp lệ |
| --- | --- |
| **P01** | 29/04, 01/05, 05/05 |
| **P02** | 30/04 |
| **P03** | 01/05, 06/05 |
| **P04** | 03/05 |
| **P05** | 06/05 |
| **P06** | 27/04 |
| **P07** | 02/05 |
| **P08** | 30/04, 06/05 |

P06 có thêm một sự kiện **push_received** vào 06/05 nhưng sự kiện đó **không hợp lệ** để tính active. P01 có một retry trùng event_id vào 05/05, không tạo active user-day mới.

**Yêu cầu:**

1. Tính active unique users trong **27–30/04**; vì sao chưa được gọi full April MAU?
2. Tính **May MTD 01–06/05**.
3. Tính rolling 7D kết thúc **05/05** (29/04–05/05) và **06/05** (30/04–06/05).
4. Tính rolling **10D 27/04–06/05**.
5. Tính calendar WAU **27/04–03/05** với quy tắc tuần Thứ Hai–Chủ Nhật.
6. Tính **DAU 06/05** và tỷ số DAU/R7D ở cùng ngày.
7. So hai tập R7D 05/05 và 06/05: tập giao, người rời, người vào.
8. Nếu pipeline hỏng ngày 04/05, có được coi DAU hôm đó bằng 0 để công bố R7D không?
9. Nêu ba điều cần kiểm tra trước khi kết luận May MTD thấp hơn full April đồng nghĩa engagement giảm.
10. Giải thích khác nhau giữa **activation trong 7 ngày từ signup** và **rolling 7D active users**.

Tự giải trước khi đọc đáp án. Luôn viết **cửa sổ ngày thực tế và danh sách người**, không chỉ kết quả cuối.

## 34. Tự đối chiếu bài tập

**1. Active 27–30/04:** P01, P02, P06, P08 ⇒ **4 unique users**. Chỉ có dữ liệu từ 27/04; không thể xác định full April MAU do thiếu 01–26/04.

**2. May MTD 01–06/05:** P01, P03, P04, P05, P07, P08 ⇒ **6 users**.

**3. R7D 29/04–05/05:** P01, P02, P03, P04, P07, P08 ⇒ **6 users**.

R7D 30/04–06/05: P01, P02, P03, P04, P05, P07, P08 ⇒ **7 users**.

**4. R10D 27/04–06/05:** P01–P08 ⇒ **8 users**.

**5. Calendar WAU 27/04–03/05:** P01, P02, P03, P04, P06, P07, P08 ⇒ **7 users**. P05 chỉ hoạt động 06/05.

**6. DAU 06/05:** P03, P05, P08 ⇒ **3 users**; P06 chỉ có push event nên không được tính. DAU/R7D \(=3/7\approx\boxed{42,86\%}\), một stickiness proxy, không phải retention.

**7. Giao của hai R7D:** P01, P02, P03, P04, P07, P08 ⇒ **6 người chung**. **Không ai rời**, **P05 vào**, count tăng **6→7**. P06 đã nằm ngoài cả hai cửa sổ vì chỉ active 27/04.

**8. Nếu 04/05 source INCOMPLETE:** không được mặc định zero. Rolling 7D chứa ngày đó chưa đủ chất lượng để công bố như dữ liệu complete; cần backfill, điều tra, hoặc gắn cảnh báo/NA.

**9. Ba gate:** (a) so **full vs full** hoặc **cùng stage MTD**, không full April vs partial May; (b) thống nhất event contract, timezone, source completeness, identity/lookback; (c) kiểm tra eligible base, traffic mix, chiến dịch, mùa vụ và cohort. Có thể xem thêm active days/user và retention.

**10. Activation 7D** theo new-user cohort, điều kiện đạt milestone trong bảy ngày **từ signup của từng người**, denominator là new users đủ điều kiện và trưởng thành. **Rolling 7D active** đếm người ở mọi độ tuổi tài khoản có ít nhất một qualified event trong bảy ngày trước as-of. Hai metric có quần thể và câu hỏi khác nhau.

## 35. Checklist trước khi công bố active-user metric

- [ ] Tên metric nêu rõ **calendar**, **MTD/WTD**, hay **rolling N ngày**.
- [ ] Active event contract chốt với product owner.
- [ ] Chỉ đếm canonical unique users, không nhầm event/session/device.
- [ ] Dedup retries theo producer+event_id và kiểm tra collisions.
- [ ] User-day grain được chuẩn hóa sau khi kiểm tra timezone.
- [ ] Tuần bắt đầu ngày nào và ranh giới tháng được thống nhất.
- [ ] Rolling N dùng đủ **N local dates** có lookback và nguồn COMPLETE.
- [ ] Full calendar period khác MTD/WTD chưa kết thúc.
- [ ] Có watermark, source completeness và xử lý late-arriving events.
- [ ] Không gán ngày nguồn thiếu thành zero.
- [ ] Có xem các tháng 28/29/30/31 ngày và DST nếu nhiều thị trường.
- [ ] Nếu phân tích rate, eligible denominator được định nghĩa rõ.
- [ ] DAU/MAU stickiness nêu chính xác mẫu số calendar hay rolling.
- [ ] Không gọi rolling overlap là cohort retention.
- [ ] Đã xem audience entries/exits khi rolling totals gần như giữ nguyên.
- [ ] Không gán nhân quả cho một release chỉ từ chuỗi rolling.
- [ ] Đã kiểm tra SDK coverage, privacy/consent, bot/test, identity mapping.
- [ ] Có test date boundaries, unique count, event replay trong Python/R/SQL.
- [ ] Query xử lý JOIN fanout và COUNT DISTINCT đúng grain.
- [ ] Dashboard hiển thị as-of, cửa sổ, timezone, N và trạng thái nguồn.
- [ ] Có owner, schema/metric version, snapshot và policy backfill/restate.
- [ ] Báo cáo tách rõ dữ liệu mô tả, giả thuyết và khuyến nghị.

**Ghi nhớ:** Calendar active users hỏi **“trong tuần hoặc tháng lịch có bao nhiêu người thực sự hoạt động?”**; rolling active users hỏi **“trong N ngày liên tiếp kết thúc tại ngày này có bao nhiêu người hoạt động?”**. Khác cửa sổ có thể cho kết quả khác mà không có sai sót. **Không gọi bộ đếm tháng reset là churn, rolling overlap là retention, hay push được nhận là tương tác có giá trị.** Khóa active definition, ID, timezone, cửa sổ và trạng thái nguồn trước khi so xu hướng hoặc đưa ra khuyến nghị kinh doanh.
