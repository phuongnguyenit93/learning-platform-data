# Xây dựng tiêu chí phân cấp theo phạm vi và hậu quả đối với người dùng

Một hệ thống có thể phát hàng nghìn cảnh báo trong một ngày, nhưng số lượng cảnh báo không phản ánh trực tiếp mức nghiêm trọng của sự cố đối với người dùng. Ngược lại, chỉ một sai lệch trong luồng ghi sổ hoặc một phân vùng nhỏ không thể đăng nhập có thể tạo ra hậu quả lớn, dù tổng tỷ lệ lỗi toàn hệ thống trông thấp. Vì vậy, để phân cấp sự cố đáng tin cậy, đội DevOps/SRE cần thiết kế tiêu chí dựa trên **ai bị ảnh hưởng, họ không thể làm gì, thiệt hại nặng tới đâu, kéo dài bao lâu và có thể khắc phục hay không**.

Trong module **DEVOPS_INCIDENT_MANAGEMENT**, nội dung này thuộc chương **Phân cấp và ưu tiên**. Bộ tiêu chí phân cấp là đầu vào để nhóm trực phát hiện và khai báo incident, huy động Incident Commander (IC), điều tra và giảm thiểu tác động, truyền thông chính xác, xác nhận khôi phục và rút kinh nghiệm trong postmortem không đổ lỗi. Bài học tập trung vào **cách xây dựng, kiểm thử và vận hành bộ tiêu chí severity**; ưu tiên hành động (priority), thời hạn phản hồi và quyền thông báo được quản lý bằng các quy định liên quan.

> **Nguyên tắc thiết kế:** Phạm vi ảnh hưởng cho biết *bao nhiêu và nhóm người dùng nào* chịu tác động. Hậu quả cho biết *người dùng bị ngăn cản hoặc chịu thiệt hại gì*. Severity là mức phân cấp tác động được quyết định từ các chiều đó, kèm bằng chứng và mức độ chắc chắn, chứ không phải chỉ là nhãn của cảnh báo.

Các thang `SEV1–SEV4` và số liệu xuất hiện trong bài là **ví dụ để xây dựng quy tắc**, không phải ngưỡng chuẩn ngành hay quy định mặc định của một doanh nghiệp. Đơn vị vận hành cần điều chỉnh theo hành trình người dùng, mục tiêu dịch vụ (SLO), sản lượng giao dịch, nghĩa vụ với khách hàng và chính sách dữ liệu của mình.

## 1. Từ mục tiêu kinh doanh đến tiêu chí kỹ thuật

### 1.1. Một bộ tiêu chí tốt cần trả lời gì?

Một bảng phân cấp đủ rõ để hai người trực độc lập có thể ra quyết định tương tự nhau khi cùng nhìn một tập bằng chứng. Bộ tiêu chí phải hỗ trợ các câu hỏi:

1. **Đối tượng nào bị ảnh hưởng?** Tất cả người dùng, một vùng địa lý, nhóm tenant, kênh mobile, một gói dịch vụ, hay một đối tác phụ thuộc?
2. **Hành trình nào bị gián đoạn?** Đăng nhập, tìm kiếm, tạo đơn, thanh toán, đọc dữ liệu, thao tác quản trị hay tiện ích phụ?
3. **Hậu quả là gì?** Không thể hoàn thành tác vụ, tác vụ chậm, kết quả sai, giao dịch trùng, dữ liệu bị mất hoặc lộ, phát sinh tổn thất tài chính?
4. **Tác động lớn tới đâu và kéo dài bao lâu?** Tỷ lệ, số lượng tuyệt đối, xu hướng, mức tập trung và thời gian trong các cửa sổ quan sát.
5. **Có phương án thay thế đủ an toàn không?** Người dùng có thực sự dùng được workaround không, và có tạo rủi ro mới về dữ liệu hay nghiệp vụ không?
6. **Ai có thẩm quyền phân cấp, xét lại và ngoại lệ?** IC, người trực, chủ dịch vụ, đầu mối an ninh/bảo mật hoặc người phụ trách nghiệp vụ?

Điều quan trọng là xây dựng **quy tắc có thể kiểm chứng**, ví dụ “trên 20% phiên thanh toán đủ điều kiện không hoàn tất trong cửa sổ 10 phút” thay cho các câu mơ hồ như “nhiều khách hàng phàn nàn”. Tuy nhiên, đo lường vẫn phải đi kèm đánh giá hậu quả: không dùng một phần trăm duy nhất để quyết định mọi loại incident.

### 1.2. Phân biệt severity với các nhãn khác

| Khái niệm | Câu hỏi được trả lời | Cách dùng trong quản lý sự cố |
|---|---|---|
| **Severity (SEV)** | Tác động hiện tại hoặc từng xảy ra đối với người dùng/dữ liệu nghiêm trọng đến đâu? | Kích hoạt cấp ứng cứu, vai trò IC, truyền thông và thống kê hậu kiểm |
| **Priority (P)** | Hành động nào phải được làm trước để tránh thiệt hại tiếp tục tăng? | Điều phối rollback, chuyển vùng, chặn ghi, thu thập bằng chứng, phục hồi |
| **Confidence** | Mức độ tin cậy của bằng chứng phân cấp là bao nhiêu? | Gắn `confirmed`, `estimated` hoặc `unknown` và chỉ định người xác minh |
| **Incident state** | Sự cố đang điều tra, giảm thiểu, theo dõi hay đã giải quyết? | Điều phối nhịp cập nhật và điều kiện đóng incident |
| **SLA/SLO** | Tổ chức đã cam kết hay đặt mục tiêu chất lượng/thời gian nào? | Cung cấp bối cảnh và các ngưỡng liên quan; không tự động thay thế đánh giá tác động |

