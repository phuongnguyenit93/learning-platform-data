# Thiết kế feature flag, rollout từng phần và tiêu chí mở rộng

> **Trọng tâm bài học:** Thiết kế feature flag như một hợp đồng ra mắt có đối tượng, bằng chứng mở rộng và người chịu trách nhiệm rõ ràng. **Nguyên tắc cốt lõi:** Chỉ tăng phạm vi khi cổng đo lường, an toàn, giá trị và sẵn sàng của vòng hiện tại đều đạt; tắt flag không tự hoàn tác công việc hay dữ liệu đã phát sinh.

## Mục tiêu học tập

- Phân biệt triển khai mã, phát hành, rollout từng phần và thử nghiệm A/B.
- Thiết kế hợp đồng flag với điều kiện đủ chuẩn, khóa phân nhóm ổn định, dự phòng và quy tắc ưu tiên an toàn.
- Tính tỷ lệ hoàn tất, tỷ lệ lỗi và chênh lệch theo điểm phần trăm từ dữ liệu có mẫu số rõ ràng.
- Lập quyết định mở rộng, giữ nguyên hoặc quay lui dựa trên bốn cổng và giới hạn của bằng chứng.
- Xây dựng runbook cho yêu cầu đang dở, độ trễ cấu hình và điều kiện dọn flag sau ra mắt.

Ra mắt không nhất thiết là một công tắc bật cho tất cả người dùng. Một nhóm có thể đưa mã mới vào môi trường sản xuất nhưng chỉ cho một nhóm tài khoản trải nghiệm, quan sát kết quả rồi quyết định tiếp tục, giữ nguyên hoặc tắt đi. Cách làm này giúp kiểm chứng giả thuyết với phạm vi ảnh hưởng có kiểm soát, thay vì đặt toàn bộ sản phẩm vào một lần phát hành.

Trong quản lý sản phẩm, câu hỏi chính không phải là “hệ thống có chia được 10% lưu lượng không?”, mà là:

- Ai cần nhận giá trị trước, và ai chưa nên nhận thay đổi?
- Một kết quả xấu sẽ ảnh hưởng đến bao nhiêu người, giao dịch và công việc đang làm?
- Bằng chứng nào cho phép mở rộng, và bằng chứng nào bắt buộc dừng?
- Nếu tắt tính năng, trạng thái và dữ liệu của người dùng sẽ ra sao?

Bài học hướng dẫn thiết kế một cơ chế ra mắt có thể vận hành được: hợp đồng feature flag, quy tắc phân nhóm, kế hoạch rollout, hệ đo lường, cổng quyết định và phương án quay lui.

## 1. Tách triển khai, phát hành và thử nghiệm

**Triển khai mã — deployment** là đưa phiên bản phần mềm vào một môi trường. **Phát hành — release** là cho một đối tượng sử dụng hành vi mới. **Rollout từng phần** là tăng dần phạm vi phát hành theo nhóm, điều kiện hoặc tỷ lệ đã định. Ba việc này có thể diễn ra vào những thời điểm khác nhau.

**Feature flag** là cơ chế chọn một nhánh hành vi mà không nhất thiết phải triển khai lại mã mỗi lần thay đổi đối tượng nhận tính năng. Tùy thiết kế, flag có thể quyết định việc hiển thị giao diện, sử dụng quy trình mới hoặc chọn một phương án xử lý ở phía máy chủ.

Ví dụ: phiên bản mới đã chứa màn hình duyệt chi phí, nhưng flag `expense_approval_v2` chỉ bật cho các tổ chức thử nghiệm. Những tổ chức khác vẫn dùng luồng hiện tại.

Cần phân biệt các mục đích sau:

| Loại điều khiển | Câu hỏi phục vụ | Khi nào kết thúc hoặc xem xét lại? |
|---|---|---|
| Release flag tạm thời | Ai nhận tính năng mới trong quá trình ra mắt? | Sau khi ra mắt ổn định và loại bỏ nhánh cũ |
| Experiment flag | Biến thể nào tạo ra kết quả tốt hơn? | Sau quyết định thử nghiệm và dọn cấu hình thử nghiệm |
| Điều khiển vận hành | Khi có sự cố, cần giảm tải hoặc ngắt chức năng nào? | Có thể tồn tại lâu dài, nhưng phải có chủ sở hữu và kiểm tra định kỳ |
| Quyền sử dụng theo gói hoặc hợp đồng | Ai được phép sử dụng tính năng? | Theo vòng đời chính sách quyền, không tự xóa sau rollout |

Một flag có thể tham gia nhiều quyết định, nhưng không nên để mục đích của nó mơ hồ. Chẳng hạn, việc khách hàng đã mua tính năng và việc tính năng đủ an toàn để mở cho họ là hai điều kiện khác nhau.

> Feature flag không thay thế kiểm thử, kiểm soát quyền hay kế hoạch thay đổi dữ liệu. Ẩn một nút không có nghĩa là người dùng không thể gọi chức năng phía máy chủ.

Rollout cũng không tự động là thử nghiệm A/B. Mở lần lượt theo khu vực hoặc chọn khách hàng thân thiết có ích để giảm rủi ro, nhưng các nhóm đó thường khác nhau từ đầu. So sánh kết quả giữa họ không đủ để kết luận tính năng gây ra sự cải thiện.

## 2. Bắt đầu bằng hợp đồng của flag

Trước khi bàn tỷ lệ bật, PM và nhóm phát triển cần thống nhất một bản mô tả đủ ngắn để dùng khi vận hành, đủ rõ để không phải đoán lúc có sự cố.

### 2.1. Những thông tin cần có

| Trường | Nội dung cần chốt |
|---|---|
| Tên và mục đích | Một thay đổi cụ thể; tránh tên chung như `new_experience` |
| Giả thuyết giá trị | Người dùng nào sẽ thực hiện công việc gì tốt hơn? |
| Đối tượng đủ điều kiện | Thị trường, loại tài khoản, phiên bản, quyền và điều kiện dữ liệu |
| Đơn vị phân nhóm | Người dùng, tổ chức, thiết bị, phiên hay yêu cầu |
| Hành vi bật/tắt | Khi mỗi nhánh được chọn, hệ thống làm gì? |
| Giá trị dự phòng | Khi không đọc được cấu hình, hệ thống chọn gì và vì sao? |
| Phụ thuộc | Flag khác, dịch vụ, phiên bản ứng dụng, lược đồ dữ liệu |
| Chủ sở hữu | Người chịu trách nhiệm quyết định và người trực tiếp vận hành |
| Quan sát | Dashboard, sự kiện phơi nhiễm, chỉ số và độ trễ dữ liệu |
| Cổng mở rộng | Điều kiện tăng phạm vi, giữ nguyên và tắt |
| Kế hoạch kết thúc | Ngày xem xét lại, điều kiện xóa flag và dọn nhánh cũ |

“Mặc định tắt” thường phù hợp cho một luồng mới chưa được chứng minh, nhưng không phải quy tắc áp dụng cho mọi trường hợp. Nếu nhánh cũ đã bị vô hiệu hóa vì mất an toàn, quay về nhánh cũ có thể nguy hiểm hơn. Giá trị dự phòng phải dựa trên trạng thái sản phẩm thực tế, được kiểm tra cùng cơ chế lưu cấu hình đệm và thời gian cập nhật.

### 2.2. Ví dụ hợp đồng cho luồng duyệt chi phí

Ví dụ xuyên suốt dưới đây là **tình huống học tập giả định**, không phải số liệu của một doanh nghiệp thực.

Sản phẩm là phần mềm quản lý chi phí theo tổ chức. Luồng duyệt mới hướng dẫn người gửi bổ sung thông tin trước khi gửi, với giả thuyết tăng tỷ lệ gửi yêu cầu hợp lệ và giảm việc phải sửa lại.