Ví dụ, một lỗi ở canary chỉ ảnh hưởng 0,4% phiên hiện tại có thể mang **SEV3 tạm thời**, nhưng việc dừng kế hoạch nâng traffic trong 3 phút có **priority P0** để ngăn phạm vi lỗi bùng phát. Không sửa severity thành SEV1 chỉ để thể hiện nhu cầu hành động gấp nếu tác động hiện tại chưa tương ứng; thay vào đó, ghi rõ rủi ro dự báo và priority.

## 2. Xác định phạm vi ảnh hưởng từ góc nhìn người dùng

### 2.1. Chọn đúng đơn vị và mẫu số

Những con số “200 lỗi”, “20.000 request 5xx” hay “3 pod không khỏe” chỉ mô tả tín hiệu kỹ thuật. Để lượng hóa tác động người dùng, cần xác định các đơn vị liên quan:

| Đơn vị đo | Khi nào hữu ích | Cạm bẫy cần tránh |
|---|---|---|
| **Người dùng duy nhất bị ảnh hưởng** | Đánh giá bao nhiêu người gặp thất bại, chậm trễ hoặc dữ liệu sai | Một người có thể retry nhiều lần; không đếm mỗi request như một người |
| **Phiên/thao tác đủ điều kiện** | Đánh giá tác động trên hành trình thực tế như checkout hoặc đăng nhập | Không dùng tổng traffic API làm mẫu số cho một tính năng chỉ một nhóm dùng |
| **Giao dịch nghiệp vụ** | Thanh toán, đặt hàng, tạo hóa đơn, đối soát | Một giao dịch có thể sinh nhiều request; số 5xx không bằng số đơn hàng mất |
| **Tenant/đối tác/vùng** | Phân biệt ảnh hưởng tập trung vào nhóm đặc thù | 1 tenant không nhất thiết tương ứng 1 người dùng hay 1% doanh thu |
| **Khoảng thời gian bị tác động** | Đánh giá sự cố kéo dài, ngắt quãng, lan rộng | Trung bình ngày có thể che một đợt mất dịch vụ 10 phút |
| **Khối lượng dữ liệu sai/mất** | Đánh giá toàn vẹn, khả năng khôi phục và nghĩa vụ thông báo | Không dùng số người dùng nhỏ để tự hạ severity của mất dữ liệu vĩnh viễn |

**Mẫu số tốt** là tập người dùng hoặc thao tác *có khả năng sử dụng hành trình bị lỗi* trong khoảng đo. Với checkout, tỷ lệ thất bại nên tính trên các phiên/giao dịch checkout đủ điều kiện, không phải toàn bộ người truy cập trang chủ trong ngày.

Ví dụ trong cửa sổ 10 phút:

- Có **12.000 lượt thử thanh toán đủ điều kiện** và **1.800 lượt không hoàn tất do lỗi dịch vụ**.
- Tỷ lệ thất bại ở mức giao dịch là `1.800 / 12.000 × 100% = 15%`.
- Sau khi khử retry, phát hiện **1.150 người dùng duy nhất** bị ảnh hưởng; không được ghi “1.800 người dùng gặp lỗi”.
- Nếu mức lỗi bình thường của hành trình là 1%, cần ghi thêm mức tăng so với đường cơ sở, thay vì hiểu mọi thất bại đều do incident.

Công thức tham khảo:

```text
Tỷ lệ ảnh hưởng theo hành trình (%) =
  100 × số phiên/thao tác đủ điều kiện bị ảnh hưởng
      / tổng số phiên/thao tác đủ điều kiện trong cửa sổ đo

Tỷ lệ tăng thêm so với đường cơ sở (điểm phần trăm) =
  tỷ lệ lỗi quan sát - tỷ lệ lỗi nền tương ứng

Người dùng-phút bị ảnh hưởng (ước lượng) =
  tổng thời gian không thể thực hiện hành trình của từng người dùng
```

**Lưu ý:** “người dùng-phút” không đồng nghĩa “mỗi người dùng online đều chịu lỗi toàn bộ thời gian”. Khi thiếu dữ liệu phiên và thời điểm lỗi, ghi rõ phương pháp ước lượng; không tạo ra con số có vẻ chính xác từ telemetry không đủ.

### 2.2. Phân tổ để tránh che khuất một nhóm bị gián đoạn hoàn toàn

Nên quan sát tổng thể và các lát cắt có liên quan tới kiến trúc, hợp đồng hoặc trải nghiệm:

- **Vùng/availability zone/quốc gia:** một vùng lỗi 100% có thể chỉ chiếm 2% traffic toàn cục.
- **Thiết bị, trình duyệt, phiên bản ứng dụng:** ví dụ đăng nhập iOS thất bại dù Android vẫn khỏe.
- **Tenant/gói dịch vụ/nhóm đối tác:** một tenant quan trọng có thể bị ngừng toàn bộ dù hệ thống chung bình thường.
- **Hành trình nghiệp vụ:** API health và trang chủ ổn định trong khi đặt hàng không thể hoàn tất.
- **Đối tượng chịu nghĩa vụ đặc biệt:** người dùng có yêu cầu về dữ liệu, khả năng tiếp cận, an toàn hoặc cam kết hợp đồng cụ thể.

Khi một lát cắt chịu tác động lớn, cần ghi **cả phạm vi toàn cục lẫn phạm vi trong nhóm**:

> “1,8% phiên toàn cầu thất bại; riêng vùng APAC-2, 96% phiên thanh toán thất bại, ước tính 620 người dùng bị ảnh hưởng trong 10 phút.”

Chỉ ghi “1,8%” sẽ làm che mất một outage gần như toàn phần ở APAC-2. Ngược lại, chỉ ghi “96%” mà không nêu phạm vi lát cắt cũng làm người nhận hiểu sai rằng toàn bộ khách hàng đã mất dịch vụ.

### 2.3. Tính đến thời lượng và xu hướng

Một trục trặc 90 giây, một lỗi lặp lại 2 phút mỗi giờ và một outage liên tục 40 phút có hậu quả khác nhau. Chính sách nên định nghĩa:

- **Cửa sổ đo:** ví dụ 5 hoặc 10 phút cho các chỉ số near-real-time, đồng thời lưu thời gian bắt đầu thực tế và thời gian hồi phục.
- **Điều kiện kéo dài:** ví dụ ngưỡng vượt liên tục hay vượt nhiều cửa sổ; tránh đặt điều kiện khiến mất dữ liệu trong 1 phút bị bỏ qua.
- **Xu hướng:** phần trăm bị ảnh hưởng đang tăng/giảm, traffic chuyển vùng có làm tải dịch vụ còn lại vượt ngưỡng không?
- **Tác động tích lũy:** backlog, giao dịch chưa xử lý, giao dịch trùng và dữ liệu không nhất quán còn tồn tại sau khi hệ thống ngừng phát lỗi mới.

Để tránh nhầm lẫn, lưu tách biệt *tác động đã quan sát* và *nguy cơ được dự báo*. Một bản canary mới lỗi 1% chưa mặc nhiên là outage 100%; nhưng nguy cơ hệ thống sắp tăng traffic cần kích hoạt biện pháp phòng ngừa và lịch đánh giá lại rất gần.

## 3. Xác định hậu quả thực tế với người dùng

Không phải mọi lỗi có cùng mức hậu quả. Nhóm xây tiêu chí nên phân loại theo **mức hư hại của hành trình** trước khi thiết lập ngưỡng phần trăm.

| Nhóm hậu quả | Minh chứng từ trải nghiệm người dùng | Câu hỏi để quyết định severity |
|---|---|---|
| **Mất khả dụng** | Không đăng nhập được, không đặt hàng được, API nghiệp vụ từ chối xử lý | Hành trình có thiết yếu không? Bao nhiêu người không có đường thay thế? |
| **Suy giảm hiệu năng** | Trang tải quá lâu, timeout, người dùng bỏ dở hoặc phải thử lại | Suy giảm có khiến nhiệm vụ thực tế không thể hoàn thành không, hay chỉ chậm nhẹ? |
| **Kết quả nghiệp vụ sai** | Giá/thuế sai, tính tồn kho sai, thanh toán trùng, kết quả đối soát sai | Hậu quả tài chính, độ tin cậy và khả năng đảo ngược là gì? |
| **Mất/ghi đè dữ liệu** | Bản ghi bị mất, thay đổi ngoài ý muốn, dữ liệu không thể khôi phục | Dữ liệu có bản sao tốt không? Có nguy cơ tiếp tục ghi sai không? |
| **Lộ thông tin/an toàn** | Truy cập chéo tenant, lộ dữ liệu nhạy cảm, chức năng an toàn bị vô hiệu | Có cần kích hoạt quy trình ứng phó bảo mật hoặc an toàn chuyên biệt không? |
| **Gián đoạn chức năng phụ** | Lỗi hiển thị không ảnh hưởng dữ liệu, chậm gợi ý, tiện ích không cốt lõi | Có workaround không và chi phí sử dụng workaround là bao nhiêu? |

### 3.1. Xếp tầm quan trọng của hành trình

Trước khi có sự cố, chủ dịch vụ và chủ nghiệp vụ cần lập **bản đồ hành trình người dùng**: bước nào là cốt lõi, điểm nào tạo tiền hoặc ảnh hưởng cam kết, dịch vụ phụ thuộc nằm ở đâu và tiêu chí khôi phục là gì.

Ví dụ với một nền tảng thương mại điện tử:

| Hành trình | Vai trò với người dùng | Chỉ số kiểm chứng tác động |
|---|---|---|
| Đăng nhập | Điều kiện vào tài khoản và truy cập đơn hàng | Tỷ lệ đăng nhập thành công, số phiên chặn ở bước xác thực |
| Thanh toán | Chuyển đổi đơn và ghi nhận tiền | Tỷ lệ thanh toán thành công, đơn thất bại, trùng thanh toán |
| Xem trạng thái đơn | Theo dõi hàng và hỗ trợ sau bán | Tỷ lệ truy vấn thành công, độ trễ trạng thái, sai thông tin |
| Xem gợi ý sản phẩm | Hỗ trợ khám phá, có thể tiếp tục mua không cần gợi ý | Tỷ lệ gợi ý lỗi, khả năng duyệt và thanh toán còn nguyên |

Cùng 10% request lỗi, thanh toán có thể cần severity cao hơn gợi ý sản phẩm. Nhưng không mặc định mọi lỗi đăng nhập đều cao hơn lỗi gợi ý: nếu lỗi gợi ý làm ứng dụng crash và chặn toàn bộ mua hàng, tác động thực phải được đánh giá theo **hành trình cuối cùng bị ảnh hưởng**.

### 3.2. Khả năng thay thế và tính đảo ngược

Workaround **chỉ giảm hậu quả khi người dùng thực sự có thể sử dụng nó**. Ví dụ, chuyển sang cổng thanh toán dự phòng là hữu ích nếu giao dịch bảo toàn trạng thái, không tạo trùng tiền và khách hàng có thể chọn kênh đó. Một hướng dẫn “hãy làm thủ công” chưa được thử nghiệm không phải bằng chứng giảm severity.

Với dữ liệu, cần tách:

- **Có thể khôi phục đã được kiểm chứng:** snapshot đúng thời điểm, bản sao đáng tin và kế hoạch phục hồi đã thử.
- **Có thể khôi phục nhưng chưa xác nhận:** chưa biết độ đầy đủ, tính nhất quán hoặc thời gian cần thiết.
- **Không thể khôi phục hoặc có nguy cơ tiếp tục hủy dữ liệu:** hậu quả có thể cao bất kể tỷ lệ người dùng.

Lộ dữ liệu và rủi ro an toàn cũng không thể được chấm điểm chỉ bằng số yêu cầu lỗi. Chúng cần ngưỡng kích hoạt/quy trình escalation chuyên biệt, phối hợp người có trách nhiệm về an ninh, pháp lý hoặc an toàn.