```text
Flag: expense_approval_v2
Mục đích: phát hành có kiểm soát luồng gửi yêu cầu duyệt chi phí mới
Đối tượng: tổ chức đủ điều kiện, được phép sử dụng chức năng chi phí
Đơn vị phân nhóm: organization_id
Nhánh bật: yêu cầu mới bắt đầu bằng quy trình v2
Nhánh tắt: yêu cầu mới bắt đầu bằng quy trình hiện tại
Yêu cầu đã bắt đầu: giữ phiên bản quy trình đã được ghi nhận
Dự phòng khi thiếu cấu hình: dùng giá trị đã được duyệt gần nhất;
  nếu chưa từng có giá trị, dùng nhánh cũ khi nhánh này vẫn an toàn
Phụ thuộc: API và bộ đọc dữ liệu tương thích cả hai phiên bản
Chủ quyết định mở rộng: PM phụ trách
Quyền tắt khẩn cấp: người trực vận hành được chỉ định
Ngày xem xét: xác định trước khi phát hành
Điều kiện xóa: toàn bộ đối tượng phù hợp đã dùng v2 ổn định,
  không còn yêu cầu cũ cần nhánh cũ và đã xác nhận cách phục hồi khác
```

Hợp đồng này làm lộ ra một quyết định sản phẩm quan trọng: tắt flag chỉ ngăn các yêu cầu mới vào v2, không tự ý biến đổi yêu cầu đang xử lý. Nếu v2 gặp sự cố nghiêm trọng trong quá trình xử lý, cần một điều khiển vận hành riêng để tạm dừng thao tác nguy hiểm và một quy trình xử lý các yêu cầu đã tạo.

## 3. Chọn đúng đơn vị phân nhóm và đối tượng nhận tính năng

### 3.1. Phân nhóm theo đơn vị của trải nghiệm

Đơn vị phân nhóm nên khớp với nơi các thành viên cùng chia sẻ trạng thái hoặc cùng chịu tác động.

- Với công cụ cá nhân, tài khoản người dùng có thể là đơn vị phù hợp.
- Với phần mềm cộng tác, tổ chức hoặc không gian làm việc thường phù hợp hơn.
- Với tính năng thực sự độc lập từng yêu cầu, có thể cân nhắc phân nhóm theo yêu cầu, nhưng phải kiểm tra tính nhất quán của hành vi.
- Với khách chưa đăng nhập, định danh thiết bị có giới hạn: xóa dữ liệu, đổi thiết bị hoặc đăng nhập có thể làm thay đổi nhóm.

Trong ví dụ duyệt chi phí, phân nhóm theo người dùng có thể khiến người gửi thấy v2 nhưng người duyệt trong cùng tổ chức lại thấy phiên bản cũ. Chọn tổ chức làm đơn vị giúp giảm trải nghiệm chia cắt này.

Không nên bốc thăm lại ở mỗi lần tải trang. Một tài khoản đang dùng giao diện mới rồi quay về giao diện cũ sẽ gây nhiễu trải nghiệm, hỗ trợ và đo lường.

### 3.2. Tách điều kiện đủ chuẩn khỏi tỷ lệ phân phối

Quy trình quyết định có thể được mô tả như sau:

```mermaid
flowchart TD
    A["Đánh giá yêu cầu mới"] --> B{"Có lệnh ngắt khẩn cấp?"}
    B -->|Có| C["Chặn thao tác hoặc chuyển sang hành vi an toàn"]
    B -->|Không| D{"Có quyền và đủ điều kiện sử dụng?"}
    D -->|Không| E["Không cấp hành vi mới"]
    D -->|Có| F{"Ứng dụng và dữ liệu tương thích?"}
    F -->|Không| G["Dùng hành vi phù hợp phiên bản hiện tại"]
    F -->|Có| H{"Thuộc nội bộ hoặc pilot được duyệt?"}
    H -->|Có| I["Áp dụng quy tắc nhóm thử đã duyệt"]
    H -->|Không| J{"Bucket ổn định nằm trong khoảng bật?"}
    J -->|Có| K["Bắt đầu quy trình mới"]
    J -->|Không| L["Giữ quy trình hiện tại"]
```

Đây là mô tả logic để thảo luận, không phải mã kiểm soát quyền hoàn chỉnh. Thứ tự ưu tiên phải được thống nhất: một danh sách cho phép thử nghiệm không được vượt qua điều kiện quyền hoặc lệnh ngắt an toàn.

Mẫu số của “20%” cũng phải rõ. Hai câu sau có ý nghĩa khác nhau:

- Bật cho khoảng 20% tổ chức **đủ điều kiện**.
- Bật cho khoảng 20% toàn bộ tổ chức, kể cả tổ chức chưa có chức năng chi phí.

Tỷ lệ rollout chỉ có ý nghĩa khi đi kèm mẫu số, đơn vị và các nhóm ngoại lệ.

### 3.3. Giữ nhóm ổn định khi tăng tỷ lệ

Một cách phân phối phổ biến về mặt thiết kế là ánh xạ định danh ổn định vào các khoảng. Giả sử mỗi tổ chức được gán một bucket từ 0 đến 9.999 bằng cùng một quy tắc đã cố định cho lần ra mắt.

| Khoảng bucket | Vai trò |
|---|---|
| 0–99 | Nhóm ngoài đầu tiên, xấp xỉ 1% |
| 100–499 | Được thêm khi tăng lên xấp xỉ 5% |
| 500–1.999 | Được thêm khi tăng lên xấp xỉ 20% |
| 2.000–4.999 | Được thêm khi tăng lên xấp xỉ 50% |
| 5.000–8.999 | Được thêm khi tăng lên xấp xỉ 90% |
| 9.000–9.999 | Nhóm đối chứng giữ lại trong giai đoạn đánh giá |

Mốc 20% có nghĩa là tất cả bucket dưới 2.000 đều được bật, không phải chọn lại một nhóm mới có kích thước 20%. Nhờ vậy, người đã nhận tính năng vẫn giữ trải nghiệm khi tăng tỷ lệ. Phân phối băm chỉ cho tỷ lệ xấp xỉ; ở tập tài khoản nhỏ, số thực tế có thể lệch đáng kể.

Nhóm nội bộ và pilot chọn thủ công cần được đánh dấu riêng, không tự trộn vào phân tích ngẫu nhiên. Mốc 100% chỉ đạt khi có quyết định kết thúc nhóm đối chứng. Nếu vẫn giữ 10% đối chứng thì đó là rollout 90%, dù tài liệu truyền thông có thể gọi là “ra mắt rộng”.

Không đổi khóa phân nhóm, quy tắc băm hoặc điều kiện đủ chuẩn giữa chừng mà không ghi nhận. Những thay đổi đó có thể làm người dùng chuyển nhóm hoặc làm kết quả trước và sau không còn so sánh trực tiếp được.

## 4. Thiết kế các vòng rollout theo rủi ro, không theo một dãy số cố định

Dãy 1% → 5% → 20% → 50% → 90% không phải chuẩn bắt buộc. Một tính năng hiển thị ít rủi ro có thể cần ít vòng hơn. Một tính năng ảnh hưởng dữ liệu, giao dịch hoặc quy trình nhiều bên có thể cần các vòng nhỏ hơn và thời gian quan sát dài hơn.

Khi chọn mỗi vòng, xem xét đồng thời:

1. **Phạm vi tác động:** số tài khoản, người dùng, giao dịch và giá trị công việc liên quan.
2. **Mức độ có thể phục hồi:** tắt giao diện dễ hơn đảo ngược một thay đổi dữ liệu đã phát sinh.
3. **Khả năng phát hiện:** hệ thống có báo lỗi ngay hay phải chờ người dùng quay lại sau nhiều ngày?
4. **Khả năng hỗ trợ:** có đủ người trả lời, phân loại và xử lý các ca phát sinh không?
5. **Độ đại diện:** nhóm đầu tiên có bỏ sót phiên bản cũ, dữ liệu lớn hoặc kiểu sử dụng quan trọng không?

Một phần trăm tổ chức không nhất thiết bằng một phần trăm rủi ro. Nếu một tổ chức lớn tạo ra 30% giao dịch, chọn trúng tổ chức đó có thể vượt xa giới hạn vận hành dự kiến. Vì vậy, theo dõi cả số đơn vị nhận tính năng và khối lượng hoạt động thực tế.

### Kế hoạch minh họa