## 4. Thiết kế thang severity có tiêu chí rõ ràng

### 4.1. Bắt đầu bằng định nghĩa tác động, sau đó mới thêm con số

Đội ngũ nên thống nhất định nghĩa cấp độ theo câu hỏi: “Tình trạng nào khiến người dùng hoặc dữ liệu thực sự chịu hại ở mức này?”. Ví dụ:

| Cấp minh họa | Tác động điển hình | Quyết định vận hành thường liên quan |
|---|---|---|
| **SEV1 — Tối nghiêm trọng** | Ngừng hành trình cốt lõi trên diện rất rộng; hoặc tổn hại dữ liệu/an toàn đặc biệt nghiêm trọng dù số người ảnh hưởng nhỏ | IC điều phối khẩn, huy động vai trò liên quan, truyền thông theo ngưỡng tổ chức |
| **SEV2 — Nghiêm trọng** | Gián đoạn đáng kể một chức năng trọng yếu, một vùng/nhóm khách hàng quan trọng hoặc sai lệch dữ liệu có thể khắc phục nhưng hậu quả lớn | Incident Command, phối hợp nhiều nhóm và xác minh biện pháp giảm thiểu |
| **SEV3 — Trung bình** | Tác động hẹp hoặc suy giảm có giới hạn, có workaround an toàn và đã kiểm chứng | Người trực xử lý theo kênh incident phù hợp, quan sát nguy cơ lan rộng |
| **SEV4 — Thấp** | Suy giảm nhỏ hoặc lỗi phụ, không có ảnh hưởng đáng kể tới hành trình sản xuất/dữ liệu | Ghi nhận, giám sát, sửa theo quy trình tương ứng |

Thang trên là **mô tả mức tác động**, không phải cam kết “SEV2 được xử lý trong X phút”. Thời hạn khai báo, mời IC, cập nhật stakeholder và khôi phục cần được xác lập riêng trong quy trình sự cố.

### 4.2. Dùng ma trận phạm vi × hậu quả để tạo trường hợp neo

Ma trận sau minh họa cách bắt đầu xây dựng chính sách cho một dịch vụ có lưu lượng đủ lớn. Trước khi dùng thực tế, phải xác định mẫu số và thời gian quan sát, kiểm chứng trên dữ liệu lịch sử và bổ sung ngoại lệ theo hợp đồng, vùng, tenant hoặc dữ liệu.

**Phạm vi minh họa:** rất hẹp = dưới 0,5%; hẹp = từ 0,5% đến dưới 5%; đáng kể = từ 5% đến dưới 25%; rộng = từ 25% trở lên của **tập đủ điều kiện cho hành trình** trong một cửa sổ đủ tin cậy.

| Hậu quả đối với người dùng | Rất hẹp | Hẹp | Đáng kể | Rộng |
|---|---|---|---|---|
| **Nhẹ:** bất tiện nhỏ, không cản tác vụ | SEV4 | SEV4 | SEV3 | SEV3 |
| **Trung bình:** chậm rõ rệt hoặc có workaround an toàn | SEV4 | SEV3 | SEV2 | SEV2 |
| **Cao:** không hoàn tất hành trình trọng yếu, không có workaround | SEV3* | SEV2* | SEV2 | SEV1 |
| **Đặc biệt nghiêm trọng:** có khả năng mất dữ liệu không phục hồi, lộ dữ liệu nhạy cảm hoặc nguy cơ an toàn | **Escalate ngay** | **Escalate ngay** | **Escalate ngay** | **Escalate ngay** |

Dấu `*` nhắc kiểm tra toàn bộ lát cắt: một nhóm 0,3% của toàn hệ thống có thể là 100% người dùng của một vùng hoặc tenant cần phục vụ liên tục. Với hàng “đặc biệt nghiêm trọng”, **không chờ thỏa mãn ngưỡng tỷ lệ**; kích hoạt quy trình chuyên biệt, đặt severity tạm thời theo chính sách, xác minh với vai trò được ủy quyền. “Escalate ngay” không tự động tương đương SEV1 tại mọi tổ chức.

Ma trận này chỉ cho **mức tham khảo ban đầu**. Khi đưa vào runbook, mỗi ô cần điều kiện về thời lượng, bằng chứng tối thiểu và các ngoại lệ được duyệt. Không áp dụng như phép tính “số người × hệ số quan trọng” rồi làm tròn, vì cách đó có thể làm thấp mức tổn hại không thể đảo ngược.

### 4.3. Chuyển ma trận thành các điều kiện có thể quan sát

Một cách cụ thể hóa, chỉ dùng cho **hành trình thanh toán** giả định có baseline thất bại thấp và ít nhất 100 lượt thử đủ điều kiện mỗi cửa sổ:

| Điều kiện minh họa trong cửa sổ 10 phút | Gợi ý phân cấp ban đầu | Bằng chứng/ngoại lệ cần xét |
|---|---|---|
| Từ 25% trở lên lượt thanh toán không hoàn tất do lỗi dịch vụ | SEV1 | Xác nhận lỗi phát sinh từ hệ thống, phân tổ vùng/kênh và kiểm tra giao dịch tiền |
| Từ 5% đến dưới 25% lượt thanh toán không hoàn tất | SEV2 | Kiểm tra tenant/vùng bị ảnh hưởng 100%, khả năng chuyển kênh và thời hạn nghiệp vụ |
| Từ 0,5% đến dưới 5% lượt thanh toán không hoàn tất | SEV3 | Kiểm tra nhóm người dùng cụ thể và xu hướng tăng |
| Dưới 0,5% và chưa có hậu quả trọng yếu | SEV4 hoặc chưa đủ điều kiện khai báo incident | So với mức lỗi nền và yêu cầu của dịch vụ; không che các trường hợp dữ liệu sai |

**Các giới hạn bắt buộc của ví dụ:** ngưỡng chỉ minh họa, không có giá trị ngoài dịch vụ giả định; tỷ lệ phải được **so với baseline** và có kiểm định đủ dữ liệu; incident ngắn dưới 10 phút vẫn có thể cần severity cao nếu gây hại lớn; nếu ít hơn 100 lượt hoặc telemetry mất, dùng số tuyệt đối, phản ánh người dùng và phán đoán có trách nhiệm thay vì mặc định SEV4. Trường hợp sai tiền hoặc mất dữ liệu không được đưa vào nhánh chỉ xét tỷ lệ thanh toán thất bại.

Với dịch vụ y tế, an toàn, dữ liệu hoặc nghiệp vụ có hợp đồng đặc biệt, thang điểm sẽ khác. Bảng chỉ cho thấy **cách chuyển một khái niệm trừu tượng thành điều kiện đo**, không khuyến nghị sao chép con số.

### 4.4. Quy tắc để tránh xung đột giữa nhiều tiêu chí

Một incident có thể thỏa mãn nhiều dòng tiêu chí. Runbook nên quy định rõ:

1. **Chọn mức nghiêm trọng cao nhất mà bằng chứng hỗ trợ** trong các tiêu chí tác động đang áp dụng, bao gồm phạm vi toàn cầu, vùng, tenant và hậu quả dữ liệu.
2. **Không lấy trung bình severity** của các dịch vụ hoặc người dùng bị ảnh hưởng. Một tuyến dữ liệu nghiêm trọng không bị “pha loãng” bởi nhiều tuyến không lỗi.
3. **Cho phép nâng mức có giải trình** nếu có hậu quả đặc biệt, thiếu telemetry trong tình huống rủi ro cao hoặc nghĩa vụ chuyên biệt; ghi người phê duyệt và căn cứ.
4. **Không hạ mức chỉ vì rollout/rollback đã được bắt đầu**. Phải kiểm chứng tác động thực tế đã giảm và tiêu chí hồi phục đạt.
5. **Duy trì mức đỉnh lịch sử** ngay cả khi severity hiện tại được đánh giá lại. Một số tổ chức giữ nhãn incident cố định cho đến khi đóng; dùng đúng chính sách tổ chức và lưu timeline đánh giá.

## 5. Quy trình xây dựng bộ tiêu chí cho một dịch vụ

### Bước 1 — Lập bản đồ hành trình và phụ thuộc

Cùng chủ sản phẩm, chủ hệ thống và người trực, liệt kê hành trình chính; xác định “thành công” có nghĩa gì từ góc nhìn người dùng. Vẽ luồng từ giao diện đến API, hàng đợi, cơ sở dữ liệu và bên thứ ba. Chỉ số backend phải ánh xạ được sang kết quả ở từng bước.

**Đầu ra:** bảng hành trình, tập người dùng đủ điều kiện, điểm đo SLI, người chịu trách nhiệm dữ liệu và đường truyền tác động giữa dịch vụ.

### Bước 2 — Thu thập đường cơ sở và lịch sử sự cố

Phân tích tỷ lệ thành công, độ trễ, retry, thời gian giao dịch và mức lỗi nền theo khung giờ/vùng/kênh. Với service theo mùa hoặc đỉnh tải, đường cơ sở phải tương ứng điều kiện quan sát. Xem các incident trước đây để tìm tình huống severity cũ bị đánh giá cao/thấp và lý do.

**Đầu ra:** bộ chỉ số đáng tin, phương án ước lượng khi telemetry thiếu và các trường hợp neo đã có bằng chứng.

### Bước 3 — Định nghĩa các mức hậu quả

Với mỗi hành trình, mô tả thế nào là “chậm nhưng dùng được”, “không hoàn tất”, “kết quả sai nhưng sửa được”, “mất dữ liệu” và “có nghĩa vụ thông báo”. Người phụ trách nghiệp vụ cần xác nhận giá trị và cam kết của từng hậu quả.

**Đầu ra:** định nghĩa mức nhẹ/trung bình/cao/đặc biệt nghiêm trọng, ví dụ đo được và các trường hợp đặc biệt cần xử lý riêng.

### Bước 4 — Chọn ngưỡng phạm vi, thời lượng và điều kiện tối thiểu

Đặt ngưỡng theo hành trình và tập đủ điều kiện; mô tả cửa sổ đo, số mẫu tối thiểu, cách khử retry, cách đối chiếu baseline và cách đánh giá theo lát cắt. Giải thích rõ khi nào thông số không đủ dữ liệu phải chuyển sang triage thủ công.

**Đầu ra:** bảng SEV theo từng hành trình với ít nhất một ví dụ ở ranh giới hai mức, cùng quy tắc ngoại lệ.

### Bước 5 — Gắn tiêu chí vào quy trình Incident Command

Chỉ định người có thể khai báo incident và severity sơ bộ; thời điểm IC xác nhận, vai trò người cung cấp thông tin khách hàng, bảo mật và nghiệp vụ; nhịp đánh giá lại; trường bắt buộc trong bản ghi sự cố; và đối tượng cần truyền thông theo chính sách.

**Đầu ra:** runbook có decision tree, thẩm quyền quyết định, cách nâng/hạ mức và liên kết tới quy trình truyền thông.

### Bước 6 — Diễn tập và hiệu chỉnh

Áp tiêu chí lên những sự cố lịch sử (retrospective) và kịch bản giả lập (tabletop): so sánh kết quả giữa hai người trực độc lập; kiểm tra tình huống hiếm, dữ liệu thiếu, vùng nhỏ nhưng outage toàn phần, mất dữ liệu ít người dùng, hoặc nhiều sự cố đồng thời. Ghi các chỗ mơ hồ và sửa tiêu chí.

**Đầu ra:** bộ quy tắc có phiên bản, chủ sở hữu và lịch xem xét định kỳ, thay vì một bảng được viết một lần rồi bỏ quên.

### Sơ đồ ra quyết định trong lần triage đầu