| Vòng | Phạm vi | Điều cần học | Điều kiện tối thiểu trước vòng tiếp |
|---|---|---|---|
| Nội bộ | Tài khoản thử nghiệm được chỉ định | Đường đi chính, phân quyền, log và thao tác tắt | Kịch bản kiểm thử và diễn tập tắt đã đạt |
| Pilot | Một số tổ chức được chọn có chủ đích | Công việc thực tế, cách hiểu giao diện, vấn đề hỗ trợ | Không có lỗi nghiêm trọng chưa giải quyết; phản hồi được phân loại |
| 1% | Mẫu ổn định trong tập đủ điều kiện | Cấu hình, sự kiện, lỗi không dự kiến ngoài pilot | Dữ liệu đo tin cậy; không vi phạm ngưỡng an toàn |
| 5% | Mở rộng mẫu hiện tại | Khác biệt giữa phân khúc và tải ban đầu | Có đủ hoạt động cho những rủi ro định kiểm tra |
| 20% | Mở rộng mẫu hiện tại | Kết quả giá trị và rào chắn ở quy mô lớn hơn | Đạt cổng đo lường, an toàn và bằng chứng đã định |
| 50% rồi 90% | Tăng dần, vẫn giữ đối chứng | Tải, tác động hỗ trợ, độ ổn định theo chu kỳ | Mỗi vòng được đánh giá riêng, không tự nhảy vòng |
| 100% | Kết thúc đối chứng theo quyết định | Ổn định vận hành sau phát hành rộng | Hoàn thành đánh giá; tiếp tục theo dõi và lên lịch dọn flag |

Mỗi vòng cần cả **thời gian tối thiểu** và **lượng hoạt động tối thiểu**. Chờ một ngày nhưng chỉ có vài lần sử dụng không đủ để đánh giá một lỗi hiếm. Ngược lại, có rất nhiều yêu cầu trong một giờ vẫn có thể bỏ sót quy trình chỉ xuất hiện ở cuối tuần hoặc cuối kỳ.

Không tự động mở rộng chỉ vì đồng hồ hết hạn. Thời gian là điều kiện cần trong kế hoạch, không phải bằng chứng tính năng đã an toàn.

## 5. Xây dựng hệ đo trước khi bật

Một dashboard đẹp nhưng thiếu sự kiện phơi nhiễm có thể không trả lời được ai thực sự gặp tính năng. Cần phân biệt các tập sau:

```text
Toàn bộ tài khoản
  -> đủ điều kiện
  -> được gán nhóm bật hoặc đối chứng
  -> có cơ hội sử dụng
  -> thực sự gặp hành vi mới
  -> bắt đầu công việc
  -> hoàn thành kết quả mong muốn
```

**Gán nhóm** là quyết định phân phối. **Phơi nhiễm** là thời điểm người dùng thực sự gặp hành vi liên quan. Không nên chỉ ghi nhận sự kiện khi người dùng đã hoàn thành: cách đó bỏ mất người bị chặn hoặc bỏ cuộc.

### 5.1. Ba lớp chỉ số

| Lớp | Ví dụ với duyệt chi phí | Quyết định phục vụ |
|---|---|---|
| Giá trị chính | Tỷ lệ phiên gửi tạo được yêu cầu hợp lệ trong cửa sổ quy định | Luồng mới có giúp hoàn thành công việc không? |
| Rào chắn | Lỗi chặn gửi, bản ghi trùng, sai quyền truy cập, thời gian phản hồi, liên hệ hỗ trợ | Có gây hại không thể chấp nhận không? |
| Chẩn đoán | Rơi rụng theo bước, thiếu trường nào, trình duyệt, quy mô tổ chức | Vì sao kết quả thay đổi? |

Không dùng số lần bật flag hoặc số lượt mở màn hình làm bằng chứng giá trị cuối cùng. Đó là dữ liệu phân phối hoặc hoạt động, không đồng nghĩa công việc của người dùng đã tốt hơn.

Mỗi chỉ số cần một định nghĩa có thể kiểm tra. Ví dụ:

```text
Tên: tỷ lệ hoàn tất gửi hợp lệ
Tử số: số phiên gửi tạo đúng một yêu cầu hợp lệ trong 24 giờ từ lúc bắt đầu
Mẫu số: số phiên gửi hợp lệ bắt đầu trong cửa sổ quan sát
Khử trùng: mỗi submission_session_id tính một lần
Phân nhóm: theo organization_id được gán ở đầu phiên
Thời điểm chốt: sau khi cửa sổ 24 giờ của phiên cuối đã kết thúc
Loại trừ: tài khoản thử nghiệm được xác định trước, không loại bỏ vì kết quả xấu
```

Nếu chỉ số chính là tỷ lệ trên phiên, cần đồng thời xem số tổ chức và phân bố hoạt động. Một tổ chức dùng nhiều không được vô tình xem như hàng nghìn đơn vị ngẫu nhiên độc lập trong đánh giá độ chắc chắn, khi thực tế chỉ ngẫu nhiên hóa theo tổ chức.

### 5.2. Dữ liệu tối thiểu cho truy vết

Tùy kiến trúc, các sự kiện liên quan nên cho phép nối được:

- Định danh đơn vị phân nhóm theo chính sách dữ liệu của sản phẩm.
- Tên flag, biến thể và phiên bản cấu hình đã áp dụng.
- Thời điểm gán nhóm hoặc đánh giá và thời điểm phơi nhiễm.
- Mã phiên công việc để khử trùng và nối các bước.
- Phiên bản ứng dụng, nền tảng và các phân khúc cần kiểm tra.
- Kết quả thành công, thất bại hoặc hết cửa sổ quan sát.

Không đưa nội dung chi phí, thông tin thanh toán hay dữ liệu cá nhân không cần thiết vào sự kiện chỉ để thuận tiện phân tích. Quyền truy cập dashboard và thời hạn giữ dữ liệu cũng thuộc thiết kế đo lường.

### 5.3. Kiểm tra chất lượng đo lường

Trước mỗi lần mở rộng, kiểm tra:

- Số đơn vị vào từng nhóm có phù hợp tỷ lệ dự kiến trong sai lệch ngẫu nhiên hợp lý không?
- Có nhóm hoặc phiên bản ứng dụng nào mất sự kiện không?
- Một phiên có bị tính nhiều lần do gửi lại hoặc tải lại trang không?
- Thời gian xử lý và độ trễ dữ liệu có khiến các kết quả chưa chín bị coi là thất bại không?
- Tỷ lệ phơi nhiễm khác biệt có đến từ chính thay đổi giao diện không?
- Có thay đổi đồng thời về chiến dịch, giá, quyền hoặc hạ tầng làm lệch cách đọc số liệu không?

Tỷ lệ nhóm bất thường có thể là lỗi phân phối hoặc đo lường. Không nên tiếp tục diễn giải chỉ số giá trị như thể phép so sánh vẫn hợp lệ.

## 6. Chuyển mục tiêu thành cổng quyết định

Một cổng mở rộng tốt phải trả lời được bằng chứng nào cần có, ai kiểm tra và hành động gì xảy ra. “Các chỉ số nhìn ổn” không phải tiêu chí vận hành.

Có thể tổ chức theo bốn cổng:

1. **Cổng đo lường:** dữ liệu đầy đủ, cấu hình đúng, cửa sổ quan sát đã chín.
2. **Cổng an toàn:** không có sự cố nghiêm trọng; các chỉ số rào chắn trong giới hạn.
3. **Cổng giá trị:** có bằng chứng phù hợp với giả thuyết và giai đoạn rollout.
4. **Cổng sẵn sàng:** hỗ trợ, vận hành, tài liệu và phụ thuộc đủ năng lực cho vòng tiếp theo.

Ở 1%, mục tiêu có thể chủ yếu là xác nhận phân phối và an toàn. Không nên ép một mẫu rất nhỏ phải chứng minh tác động kinh doanh. Ngược lại, đến quyết định phát hành rộng thì “chưa thấy lỗi” không thay thế bằng chứng về công việc mà người dùng cần hoàn thành.

### 6.1. Đặt ngưỡng trước khi xem kết quả

Ví dụ nhóm thống nhất các tiêu chí **chỉ để minh họa cách viết**, không phải chuẩn dùng cho mọi sản phẩm:

| Tiêu chí | Ngưỡng giả định | Hành động |
|---|---|---|
| Sai quyền hoặc tạo bản ghi trùng gây ảnh hưởng thực tế | Một trường hợp được xác nhận | Tạm ngắt thao tác liên quan và xử lý sự cố, không chờ đủ mẫu |
| Lỗi chặn gửi | Không quá 0,8% số phiên; mức tăng so với đối chứng không quá 0,3 điểm phần trăm | Vượt ngưỡng cảnh báo đã định: giữ hoặc giảm phạm vi; nếu xác nhận vi phạm cổng thì dừng mở rộng |
| Tỷ lệ hoàn tất hợp lệ | Mục tiêu tăng ít nhất 2 điểm phần trăm | Dùng phân tích đã định để đánh giá lợi ích, không chỉ nhìn điểm ước lượng |
| Nguy cơ suy giảm giá trị | Biên suy giảm chấp nhận trước là 1 điểm phần trăm | Chưa loại trừ được suy giảm lớn hơn biên này: chưa mở rộng ở cổng cần bằng chứng giá trị |
| Chất lượng dữ liệu | Cửa sổ kết quả đã chín, không có lỗi sự kiện ảnh hưởng so sánh | Không đạt thì giữ nguyên, sửa đo lường |
| Năng lực vận hành | Có người trực, dashboard hoạt động và phương án tắt đã kiểm tra | Không đạt thì không tăng phạm vi |

**Điểm phần trăm** khác **phần trăm tương đối**. Từ 70% lên 75% là tăng 5 điểm phần trăm; mức tăng tương đối là khoảng 7,14%. Cổng quyết định phải ghi rõ dùng cách nào.

Với lỗi có tần suất cao, nhóm còn phải chốt cửa sổ tính, lượng hoạt động tối thiểu và cách xác nhận vượt ngưỡng để tránh phản ứng với một tỷ lệ từ mẫu quá nhỏ. Vi phạm nghiêm trọng về quyền hoặc tính toàn vẹn dữ liệu không phải đợi cổng thống kê đó.

### 6.2. Tách “chưa đủ bằng chứng” khỏi “đã thất bại”

Một kết quả chưa có độ chắc chắn cần thiết có thể dẫn đến **giữ nguyên phạm vi để quan sát tiếp**, không nhất thiết tắt ngay. Nhưng tiếp tục chờ phải có lý do: cần thêm chu kỳ sử dụng nào, còn thiếu bao nhiêu đơn vị độc lập theo kế hoạch, và đến hạn nào phải quyết định.

Trước khi chạy, phối hợp với người phân tích để xác định:

- Đơn vị ngẫu nhiên hóa và cách xử lý tương quan trong cùng tổ chức.
- Mức tác động đáng quan tâm và mức suy giảm tối đa chấp nhận.
- Độ biến động nền, quy mô cần thiết và thời gian tối thiểu phù hợp chu kỳ sử dụng.
- Cách xem kết quả nhiều lần: các mốc phân tích định trước hoặc phương pháp tuần tự phù hợp.
- Các phân khúc bắt buộc kiểm tra và cách tránh chọn riêng lát cắt có lợi.

Không có một con số mẫu tối thiểu chung dùng được cho mọi rollout. Cũng không nên liên tục xem kết quả rồi dừng ngay khi một phép kiểm định thông thường vừa có ý nghĩa. Theo dõi sự cố phải diễn ra liên tục; kết luận về lợi ích cần tuân theo kế hoạch phân tích đã chọn.

## 7. Ví dụ hoàn chỉnh: quyết định một vòng rollout

Tiếp nối hợp đồng `expense_approval_v2` ở mục 2.2, nhóm đã hoàn thành nội bộ, pilot, 1% và 5% rồi tới vòng 20% theo các cổng được duyệt. Giả sử có 2.000 tổ chức đủ điều kiện. Ở vòng 20%, số lượng thực tế tình cờ đúng tỷ lệ dự kiến:

- 400 tổ chức được bật v2.
- 200 tổ chức thuộc nhóm đối chứng giữ lại 10%.
- 1.400 tổ chức còn lại vẫn dùng luồng cũ nhưng chưa được chọn vào phép so sánh đối chứng chính.

Sau một cửa sổ quan sát đồng thời, các phiên đều đã đủ 24 giờ để xác định kết quả. Dữ liệu minh họa:

| Chỉ số | Nhóm v2 | Đối chứng |
|---|---:|---:|
| Tổ chức đã được gán nhóm | 400 | 200 |
| Phiên gửi hợp lệ bắt đầu | 10.000 | 5.000 |
| Phiên hoàn tất hợp lệ | 7.500 | 3.500 |
| Phiên có lỗi chặn gửi | 40 | 15 |
| Sự cố sai quyền hoặc bản ghi trùng được xác nhận | 0 | 0 |

Các phép tính mô tả:

```text
Hoàn tất v2        = 7.500 / 10.000 = 75%
Hoàn tất đối chứng = 3.500 / 5.000  = 70%
Chênh lệch         = +5 điểm phần trăm

Lỗi chặn v2        = 40 / 10.000 = 0,4%
Lỗi chặn đối chứng = 15 / 5.000  = 0,3%
Chênh lệch lỗi     = +0,1 điểm phần trăm
```

Từ bảng này, PM có thể nói:

- Điểm ước lượng hoàn tất cao hơn mục tiêu tăng 2 điểm phần trăm.
- Tỷ lệ lỗi quan sát được của v2 thấp hơn trần 0,8%; mức tăng quan sát được thấp hơn biên 0,3 điểm phần trăm.
- Chưa có sự cố nghiêm trọng được xác nhận trong cửa sổ này.

Nhưng chưa thể nói “đã chứng minh tốt hơn và chắc chắn an toàn”. Bảng tổng hợp không cho biết phân bố kết quả theo tổ chức, độ bất định, các phân khúc bị ảnh hưởng hay khả năng một vài khách hàng lớn chi phối kết quả. Không quan sát thấy sự cố cũng không chứng minh rủi ro bằng không.

Nếu kế hoạch quy định cổng 20% → 50% cần đánh giá độ bất định theo tổ chức mà báo cáo đó chưa có, quyết định đúng là **giữ 20%, chưa mở rộng**. Ghi rõ phần còn thiếu thay vì hợp thức hóa quyết định từ các tỷ lệ đẹp.

Giả sử sau đó báo cáo phân tích phù hợp đã có, các phân khúc bắt buộc không vi phạm cổng, dữ liệu đủ chín, các rào chắn được xác nhận và năng lực vận hành sẵn sàng. Khi đó nhóm có thể duyệt tăng lên 50% theo kế hoạch. Quyết định này không tự cho phép nhảy thẳng lên 100%.

Vì tỷ lệ treatment thay đổi qua các vòng, không cộng toàn bộ dữ liệu trước và sau một cách máy móc. Cần giữ dấu vết vòng, thời gian và cấu hình; so sánh trong các cửa sổ đồng thời hoặc dùng phương pháp phân tích đã xử lý thiết kế rollout. Một biến động theo mùa có thể trông giống tác động tính năng nếu so nhóm bật tuần này với nhóm cũ tuần trước.

### 7.1. Sản phẩm đầu ra: phiếu quyết định và tiêu chí nghiệm thu

Phiếu sau là đầu ra hoàn chỉnh cho **lần đánh giá đầu tiên**, khi chỉ có bảng tổng hợp và chưa có báo cáo độ bất định. Đây vẫn là dữ liệu học tập giả định; không suy diễn rằng các kiểm tra chưa được cung cấp đã đạt. Gọi ngày lập phiếu là D0 để đặt mốc kiểm tra lại, không phải lịch tự động mở rộng.