```mermaid
flowchart TD
    A["Nhận tín hiệu và xác nhận hành trình có khả năng bị lỗi"] --> B["Xác định mẫu số, lát cắt và hậu quả người dùng"]
    B --> C{"Dấu hiệu mất dữ liệu, lộ dữ liệu hoặc nguy cơ an toàn?"}
    C -->|"Có hoặc đáng ngờ"| D["Escalate theo quy trình chuyên biệt; gán severity tạm thời"]
    C -->|"Không ghi nhận"| E["Đối chiếu phạm vi × hậu quả × thời lượng"]
    E --> F{"Bằng chứng đủ tin cậy?"}
    F -->|"Không"| G["Ghi mức tạm thời; bổ sung đo đạc, owner và hạn xét lại"]
    F -->|"Có"| H["Chọn mức SEV cao nhất được hỗ trợ"]
    D --> I["IC xác nhận, phân công và truyền thông"]
    G --> I
    H --> I
    I --> J["Giảm thiểu, xác minh tác động và đánh giá lại"]
    J --> B
```

Mục đích của sơ đồ là **rút ngắn thời gian quyết định có căn cứ**, không bắt đội trực chờ đầy đủ dữ liệu khi đang có nguy cơ thiệt hại nghiêm trọng.

## 6. Áp dụng vào các tình huống để kiểm tra độ bền của tiêu chí

### Tình huống A — Tỷ lệ lỗi toàn cầu thấp, nhưng một vùng không thể mua hàng

Một vùng chỉ chiếm 2% tổng checkout của hệ thống. Trong 15 phút, **97% phiên checkout đủ điều kiện của vùng đó thất bại**, trong khi các vùng khác ổn định.

- **Bằng chứng về phạm vi:** toàn cục gần 2% lượt checkout bị lỗi; riêng vùng bị tác động là 97%. Cần kiểm chứng mẫu số, số người duy nhất, tính trọng yếu của vùng và phương án chuyển vùng.
- **Hậu quả:** khách hàng trong vùng hầu như không thể hoàn thành hành trình thanh toán, chưa có workaround an toàn.
- **Phân cấp minh họa:** **SEV2**, hoặc cao hơn nếu chính sách quy định outage toàn vùng/nhóm khách hàng quan trọng phải ở cấp cao nhất; tuyệt đối không tự chọn SEV3 chỉ vì tỷ lệ lỗi toàn cầu nhỏ.
- **Điều cần xác nhận:** chuyển lưu lượng có thành công không, người dùng vùng đó đã thực hiện giao dịch lại được chưa, có đơn trùng hay backlog không.

### Tình huống B — Giao dịch thất bại trên diện rộng

Trong 10 phút, 3.200 trên 10.000 phiên checkout đủ điều kiện không hoàn tất do phiên bản triển khai mới. Tỷ lệ lỗi nền trước sự cố khoảng 1%.

- **Phạm vi:** 32% phiên checkout lỗi, cao hơn đáng kể baseline.
- **Hậu quả:** hành trình tạo doanh thu cốt lõi bị gián đoạn, không có phương án thay thế đã xác minh.
- **Phân cấp minh họa:** **SEV1** theo các ngưỡng thanh toán ví dụ ở mục 4.3.
- **Hành động:** IC huy động đội triển khai rollback an toàn, giao người kiểm tra thông số thanh toán, bảo đảm không xảy ra hoàn/thu tiền trùng, cập nhật stakeholder.
- **Tiêu chí phục hồi:** tỷ lệ hoàn tất checkout và dữ liệu giao dịch về trạng thái kỳ vọng, khối lượng pending được xử lý an toàn.

### Tình huống C — Ít người dùng, hậu quả về dữ liệu rất lớn

Một job ghi sai trạng thái hóa đơn của 12 tài khoản; hiện chưa xác minh có thể khôi phục đầy đủ từ bản sao hay không. Job tiếp theo dự kiến chạy sau vài phút.

- **Phạm vi:** mới xác minh 12 tài khoản; dữ liệu có thể còn thiếu, không xem con số này là tổng cuối.
- **Hậu quả:** nguy cơ sai lệch dữ liệu tài chính và mất khả năng đối soát; có thể không đảo ngược.
- **Phân cấp minh họa:** kích hoạt **escalation khẩn theo nhánh dữ liệu** và gán mức SEV thận trọng theo chính sách (có thể SEV1/SEV2), ngay cả khi tỷ lệ khách hàng rất nhỏ.
- **Hành động:** tạm dừng job theo quy trình an toàn, lưu bằng chứng, xác minh khả năng restore và phạm vi hóa đơn trước khi công bố thiệt hại đã khép lại.

### Tình huống D — API thành công nhưng người dùng thực tế không hoàn tất

Trên dashboard, lỗi HTTP 5xx vẫn thấp. Tuy nhiên p95 trang checkout tăng từ khoảng 600 ms lên 12 giây; tỷ lệ bỏ dở checkout tăng từ 3% lên 21% trên 6.000 phiên đo được, liên tục 20 phút.

- **Phạm vi:** cần kiểm chứng số phiên bị suy giảm và các lát cắt, thay vì chỉ nhìn HTTP 200.
- **Hậu quả:** checkout về mặt kỹ thuật có trả kết quả, nhưng nhiều người dùng bỏ dở trước khi thanh toán.
- **Phân cấp minh họa:** có thể đạt **SEV2** nếu bằng chứng cho thấy phần lớn tác động thuộc hành trình quan trọng và vượt ngưỡng đã phê duyệt.
- **Điều cần xác nhận:** tương quan giữa độ trễ và abandonment, nguyên nhân ngoài hệ thống, khả năng người dùng retry thành công và độ trễ sau mitigation.

### Tình huống E — Outage ngắn nhưng cần lưu lịch sử

Một đợt lỗi trong 90 giây làm 70% lượt đăng nhập thất bại. Hệ thống tự phục hồi trước khi nhóm trực nhận đủ dữ liệu.