| Trường quyết định | Nội dung đã chốt |
|---|---|
| Đề nghị | Tăng `expense_approval_v2` từ 20% lên 50% tổ chức đủ điều kiện |
| Phân phối hiện tại | Bucket 0–1.999 dùng v2; 9.000–9.999 là đối chứng; pilot chọn thủ công báo cáo riêng |
| Cổng đo lường | Cửa sổ 24 giờ đã chín; cần đính kèm kiểm tra khử trùng, mất sự kiện và phân phối trước khi duyệt |
| Cổng an toàn | Lỗi quan sát 0,4%, tăng 0,1 điểm phần trăm; chưa thấy sự cố nghiêm trọng. Cần xác nhận theo cửa sổ và phân khúc đã định, không coi bảng tổng là chứng nhận an toàn |
| Cổng giá trị | Chênh lệch mô tả +5 điểm phần trăm; chưa có phân tích theo tổ chức để đánh giá độ bất định và biên suy giảm 1 điểm phần trăm |
| Cổng sẵn sàng | Kỹ thuật xác nhận trực vận hành, giới hạn tải, khả năng tắt và xử lý công việc đang dở trước lần xét tiếp |
| Quyết định hiện tại | **Giữ 20%, không ghi thay đổi cấu hình lên 50%** vì hồ sơ cổng chưa đủ |
| Việc tiếp theo | Phân tích dữ liệu hoàn tất báo cáo theo tổ chức; kỹ thuật hoàn tất bằng chứng vận hành; PM kiểm tra hồ sơ sau 2 ngày làm việc kể từ D0. Nếu còn thiếu, ghi quyết định giữ có hạn và mốc xét mới hoặc giảm/tắt theo rủi ro, không tự mở rộng |
| Thẩm quyền | PM phê duyệt mở rộng; người vận hành thực hiện và lưu cấu hình cũ/mới; người trực được tắt khẩn cấp theo runbook |
| Hướng kết thúc | Nếu cả bốn cổng đạt, duyệt riêng 20% → 50%; sau đó vẫn phải xét 90%, kết thúc đối chứng để đạt 100% và dọn flag theo mục 10 |

Các tiêu chí nghiệm thu dưới đây nối hợp đồng với hành vi cần kiểm tra:

| Given — Điều kiện | When — Tác động | Then — Kết quả cần quan sát |
|---|---|---|
| Một tổ chức đủ quyền, tương thích, bucket 1.500; không có lệnh ngắt | Bắt đầu yêu cầu mới ở vòng 20% | Vào v2, lưu phiên bản quy trình và cấu hình áp dụng; có sự kiện phơi nhiễm phù hợp |
| Một tổ chức bucket 9.500 không thuộc pilot | Bắt đầu yêu cầu mới khi vẫn giữ đối chứng | Dùng nhánh cũ, không bị bật v2 chỉ vì dashboard có kết quả tốt |
| Một yêu cầu v2 đã bắt đầu, không có thao tác nguy hiểm cần dừng | Release flag bị tắt | Yêu cầu mới về nhánh cũ; yêu cầu đang dở giữ phiên bản đã lưu và vẫn đọc được dữ liệu |
| Một tài khoản không đủ quyền, dù thuộc danh sách pilot | Gọi trực tiếp thao tác gửi | Máy chủ từ chối theo kiểm soát quyền; pilot không vượt quyền hoặc lệnh ngắt an toàn |

### 7.2. Phân tích thiết kế và nhánh ngoại lệ

1. **Giữ đơn vị tổ chức xuyên suốt:** Người gửi và người duyệt dùng chung một quy trình; vì thế phân nhóm ổn định theo tổ chức, đồng thời phân tích phải xét tương quan phiên trong cùng tổ chức.
2. **Lưu riêng quyết định và quan sát:** +5 điểm phần trăm là phép tính đúng nhưng chưa đủ để duyệt. Phiếu ghi chỗ thiếu và chủ xử lý để không biến kỳ vọng thành bằng chứng.
3. **Tách kết quả mới khỏi công việc đang dở:** Ghi phiên bản quy trình giúp tắt cấp mới mà không làm mất khả năng xử lý yêu cầu đã tạo; giảm nguy cơ gián đoạn công việc nhiều bên.
4. **Chỉ cho phép bước kế tiếp:** Quyết định 20% → 50% không bao gồm bỏ đối chứng hoặc xóa flag. Cách giới hạn quyền này giữ được cơ hội phát hiện rủi ro ở quy mô tiếp theo.

**Ngoại lệ:** Nếu xác nhận một yêu cầu bị truy cập sai quyền trong khi đang giữ 20%, người trực kích hoạt ngắt thao tác nguy hiểm tại máy chủ theo runbook, xác minh đã chặn cả phiên đang mở và chuyển sang ứng phó sự cố. Chỉ tắt release flag là chưa đủ vì yêu cầu v2 đã bắt đầu vẫn còn tồn tại. Nhóm bảo toàn dấu vết, xác định dữ liệu bị ảnh hưởng và kiểm chứng phục hồi trước khi xin khởi động lại; không chờ báo cáo lợi ích để quyết định bảo vệ người dùng.

## 8. Quy tắc mở rộng, giữ nguyên, giảm phạm vi và quay lui

Một bảng quyết định giúp tránh việc mỗi người hiểu “có vấn đề” theo một cách khác nhau.

| Tình huống | Quyết định phù hợp | Việc phải ghi nhận |
|---|---|---|
| Tất cả cổng của vòng hiện tại đạt | Mở tới vòng kế tiếp đã duyệt | Người duyệt, cấu hình cũ/mới, thời điểm, căn cứ |
| Thiếu dữ liệu hoặc kết quả chưa chín | Giữ nguyên tỷ lệ | Thiếu gì, người xử lý, mốc đánh giá lại |
| Kết quả giá trị không rõ nhưng an toàn | Giữ trong giới hạn thời gian đã định; xem lại giả thuyết | Không gọi “không có tác động” khi chỉ là chưa đủ bằng chứng |
| Một phân khúc bị ảnh hưởng | Dừng mở rộng; cân nhắc loại trừ có kiểm soát hoặc quay lui | Lý do, ảnh hưởng đến tính đại diện và kế hoạch phân tích lại |
| Vi phạm rào chắn hoặc hệ thống quá tải | Giảm phạm vi hoặc tắt theo runbook | Phạm vi thực tế đã chịu ảnh hưởng, cách phục hồi |
| Có sự cố nghiêm trọng về quyền hoặc dữ liệu | Kích hoạt ứng phó sự cố, ngắt hành vi nguy hiểm | Không chờ cuộc họp quyết định rollout thông thường |

Loại trừ một phân khúc sau khi thấy kết quả xấu có thể cần thiết để bảo vệ người dùng. Tuy nhiên, đó là thay đổi thiết kế, không phải lý do để báo cáo rằng tính năng đạt trên toàn bộ đối tượng ban đầu. Cần nêu rõ phạm vi được chứng minh và phần còn chưa giải quyết.

### Ai có quyền làm gì?

- **PM:** chịu trách nhiệm giả thuyết giá trị, phạm vi người dùng, tiêu chí quyết định và việc ra mắt có phù hợp mục tiêu sản phẩm không.
- **Kỹ thuật hoặc vận hành:** chịu trách nhiệm tính đúng đắn của điều khiển, phụ thuộc, khả năng tắt, phục hồi và độ tin cậy của hệ thống.
- **Phân tích dữ liệu:** thống nhất định nghĩa, thiết kế so sánh, kiểm tra chất lượng và độ chắc chắn của bằng chứng.
- **Hỗ trợ khách hàng:** cung cấp dấu hiệu định tính, nhận diện ca ảnh hưởng và chuẩn bị hướng dẫn phù hợp từng nhóm.
- **Người trực được chỉ định:** có quyền tắt khẩn cấp theo điều kiện đã chốt; không cần chờ PM nếu trì hoãn làm tăng thiệt hại.

Nên chỉ định một người chịu trách nhiệm cuối cùng cho mỗi quyết định. “Cả nhóm cùng sở hữu” mà không có người ra quyết định thường làm chậm phản ứng.

## 9. Thiết kế quay lui trước khi phát hành

Tắt flag, hoàn nguyên mã và khôi phục dữ liệu là những hành động khác nhau.

- **Tắt flag:** đổi đường đi cho những lần đánh giá sau khi cấu hình được áp dụng.
- **Hoàn nguyên mã:** triển khai lại phiên bản phần mềm trước đó.
- **Phục hồi dữ liệu:** sửa hoặc khôi phục trạng thái đã bị thay đổi; có thể cần xử lý riêng từng loại dữ liệu.

Tắt flag không tự xóa các yêu cầu đã gửi, thu hồi thông báo đã gửi đi hay đảo ngược mọi tác động bên ngoài. Cần lập bản đồ những tác động không thể hoàn tác bằng một công tắc.

### Các câu hỏi phải được trả lời trong runbook

1. Công tắc nào ngăn yêu cầu mới, công tắc nào dừng thao tác nguy hiểm đang diễn ra?
2. Có mất quyền truy cập vào dữ liệu do v2 tạo ra khi quay về nhánh cũ không?
3. Bộ nhớ đệm, ứng dụng đang mở hoặc thiết bị ngoại tuyến sẽ mất bao lâu để nhận cấu hình mới?
4. Nếu bên cung cấp cấu hình gặp lỗi, sản phẩm sẽ làm gì?
5. Yêu cầu đang xử lý sẽ hoàn thành, tạm dừng hay cần can thiệp?
6. Ai xác nhận đã ngừng phơi nhiễm mới và ai kiểm tra tác động sau tắt?
7. Các khách hàng bị ảnh hưởng cần thông tin gì, ai phụ trách cung cấp thông tin đó?

Một runbook có thể mô tả chuỗi xử lý:

```text
Phát hiện tín hiệu -> xác nhận phạm vi -> ngắt hành vi nguy hiểm
-> kiểm tra cấu hình đã lan truyền -> xác nhận giảm phơi nhiễm mới
-> bảo toàn bằng chứng và xử lý dữ liệu đang dở
-> kiểm tra chỉ số phục hồi -> quyết định sửa, thử lại hoặc hủy rollout
```

Trước vòng ngoài đầu tiên, diễn tập thao tác tắt ở một phạm vi kiểm soát được. Đo thời gian từ lúc đổi cấu hình đến lúc hành vi thực sự thay đổi. Không ghi trong kế hoạch rằng “tắt ngay lập tức” nếu cơ chế thực tế cần thời gian lan truyền.

Với ứng dụng di động hoặc ứng dụng khách cập nhật chậm, phiên bản cũ có thể tồn tại lâu. Thiết kế API và dữ liệu cần xét khả năng cùng tồn tại, thay vì giả định toàn bộ người dùng sẽ nâng cấp ngay sau thông báo ra mắt.

## 10. Quản trị flag và kết thúc rollout

Một flag để lâu không có chủ sở hữu trở thành một nhánh sản phẩm khó hiểu. Nhiều flag còn có thể tương tác: hai flag nhị phân tạo tối đa bốn tổ hợp, nhưng không phải tổ hợp nào cũng hợp lệ hoặc từng được kiểm tra.

Để giảm nợ vận hành:

- Tách cấu hình môi trường thử nghiệm và sản xuất; thay đổi sản xuất phải có lịch sử và quyền phù hợp.
- Ghi rõ quan hệ phụ thuộc, tổ hợp bị cấm và hành vi khi phụ thuộc chưa sẵn sàng.
- Hạn chế bật nhiều thay đổi liên quan trên cùng một tập người dùng nếu không thể tách ảnh hưởng.
- Gắn chủ sở hữu và ngày xem xét; khi đến ngày đó phải xóa, gia hạn có lý do hoặc chuyển sang điều khiển lâu dài được quản trị.
- Theo dõi mức phơi nhiễm thực tế, không chỉ cấu hình mong muốn.

### Khi nào được xóa release flag?

Bật 100% là một mốc phân phối, chưa tự động là điều kiện xóa. Trước khi dọn, cần xác nhận:

1. Đối tượng thực tế đã nhận hành vi mới đúng như mong muốn.
2. Các chu kỳ sử dụng quan trọng đã được quan sát theo kế hoạch.
3. Không còn phiên bản hoặc dữ liệu đang dở bắt buộc dùng nhánh cũ.
4. Không còn sử dụng nhóm đối chứng cho quyết định đã cam kết.
5. Nhóm đã có phương án xử lý sự cố phù hợp sau khi bỏ nhánh cũ.
6. Đã lên công việc dọn mã, cấu hình, kiểm thử, sự kiện và tài liệu liên quan.

Nếu vẫn cần một công tắc vận hành lâu dài, có thể giữ nó như một điều khiển vận hành riêng với phạm vi rõ ràng. Không nên giữ nguyên một release flag rối rắm chỉ vì “biết đâu sau này cần”.

Kết quả cuối cùng của rollout không chỉ là phần trăm đã bật. Đó còn là quyết định về giả thuyết sản phẩm: tiếp tục đầu tư, chỉnh giải pháp cho phân khúc cụ thể, hay ngừng một hướng không tạo đủ giá trị.

## 11. Mẫu kế hoạch có thể dùng trong công việc

```text
Tính năng / flag:
Giả thuyết và công việc người dùng cần hoàn thành:
Đối tượng đủ điều kiện / không đủ điều kiện:
Đơn vị phân nhóm / khóa giữ nhóm ổn định:
Nhóm nội bộ, pilot, đối chứng và quy tắc ngoại lệ:
Hành vi bật / tắt / thiếu cấu hình:
Phụ thuộc và phiên bản cần tương thích:

Các vòng rollout và giới hạn tác động thực tế:
Cửa sổ quan sát tối thiểu / yêu cầu lượng hoạt động:
Chỉ số giá trị / rào chắn / chẩn đoán:
Định nghĩa tử số, mẫu số, khử trùng và độ trễ:
Kế hoạch phân tích và mốc đánh giá:
Cổng mở rộng / giữ nguyên / giảm / tắt:

Chủ quyết định / người thao tác / người trực:
Dashboard / cảnh báo / nhật ký thay đổi:
Phương án cho công việc đang dở và dữ liệu đã tạo:
Kết quả diễn tập tắt và thời gian lan truyền:
Ngày xem xét flag / điều kiện phát hành 100% / điều kiện xóa:
```

Một kế hoạch tốt khiến quyết định kế tiếp trở nên rõ ràng ngay cả khi kết quả không như mong muốn. Feature flag là phương tiện; kết quả cần đạt là học được điều có ích về giá trị sản phẩm, bảo vệ công việc của người dùng và chỉ mở rộng khi bằng chứng cùng năng lực vận hành cho phép.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Bật “20%” nhưng không ghi đơn vị hoặc điều kiện đủ chuẩn | Dễ nhầm 20% người dùng với 20% tổ chức; tổ chức lớn có thể làm tải vượt dự kiến | Ghi “bucket 0–1.999 trong tập tổ chức đủ điều kiện”, báo cáo thêm số phiên và giới hạn tải, đánh dấu pilot riêng |
| Bốc thăm lại khi tải trang hoặc đổi khóa băm giữa các vòng | Một người đổi giao diện, thành viên cùng tổ chức lệch luồng; kết quả không còn so sánh ổn định | Chốt `organization_id`, quy tắc và phiên bản phân phối; kiểm thử rằng tăng ngưỡng giữ nguyên nhóm đã bật |
| Pilot được phép vượt quyền hoặc vượt lệnh ngắt | Nhầm kiểm soát phát hành với kiểm soát quyền; ẩn giao diện vẫn để lọt yêu cầu trực tiếp | Kiểm tra lệnh ngắt và quyền trước pilot; kiểm thử cả API trực tiếp bằng tài khoản không đủ quyền |
| Thấy tỷ lệ hoàn tất tăng là tự mở rộng | Bỏ qua thiếu sự kiện, mẫu chưa chín, tương quan theo tổ chức hoặc rào chắn xấu | Chạy đủ bốn cổng; thiếu báo cáo thì giữ phạm vi, ghi chủ xử lý và điều kiện xét lại thay vì duyệt bằng điểm ước lượng |
| Viết “tắt flag là hoàn tác hết” | Cấu hình có độ trễ; dữ liệu và tác động bên ngoài không tự biến mất | Tách ngắt cấp mới, ngắt thao tác đang dở, hoàn nguyên mã và sửa dữ liệu; diễn tập xác nhận hành vi thực tế sau tắt |
| Gọi rollout 90% có đối chứng là 100%, rồi xóa nhánh cũ | Lẫn mốc truyền thông với phạm vi thực tế; mất nhóm so sánh hoặc làm hỏng yêu cầu còn dùng phiên bản cũ | Ghi đúng 90%; có quyết định kết thúc đối chứng riêng và xác nhận hết phụ thuộc vào nhánh cũ trước khi dọn |

## Bài thực hành

Các tình huống dưới đây độc lập và đều là dữ liệu giả định. Không cộng mẫu hoặc áp dụng điều kiện riêng của bài này sang bài khác.

### Bài 1. Lập bảng phân phối ổn định

Một flag cho yêu cầu mới dùng bucket 0–9.999 theo `organization_id`. Vòng 5% bật bucket dưới 500; vòng 20% bật bucket dưới 2.000. Bucket 9.000–9.999 luôn giữ đối chứng. Điều kiện trước phân phối: có quyền và ứng dụng từ phiên bản 4 trở lên. Không có pilot hoặc lệnh ngắt.