- **Phạm vi:** 70% lượt đăng nhập trong khoảng 90 giây; tính thêm số người duy nhất và xem có tác vụ bị bỏ lỡ không.
- **Hậu quả:** không thể đăng nhập trong cửa sổ ngắn; ảnh hưởng cao tại thời điểm diễn ra nhưng thời lượng hạn chế.
- **Phân cấp:** không tự kết luận SEV4 vì lỗi đã hết; áp tiêu chí riêng cho sự cố ngắn, ghi **severity đỉnh**, mức độ chắc chắn và quyết định IC. Có thể khác nhau giữa hệ thống giao dịch thời gian thực và hệ thống dùng không liên tục.
- **Điều cần xác nhận:** lỗi có tái diễn, nguồn gốc tự phục hồi và số phiên phải thao tác lại.

### Tình huống F — Một tenant quan trọng bị ngừng toàn bộ

Hệ thống phục vụ 900 tenant. Chỉ một tenant có 40 người dùng hoạt động bị mất quyền truy cập trong 30 phút; tuy nhiên đây là dịch vụ báo cáo liên quan thời hạn nộp hồ sơ và tenant đó **không có kênh thay thế**.

- **Phạm vi:** 1/900 tenant toàn hệ thống, nhưng **100% người dùng đủ điều kiện của tenant đó** không thực hiện được hành trình.
- **Hậu quả:** rủi ro bỏ lỡ nghĩa vụ đã cam kết, cần người phụ trách nghiệp vụ xác nhận mức thiệt hại và hạn chót.
- **Phân cấp minh họa:** **SEV2** nếu chính sách có ngưỡng riêng cho outage toàn phần của tenant có cam kết trọng yếu; các tổ chức khác có thể có kết quả khác.
- **Điều cần xác nhận:** hệ thống đã trả quyền truy cập đúng tenant, dữ liệu báo cáo đầy đủ, thời hạn có được đáp ứng hay cần thông báo.

Sáu tình huống cho thấy **phạm vi thấp không đồng nghĩa hậu quả thấp**, và **severity không nhất thiết tăng tuyến tính với số request lỗi**. Bộ tiêu chí tốt phải mô tả được cả các ngoại lệ có căn cứ.

## 7. Mẫu runbook và bản ghi phân cấp

### 7.1. Cấu trúc quy tắc tham khảo

Ví dụ dưới đây là **mô tả chính sách để thảo luận**, chưa phải cấu hình tự động hoặc ngưỡng có hiệu lực sản xuất:

```yaml
policy_name: checkout-impact-severity-example
scope:
  journey: checkout
  unit: eligible_checkout_attempt
  window_minutes: 10
  slices: [region, platform, tenant]
  minimum_sample_for_rate: 100
baseline:
  compare_to_same_journey_and_equivalent_traffic: true
automatic_suggestion:
  - severity: SEV1
    condition: "failure_rate >= 25%, sustained 10m"
  - severity: SEV2
    condition: "5% <= failure_rate < 25%, sustained 10m"
  - severity: SEV3
    condition: "0.5% <= failure_rate < 5%, sustained 10m"
  - severity: SEV4
    condition: "failure_rate < 0.5%; no material user harm"
overrides:
  - "Suspected irreversible data harm: immediate specialist escalation"
  - "Suspected sensitive exposure or safety risk: specialist escalation"
  - "Full outage of critical region/tenant: examine sliced impact"
  - "Insufficient telemetry: manual provisional classification"
approval:
  severity_owner: "Incident Commander or authorized incident lead"
  record_evidence_and_next_review: true
```

Thứ tự rule có ý nghĩa: khi có nhiều tiêu chí thỏa, ưu tiên đánh giá mức tác động nghiêm trọng nhất. Những chuỗi `condition` phải được **triển khai thành truy vấn kiểm chứng được** theo công cụ của dịch vụ; không chạy YAML minh họa như một engine phân cấp. Các quy tắc nâng mức về dữ liệu, bảo mật và nhóm đặc biệt cần phê duyệt riêng trước khi tự động hóa.

### 7.2. Bản ghi trong lúc ứng cứu

Ví dụ một bản cập nhật nội bộ:

> **Incident:** INC-2026-EXAMPLE — lỗi checkout vùng APAC-2
>
> - **Thời điểm cập nhật:** 09:15 ICT (UTC+07:00)
> - **Trạng thái:** Đang giảm thiểu
> - **Severity hiện tại:** SEV2 (tạm thời, IC đã xác nhận)
> - **Severity cao nhất đã ghi nhận:** SEV2
> - **Phạm vi:** 97% phiên checkout lỗi trong APAC-2 trong 15 phút; khoảng 2% trên toàn hệ thống
> - **Hậu quả:** Người dùng vùng này không thể hoàn tất thanh toán; chưa có workaround xác minh
> - **Bằng chứng:** SLI checkout 10 phút, nhật ký giao dịch và phản ánh hỗ trợ
> - **Chưa chắc chắn:** Số người duy nhất, các retry tạo giao dịch trùng và độ đầy đủ của telemetry mobile
> - **Hành động/owner:** Đội on-call chuyển vùng theo runbook; IC điều phối; chủ thanh toán xác nhận giao dịch an toàn
> - **Điều kiện xét lại:** Ảnh hưởng lan sang vùng khác, dữ liệu sai, hoặc khả năng hoàn tất checkout trở về mức nền
> - **Cập nhật tiếp theo:** Sau xác nhận hiệu quả chuyển vùng theo nhịp truyền thông quy định

Nên lưu **thời điểm phát hiện, thời điểm bắt đầu thực tế, tập người dùng bị tác động, severity hiện tại, severity đỉnh, bản chất hậu quả, chứng cứ, mức tin cậy, người ra quyết định và mốc xét lại**. Không xóa lần phân cấp cũ; timeline giúp postmortem giải thích vì sao từng quyết định hợp lý với thông tin lúc đó.

### 7.3. Phân loại tạm thời khi thông tin chưa đầy đủ