| Tổ chức | Bucket | Có quyền | Phiên bản ứng dụng |
|---|---:|---|---:|
| A | 120 | Có | 4 |
| B | 450 | Có | 5 |
| C | 1.750 | Có | 4 |
| D | 9.300 | Có | 4 |
| E | 80 | Không | 4 |
| F | 300 | Có | 3 |

**Đầu ra:** Bảng sáu dòng ghi nhánh ở 5% và 20%, lý do các ca không nhận tính năng và danh sách tổ chức được thêm khi tăng ngưỡng. Giải thích vì sao tỷ lệ bật trong sáu dòng này không bắt buộc bằng đúng 5% hoặc 20%.

### Bài 2. Tính chỉ số và áp dụng cổng an toàn

Một rollout khác có 6.000 phiên bắt đầu ở nhóm mới, 4.800 hoàn tất và 66 phiên lỗi chặn; đối chứng có 3.000 phiên, 2.250 hoàn tất và 15 phiên lỗi chặn. Mỗi phiên tính một lần; các cửa sổ đã chín, không mất sự kiện. Người phân tích đã xác nhận lỗi vượt cổng trong cửa sổ và lượng hoạt động theo kế hoạch.

Cổng lỗi yêu cầu đồng thời: tỷ lệ lỗi nhóm mới không quá 0,8% và tăng không quá 0,3 điểm phần trăm so với đối chứng. Runbook của tình huống quy định: vi phạm cổng đã xác nhận thì tắt cấp mới vào luồng mới, giữ quy trình an toàn cho công việc đang dở, không tăng vòng.

**Đầu ra:** Tính tỷ lệ hoàn tất và lỗi của hai nhóm, chênh lệch theo điểm phần trăm; viết quyết định hai câu nêu cổng bị vi phạm, hành động và vì sao tăng hoàn tất không bù được vi phạm này. Không cần suy luận ý nghĩa thống kê của lợi ích.

### Bài 3. Ra quyết định khi thiếu dữ liệu và chưa thử quay lui

Bạn là PM của luồng duyệt chi phí. Nhóm chuẩn bị tăng từ 5% lên 20% và có các thông tin:

- Tỷ lệ lỗi chặn gửi tổng thể đang nằm dưới ngưỡng.
- Dashboard chưa nhận đủ sự kiện từ một phiên bản ứng dụng vẫn thuộc đối tượng đủ điều kiện.
- Một tổ chức rất lớn có thể được thêm ở vòng 20%, khiến số phiên dùng v2 tăng mạnh hơn tỷ lệ tổ chức.
- Người vận hành biết chỗ tắt flag nhưng chưa thử xem yêu cầu đang xử lý có tiếp tục được không.

**Đầu ra:** Một phiếu quyết định ngắn trả lời đủ bốn ý:

1. Có mở lên 20% lúc này không? Dựa trên cổng nào?
2. Ba việc cần hoàn thành trước lần đánh giá lại là gì?
3. Cần bổ sung điều gì vào kế hoạch để kiểm soát tổ chức lớn?
4. Cần phân biệt những loại quay lui nào?

### Bài 4. Thiết kế runbook cho sự cố đang xảy ra

Một công cụ cộng tác đang bật quy trình duyệt mới cho 10% tổ chức. Nhóm pilot luôn được bật trước đây. Hôm nay đã xác nhận lỗi tạo bản ghi trùng trong thao tác duyệt. Release flag chỉ đổi nhánh cho yêu cầu mới; ứng dụng đang mở có thể giữ cấu hình đệm tối đa 8 phút khi còn trực tuyến. Máy chủ có điều khiển riêng để chặn thao tác duyệt nguy hiểm cho cả pilot; bản ghi đang dở giữ phiên bản quy trình. Người trực được quyền kích hoạt điều khiển này theo runbook; việc sửa dữ liệu cần người phụ trách dữ liệu xác minh riêng. Chưa có xác nhận nhánh cũ đọc được mọi dữ liệu của nhánh mới.

**Đầu ra:** Viết runbook sáu bước với chủ hành động, dấu hiệu xác nhận ở từng bước; ghi thứ tự ưu tiên giữa ngắt khẩn cấp và pilot. Kèm ba tiêu chí Given–When–Then cho phiên đang mở, công việc đang dở và quyết định khởi động lại. Không dùng thao tác xóa hàng loạt hay giả định tắt flag tự sửa bản ghi trùng.

## Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án Bài 1–4 sau khi tự làm</summary>

### Bài 1

| Tổ chức | Vòng 5% | Vòng 20% | Lý do |
|---|---|---|---|
| A | Mới | Mới | Đủ điều kiện, bucket 120 nằm dưới cả hai ngưỡng |
| B | Mới | Mới | Đủ điều kiện, bucket 450 nằm dưới cả hai ngưỡng |
| C | Cũ | Mới | Đủ điều kiện, bucket 1.750 chỉ nằm dưới ngưỡng 2.000 |
| D | Cũ | Cũ | Bucket 9.300 thuộc đối chứng giữ lại |
| E | Không cấp nhánh mới | Không cấp nhánh mới | Không có quyền, phải kiểm tra trước bucket |
| F | Hành vi tương thích bản 3 | Hành vi tương thích bản 3 | Chưa đáp ứng phiên bản, không được ép dùng nhánh mới |

Chỉ C được thêm. A và B giữ trải nghiệm nhờ bucket cố định. Sáu dòng là một tập minh họa nhỏ, không phải mẫu đại diện đủ lớn của toàn bộ tập đủ điều kiện; tỷ lệ ngưỡng trên không gian bucket chỉ tạo tỷ lệ tổ chức xấp xỉ.

### Bài 2

- Hoàn tất nhóm mới: 4.800 / 6.000 = 80%; đối chứng: 2.250 / 3.000 = 75%; chênh lệch **+5 điểm phần trăm**.
- Lỗi nhóm mới: 66 / 6.000 = 1,1%; đối chứng: 15 / 3.000 = 0,5%; chênh lệch **+0,6 điểm phần trăm**.

Nhóm mới vi phạm cả trần 0,8% và biên tăng 0,3 điểm phần trăm đã được xác nhận, nên tắt cấp mới vào luồng mới theo runbook, không tăng vòng và xác minh xử lý an toàn công việc đang dở. Tăng hoàn tất không bù được cổng bảo vệ người dùng đã cam kết; phép tính mô tả cũng chưa đủ để khẳng định quan hệ nhân quả của lợi ích.

### Bài 3

1. **Chưa mở rộng:** Cổng đo lường chưa đạt vì mất sự kiện trong một nhóm vẫn đủ điều kiện; cổng sẵn sàng quay lui cũng chưa được kiểm chứng. Tỷ lệ lỗi tổng thể chưa đủ để bù hai khoảng trống đó.
2. **Ba việc ưu tiên:** Khôi phục và xác nhận đo lường cho phiên bản bị thiếu; diễn tập tắt với trạng thái yêu cầu đang xử lý; đánh giá lại phạm vi tác động thực tế nếu tổ chức lớn được nhận v2. Phân công tương ứng cho phân tích dữ liệu, kỹ thuật và PM phối hợp vận hành. Sau khi dữ liệu trở lại, cần chờ cửa sổ quan sát phù hợp, không coi dữ liệu vừa nối lại như thể trước đó không hề có khoảng trống.
3. **Kiểm soát tổ chức lớn:** Thêm giới hạn theo khối lượng sử dụng hoặc vòng riêng cho tổ chức lớn, người trực phù hợp và tiêu chí kiểm tra tải. Nếu chọn tổ chức lớn thủ công, đánh dấu thành một nhánh vận hành riêng để không nhầm với mẫu ngẫu nhiên.
4. **Các loại quay lui:** Tắt cấp mới vào v2, ngắt thao tác nguy hiểm, hoàn nguyên mã và xử lý dữ liệu đã phát sinh. Cần biết loại nào thực sự giải quyết rủi ro của từng tình huống, không gộp tất cả dưới câu “có rollback”.

### Bài 4