Trong vài phút đầu, nhóm trực có thể mới biết cảnh báo ở một service downstream hoặc phản ánh từ một nhóm người dùng. Không được suy “chưa có số liệu = SEV4”. Hãy:

1. Ghi **điều chắc chắn**: “Thanh toán lỗi ở APAC-2, thấy từ dashboard đối tác; tỷ lệ tổng thể chưa có”.
2. Ghi **điều chưa biết**: mẫu số, số người ảnh hưởng, trạng thái lưu giao dịch, khả năng lan rộng.
3. Gán **severity tạm thời** theo dấu hiệu hại lớn nhất đang có bằng chứng hợp lý và quy tắc thận trọng của tổ chức; phân biệt với nguy cơ dự báo.
4. Đặt **priority hành động** cho phép giảm thiệt hại ngay, chỉ định người bổ sung dữ liệu và giờ đánh giá lại.
5. Nếu xác nhận có hậu quả đặc biệt, kích hoạt **escalation** dù chưa có tỷ lệ người dùng toàn cục.

Bằng cách này, mức SEV không trở thành mục tiêu tranh cãi làm đình trệ mitigation, đồng thời việc phân cấp vẫn có căn cứ và người chịu trách nhiệm.

## 8. Kiểm thử tiêu chí bằng dữ liệu, diễn tập và postmortem

Bộ tiêu chí cần được kiểm tra ở cả **độ nhất quán giữa người đánh giá** và **mức độ phản ánh đúng thiệt hại**.

| Phép thử | Câu hỏi cần trả lời | Cách quan sát |
|---|---|---|
| **Độ nhất quán** | Hai on-call với cùng bằng chứng có chọn SEV tương tự? | Cho phân loại độc lập một tập sự cố ẩn nhãn, so sánh chênh lệch |
| **Độ nhạy** | Những sự cố tổn hại lớn có được nâng mức đúng lúc? | Chạy lại trường hợp dữ liệu sai, vùng lỗi 100%, thời hạn nghiệp vụ |
| **Độ đặc hiệu** | Có quá nhiều lỗi nhỏ bị đẩy thành SEV1/SEV2? | Xem số lần khai báo và nguyên nhân đánh giá cao hơn tác động thực |
| **Khả năng dùng khi thiếu dữ liệu** | Triage có được kết luận tạm thời kèm hạn xét lại? | Diễn tập sự cố mất telemetry hoặc lỗi giữa các hệ thống |
| **Phản ánh trải nghiệm thật** | Lỗi HTTP thấp có đang che checkout chậm và bỏ dở? | Ghép chỉ số kỹ thuật với conversion, số người dùng và hỗ trợ |
| **Khả năng cập nhật** | Khi sự cố lan rộng, nhóm có nâng mức và thông báo kịp? | Diễn tập canary lan sang production và khả năng rollback |
| **Minh bạch hậu kiểm** | Có giữ severity đỉnh và lý do nâng/hạ qua timeline? | Kiểm tra bản ghi incident và postmortem không đổ lỗi |

Sau sự cố, có thể đặt câu hỏi: “Tại sao bảng tiêu chí lúc đó cho ra SEV3 trong khi tenant bị outage toàn phần?”, “Thiếu chỉ số phân tổ nào khiến nhóm chậm nhận ra hậu quả?”, “Ngưỡng nào khiến cảnh báo SEV1 bị nhiễu?”. Ghi thành **cải tiến runbook và telemetry có owner, hạn hoàn tất, điều kiện nghiệm thu**. Mục tiêu là cải thiện hệ thống ra quyết định, không quy lỗi cho cá nhân dựa trên thông tin chỉ biết sau khi sự cố đã kết thúc.

Khi thay ngưỡng, nên quản lý phiên bản bộ tiêu chí và ghi thời điểm áp dụng. Một incident lịch sử đã phân cấp theo phiên bản cũ cần được lưu đúng bản ghi thời điểm đó; phân tích xu hướng có thể bổ sung cột “severity quy đổi theo quy tắc mới” nếu thực sự cần, nhưng không âm thầm thay dữ liệu gốc.

## 9. Checklist phê duyệt trước khi dùng tiêu chí trong production

- [ ] Mỗi **hành trình người dùng quan trọng** đã có định nghĩa thành công/thất bại, chủ sở hữu và nguồn SLI đáng tin.
- [ ] **Tập đủ điều kiện**, đơn vị đo, phương pháp khử retry, baseline, cửa sổ thời gian và điều kiện thiếu mẫu đã được ghi rõ.
- [ ] Có phân tổ theo **vùng, kênh, tenant hoặc nhóm** để không che outage tập trung.
- [ ] Hậu quả được phân loại theo **mất khả dụng, hiệu năng, kết quả sai, dữ liệu, bảo mật/an toàn và khả năng khắc phục**.
- [ ] Các ngưỡng SEV có **ví dụ ranh giới**, phương pháp giải quyết xung đột và trường hợp phải escalation ngay.
- [ ] Có người được ủy quyền **xác nhận hoặc thay đổi severity**, ghi lý do và mốc cập nhật, cùng cơ chế lưu severity đỉnh.
- [ ] Runbook nối phân cấp với **Incident Command, truyền thông, giảm thiểu và điều kiện xác nhận khôi phục**.
- [ ] Tiêu chí đã được kiểm chứng bằng sự cố lịch sử và **diễn tập phản ví dụ**; có owner cho lần xem xét tiếp theo.

**Ghi nhớ:** Để xây dựng tiêu chí phân cấp đáng tin cậy, hãy bắt đầu từ tác vụ mà người dùng muốn hoàn thành, xác định **phạm vi đúng mẫu số**, đánh giá **hậu quả thực tế và tính đảo ngược**, rồi đặt ngưỡng có thể đo và có cơ chế ngoại lệ rõ ràng. Cấu trúc này giúp Incident Commander phân cấp nhất quán, ứng phó kịp thời và truyền thông trung thực trong toàn bộ vòng đời sự cố.