| Bước | Chủ hành động | Hành động và bằng chứng xác nhận |
|---|---|---|
| 1 | Người trực | Kích hoạt ngắt thao tác nguy hiểm tại máy chủ; xác nhận yêu cầu duyệt mới bị chặn cả với pilot và phiên đang mở |
| 2 | Vận hành | Dừng mở rộng, tắt cấp mới qua release flag; kiểm tra lịch sử cấu hình và theo dõi mức phơi nhiễm thực tế, không chỉ trạng thái nút bật |
| 3 | Kỹ thuật | Giữ công việc đang dở ở trạng thái có thể truy vết, không ép sang nhánh cũ chưa được kiểm chứng; xác nhận phiên bản quy trình và khả năng đọc dữ liệu |
| 4 | Người phụ trách dữ liệu | Bảo toàn dấu vết và khoanh vùng bản ghi trùng; đối chiếu phạm vi ảnh hưởng, lập phương án sửa có xác minh thay vì xóa hàng loạt |
| 5 | Kỹ thuật và vận hành | Xác nhận ngắt máy chủ vẫn chặn hành vi trong lúc đợi cấu hình lan truyền; kiểm tra ứng dụng trực tuyến sau cửa sổ đệm 8 phút và chỉ số lỗi phục hồi |
| 6 | PM và chủ sự cố | Chỉ duyệt thử lại phạm vi nhỏ sau khi sửa nguyên nhân, kiểm chứng dữ liệu, tương thích và diễn tập đạt; lưu quyết định và cổng cần xét lại, chưa đủ thì tiếp tục giữ |

Ngắt khẩn cấp có ưu tiên cao hơn pilot vì pilot không phải ngoại lệ đối với an toàn. Ba tiêu chí có thể nghiệm thu:

- **Given** phiên đang mở vẫn giữ cấu hình v2; **When** gọi thao tác duyệt sau khi ngắt máy chủ có hiệu lực; **Then** thao tác bị chặn an toàn và có dấu vết, dù cấu hình đệm chưa đổi.
- **Given** bản ghi đang dở có phiên bản v2; **When** release flag tắt; **Then** bản ghi không bị tự chuyển hoặc xóa, vẫn truy vết và được giữ ở trạng thái an toàn chờ xác minh tương thích.
- **Given** nguyên nhân đã sửa nhưng dữ liệu trùng chưa đối chiếu xong; **When** có đề nghị bật lại; **Then** tiếp tục giữ, vì sửa mã chưa đủ chứng minh trạng thái dữ liệu và vận hành đã an toàn.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao chọn khách hàng thân thiết vào pilot rồi so với khách hàng còn lại chưa đủ để gọi là thử nghiệm A/B có kết luận nhân quả?
2. Gán nhóm khác phơi nhiễm thế nào, và ghi sự kiện chỉ khi hoàn tất làm mất thông tin gì?
3. Khi ngẫu nhiên hóa theo tổ chức, vì sao không xem mọi phiên là những đơn vị ngẫu nhiên độc lập để tính độ chắc chắn?
4. Giữ 10% đối chứng nhưng bật cho mọi tổ chức còn lại là 90% hay 100%? Cần quyết định nào để đổi trạng thái đó?
5. Nếu đã tắt release flag mà lỗi vẫn xảy ra ở yêu cầu đang dở, giả định nào trong kế hoạch quay lui có thể sai?
6. Tại sao hết thời gian quan sát tối thiểu chưa tự động cho phép mở rộng, dù dashboard chưa báo sự cố?

## Đáp án gợi ý câu hỏi tự kiểm tra

<details>
<summary>Mở đáp án Câu 1–6 sau khi tự trả lời</summary>

1. **Pilot có thiên lệch chọn mẫu:** Khách hàng thân thiết có thể nhiều kinh nghiệm hoặc được hỗ trợ tốt hơn. Chênh lệch quan sát có thể do đặc điểm sẵn có; muốn kết luận nhân quả cần thiết kế so sánh phù hợp, chẳng hạn phân nhóm ngẫu nhiên và phân tích theo kế hoạch.
2. **Gán nhóm là quyết định phân phối một nhánh; phơi nhiễm là thực sự gặp hành vi liên quan.** Chỉ ghi lúc hoàn tất bỏ mất người bị chặn hoặc bỏ cuộc, làm mẫu số và tỷ lệ thành công trông đẹp hơn thực tế.
3. **Các phiên trong một tổ chức có thể tương quan:** Cùng dữ liệu, chính sách và cách dùng. Coi hàng nghìn phiên là hàng nghìn lần ngẫu nhiên độc lập có thể đánh giá quá cao độ chắc chắn; phân tích cần xét đơn vị tổ chức đã chọn.
4. **Đó là 90% của tập đủ điều kiện.** Cần quyết định kết thúc đối chứng và kiểm tra phạm vi thực tế trước khi gọi 100%; thông báo ra mắt rộng không thay thế quyết định này.
5. **Có thể đã nhầm tắt cấp mới với dừng toàn bộ xử lý hoặc phục hồi dữ liệu.** Yêu cầu cũ giữ phiên bản v2 hoặc chưa nhận cấu hình mới; cần điều khiển ngắt hành vi nguy hiểm và runbook cho trạng thái đang dở, không chỉ đổi release flag.
6. **Thời gian chỉ là một điều kiện:** Có thể chưa đủ lượng hoạt động, thiếu chu kỳ quan trọng hoặc mất sự kiện nên dashboard im lặng. Phải kiểm tra cả chất lượng dữ liệu, an toàn, bằng chứng giá trị phù hợp vòng và năng lực vận hành trước khi mở.

</details>

## Checklist trước khi xuất bản

- [ ] Hợp đồng ghi rõ giả thuyết giá trị, chủ quyết định, người thao tác và người được ngắt khẩn cấp.
- [ ] Phạm vi ghi đủ điều kiện, mẫu số của tỷ lệ, đơn vị phân nhóm và nhóm ngoại lệ; pilot không bị trộn vào mẫu ngẫu nhiên.
- [ ] Khóa và quy tắc bucket ổn định; kiểm thử tăng tỷ lệ không chuyển nhóm đã bật và không vô tình bật đối chứng.
- [ ] Lệnh ngắt và kiểm soát quyền được kiểm tra trước pilot hoặc tỷ lệ; thử cả đường gọi trực tiếp phía máy chủ.
- [ ] Hành vi bật, tắt, thiếu cấu hình và phiên bản ứng dụng không tương thích đều có kết quả an toàn đã kiểm chứng.
- [ ] Sự kiện nối được nhóm, phơi nhiễm, phiên công việc và kết quả; có khử trùng, kiểm tra mất sự kiện và cửa sổ chốt dữ liệu.
- [ ] Chỉ số giá trị, rào chắn và chẩn đoán có tử số, mẫu số, đơn vị chênh lệch; cách phân tích xét đúng đơn vị ngẫu nhiên hóa.
- [ ] Mỗi vòng có thời gian, lượng hoạt động, giới hạn tải thực tế và bốn cổng; quy định giữ nguyên khi bằng chứng còn thiếu.
- [ ] Runbook phân biệt cấp mới, thao tác đang dở, mã và dữ liệu; đã diễn tập ngắt, đo độ trễ và xác nhận phục hồi thực tế.
- [ ] Nhật ký có cấu hình cũ/mới, người duyệt và căn cứ; có điều kiện kết thúc đối chứng, ngày xem xét và điều kiện dọn flag.

## Tài liệu tham khảo

1. [LaunchDarkly — Percentage rollouts](https://launchdarkly.com/docs/home/releases/percentage-rollouts). Tra cách phân phối theo bucket và tác động của thay đổi tỷ lệ lên nhóm đã gán; số bucket cụ thể của nền tảng không phải quy ước 0–9.999 dùng để học trong bài.
2. [OpenFeature Specification — Evaluation Context](https://openfeature.dev/specification/sections/evaluation-context/). Tra `targeting key` và các thuộc tính ngữ cảnh phục vụ đánh giá flag; dùng để thống nhất định danh và đầu vào đánh giá với kỹ thuật.
3. [Google SRE Workbook — Canarying Releases](https://sre.google/workbook/canarying-releases/). Tra cách giới hạn phạm vi phát hành, đánh giá tín hiệu so với nhóm nền và tổ chức quyết định tiếp tục hoặc dừng; áp dụng cho cổng an toàn, không coi canary tự chứng minh giá trị sản phẩm.
