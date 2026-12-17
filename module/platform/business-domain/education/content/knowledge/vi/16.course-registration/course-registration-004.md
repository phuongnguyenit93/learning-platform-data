# Giữ chỗ tạm thời và điều kiện hết hạn

> **Trọng tâm bài học:** Đặc tả quyền tạm thời đối với suất lớp học phần, từ lúc cấp đến xác nhận, trả chỗ, thu hồi hoặc hết hạn. **Nguyên tắc cốt lõi:** Một suất chỉ có một quyền chiếm dụng hợp lệ tại một thời điểm; hiệu lực giữ chỗ phải được quyết định theo hạn và chính sách học vụ áp dụng, không theo đồng hồ giao diện hay độ trễ cập nhật trạng thái.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt quyền giữ một suất học trong thời gian ngắn với kết quả đăng ký học phần chính thức.
- Xác định thời điểm bắt đầu, thời điểm hết hạn và các nguyên nhân giải phóng chỗ.
- Đặc tả cách xử lý khi xác nhận đăng ký đồng thời với hết hạn hoặc khi nhiều sinh viên tranh suất cuối.
- Kết nối giữ chỗ với điều kiện tiên quyết, tải học tập, trùng lịch, danh sách chờ và chương trình áp dụng cho từng khóa.
- Viết tiêu chí chấp nhận có thể kiểm chứng, gắn với cơ sở đào tạo và phiên bản chính sách cụ thể.

Trọng tâm là nghiệp vụ đào tạo. Những cấu trúc dữ liệu và ví dụ giao dịch dưới đây chỉ làm rõ quyền học, quyền giữ chỗ và trách nhiệm của các bên; bài không hướng dẫn lựa chọn công nghệ khóa hay thiết kế hệ thống phân tán.

## 1. Giữ chỗ tạo ra quyền gì?

Trong một đợt đăng ký, nhiều sinh viên có thể cùng nhìn thấy một lớp học phần còn một suất. Nếu hệ thống chỉ kiểm tra sĩ số ở màn hình đầu rồi chờ người học hoàn tất các bước sau, cùng một suất có thể bị hứa cho nhiều người.

**Giữ chỗ tạm thời** là việc cơ sở đào tạo dành một suất thuộc một lớp học phần cho một sinh viên đến một hạn xác định. Trong thời gian đó, suất này không được cấp cho người khác, trừ trường hợp thu hồi được chính sách cho phép.

Giữ chỗ phục vụ những bước có thời gian xử lý hữu hạn, chẳng hạn kiểm tra lựa chọn và xác nhận đăng ký. Nó không mặc nhiên tạo ra:

- Quyền dự học hoặc quyền có tên trong danh sách thi.
- Kết quả hoàn thành học phần hay tín chỉ tích lũy.
- Một lần thi.
- Nghĩa vụ học phí đã phát sinh, nếu chính sách học phí chưa quy định sự kiện phát sinh.
- Quyền giữ suất vô thời hạn chỉ vì sinh viên vẫn đang mở trang đăng ký.

### 1.1. Những đối tượng cần tách rõ

| Đối tượng | Ý nghĩa trong nghiệp vụ |
|---|---|
| Học phần | Đơn vị kiến thức của chương trình, ví dụ Cấu trúc dữ liệu, 3 tín chỉ |
| Lớp học phần | Một lần tổ chức giảng dạy học phần trong một kỳ, có mã lớp, lịch, giảng viên và giới hạn sĩ số |
| Kỳ học | Khoảng tổ chức đào tạo, ví dụ HK1 năm học 2027–2028; không đồng nghĩa với đợt đăng ký |
| Đợt đăng ký | Khoảng thời gian tiếp nhận đăng ký cho nhóm sinh viên và kỳ học được quy định |
| Lần đăng ký học phần | Hồ sơ ghi nhận việc một sinh viên đăng ký một học phần/lớp học phần; có mã riêng và kết quả xử lý |
| Bản ghi giữ chỗ | Quyền tạm thời đối với một suất của lớp, có hạn và lý do kết thúc riêng |
| Lần thi | Một lần sinh viên dự đánh giá theo quy định khảo thí; không được tạo chỉ vì giữ chỗ hoặc đăng ký lại |

Một yêu cầu gửi lại do mạng chậm không nhất thiết là lần đăng ký mới. Ngược lại, sinh viên đăng ký học lại ở kỳ sau có thể có lần đăng ký mới, dù vẫn là cùng học phần.

Bản ghi giữ chỗ nên liên kết với hồ sơ lần đăng ký đang chờ xác nhận. Khi xác nhận thành công, hồ sơ đó trở thành đăng ký chính thức; không tạo thêm một đăng ký chính thức khác chỉ vì thao tác xác nhận được gửi lại.

### 1.2. Ba cách hiển thị dễ gây hiểu nhầm

| Hiển thị | Cách hiểu đúng cần truyền đạt |
|---|---|
| “Còn 1 suất” | Tình trạng tại thời điểm xem; chưa bảo đảm người xem sẽ nhận được suất |
| “Đang giữ chỗ đến 09:10” | Sinh viên đang có quyền tạm thời, phải hoàn thành xác nhận trước hạn |
| “Đã đăng ký thành công” | Hệ thống đã xác nhận kết quả đăng ký, không còn chỉ là giữ chỗ |

Nút được bấm, đồng hồ đếm ngược về 0 hay thông báo đang xử lý đều không phải bằng chứng cuối cùng của kết quả đăng ký.

## 2. Bối cảnh thực hành và phiên bản chính sách

Toàn bộ tên cơ sở, mã lớp, thời điểm và quy tắc trong bài là **giả định để học**, không phải quy định áp dụng chung cho các trường.

Cơ sở đào tạo giả định **Đại học Hòa Minh**, mã HM, công bố bộ quy tắc sau:

| Thành phần | Giá trị dùng trong ví dụ |
|---|---|
| Chương trình áp dụng | CT-CNTT-K2026, phiên bản 1, dành cho khóa K2026 |
| Kỳ học | HK1 năm học 2027–2028 |
| Chính sách đăng ký | HM-DKHP-2027.1, áp dụng cho đợt DK-01 của kỳ trên |
| Thời gian đăng ký trong tình huống | Ngày 05/08/2027, từ 08:00 đến trước 10:00, múi giờ Asia/Ho_Chi_Minh |
| Thời hạn giữ chỗ tự đăng ký | Tối đa 10 phút |
| Thời hạn nhận suất từ danh sách chờ | Tối đa 5 phút kể từ khi cấp lời mời có giữ chỗ |
| Mốc kết thúc chung | Không giữ chỗ hoặc xác nhận sau khi đợt đóng; mọi hạn giữ chỗ bị chặn bởi 10:00 |
| Giới hạn tải học tập của nhóm sinh viên trong ví dụ | 18 tín chỉ/kỳ |
| Điều kiện với lịch | Không trùng buổi học thuộc các tuần có giao nhau; thời gian liền kề không bị coi là trùng trong ví dụ |
| Giới hạn đăng ký trùng | Không có đồng thời nhiều đăng ký/giữ chỗ cùng học phần trong kỳ, kể cả lớp khác |
| Thứ tự danh sách chờ | Theo thời điểm vào hàng chờ được hệ thống ghi nhận; cùng thời điểm dùng số thứ tự do hệ thống cấp |
| Phí và thanh toán | Giữ chỗ không thu tiền; xác nhận học phần không đòi hỏi thanh toán trong luồng minh họa |

HM còn quy định:

1. Chỉ cấp giữ chỗ sau khi đã kiểm tra điều kiện học vụ ban đầu.
2. Khi giữ chỗ, hệ thống đồng thời dành tải tín chỉ và khung lịch của sinh viên để ngăn các lựa chọn đồng thời vượt tải hoặc trùng lịch.
3. Trước khi xác nhận, hệ thống kiểm tra lại các điều kiện có thể thay đổi.
4. Không gia hạn tự động khi tải lại trang, đổi thiết bị hoặc gửi lại cùng yêu cầu.
5. Lớp đã có hàng chờ phải ưu tiên người đủ điều kiện trong hàng chờ trước người đăng ký mới.
6. Hết hạn một lời mời từ hàng chờ thì mục chờ đó kết thúc. Sinh viên muốn tiếp tục phải vào lại cuối hàng nếu đợt vẫn mở.

Ở cơ sở thực tế, BA cần xác minh những quy tắc này với đơn vị quản lý đào tạo. Không lấy thời hạn 10 phút, giới hạn 18 tín chỉ hay thứ tự hàng chờ của ví dụ làm quy định mặc định.

### 2.1. Phiên bản chương trình và phiên bản chính sách khác nhau

- **Phiên bản chương trình** trả lời sinh viên phải theo cấu trúc học phần, điều kiện tiên quyết và quy tắc tương đương nào.
- **Phiên bản chính sách đăng ký** trả lời ai được đăng ký trong đợt này, giữ chỗ bao lâu, khi nào đóng và xử lý hàng chờ thế nào.
- **Hồ sơ học vụ chính thức** cung cấp dữ kiện của sinh viên, như điểm đã chốt, quyết định công nhận tín chỉ và tình trạng học tập.

Không dùng chương trình mới nhất của khóa sau để kiểm tra một sinh viên K2026 chỉ vì dữ liệu mới hơn.

Bản ghi giữ chỗ cần lưu phiên bản chính sách đã áp dụng và tham chiếu chương trình của sinh viên. Nếu nhà trường ban hành sửa đổi khẩn cấp, quyết định phải nêu có ảnh hưởng đến giữ chỗ đang tồn tại hay không. Không âm thầm tính lại hạn theo cấu hình mới.

## 3. Vòng đời một bản ghi giữ chỗ

Một mô hình trạng thái nghiệp vụ có thể dùng:

```mermaid
stateDiagram-v2
    [*] --> HIEU_LUC: Cấp giữ chỗ thành công
    HIEU_LUC --> DA_XAC_NHAN: Xác nhận đăng ký hợp lệ
    HIEU_LUC --> HET_HAN: Đến hạn mà chưa xác nhận
    HIEU_LUC --> DA_TRA_CHO: Sinh viên chủ động trả chỗ
    HIEU_LUC --> BI_THU_HOI: Cơ sở đào tạo thu hồi có căn cứ
```

Trong bài, các mã tương ứng là ACTIVE, CONFIRMED, EXPIRED, RELEASED và REVOKED.

| Trạng thái kết thúc | Ý nghĩa | Tác động đến suất học |
|---|---|---|
| CONFIRMED | Quyền tạm thời được chuyển thành đăng ký chính thức | Suất vẫn được sử dụng, chỉ đổi loại quyền chiếm suất |
| EXPIRED | Đã đến hạn mà chưa xác nhận hợp lệ | Không còn chiếm suất dưới hình thức giữ chỗ |
| RELEASED | Sinh viên trả chỗ trước hạn | Giải phóng suất theo luồng trả chỗ |
| REVOKED | Nhà trường chấm dứt giữ chỗ theo căn cứ có thẩm quyền | Giải phóng suất; lưu riêng lý do và người quyết định |

Một giữ chỗ đã kết thúc không trở lại ACTIVE. Nếu đủ điều kiện đăng ký lại, hệ thống tạo giữ chỗ mới với mã, thời điểm và hạn mới.

**Không dùng EXPIRED để che mọi thất bại.** Bị hủy lớp, bị thu hồi do điều chỉnh lịch, bị từ chối vì không còn đủ điều kiện và tự trả chỗ là các nguyên nhân khác nhau, cần được phân biệt để giải thích và xử lý khiếu nại.

### 3.1. Trạng thái giữ chỗ không thay thế trạng thái lần đăng ký

Ví dụ, hồ sơ lần đăng ký RG-102 có thể đi qua:

```text
PENDING_CONFIRMATION
  → CONFIRMED
hoặc
  → NOT_COMPLETED, reason = HOLD_EXPIRED
```

Bản ghi giữ chỗ H-102 đi từ ACTIVE sang EXPIRED trong nhánh thứ hai. Hai bản ghi cùng kể về một quá trình nhưng có trách nhiệm khác nhau.

Sau khi RG-102 đã CONFIRMED, sinh viên muốn bỏ lớp phải dùng nghiệp vụ hủy/rút đăng ký phù hợp. Không “trả giữ chỗ” để bỏ một đăng ký chính thức, vì thời hạn rút học phần và nghĩa vụ học phí có thể khác hoàn toàn.

### 3.2. Hiệu lực nghiệp vụ không phụ thuộc việc dọn dữ liệu

Tại thời điểm t, giữ chỗ có hiệu lực khi đồng thời:

```text
state = ACTIVE
và t < expires_at
và chưa có quyết định thu hồi đã có hiệu lực.
```

Nếu đến 09:10 mà tác vụ cập nhật trạng thái chỉ chạy lúc 09:10:20, giữ chỗ vẫn đã hết hiệu lực từ 09:10. Không được cho xác nhận muộn chỉ vì bản ghi chưa đổi chữ ACTIVE.

Các chức năng tính chỗ trống, xác nhận và cấp suất tiếp theo phải cùng hiểu quy tắc này. Việc ghi nhận EXPIRED muộn cần lưu được cả thời điểm hết hiệu lực lẫn thời điểm xử lý thực tế.

## 4. Định nghĩa hạn giữ chỗ cho rõ

### 4.1. Thời điểm bắt đầu

Trong HM-DKHP-2027.1:

- Đồng hồ giữ chỗ bắt đầu khi việc cấp suất được hệ thống xác lập thành công.
- Thời gian xếp hàng xử lý yêu cầu trước đó chưa phải thời gian được giữ suất.
- Thời gian hiển thị trang hoặc bấm “đăng ký” không quyết định thời điểm bắt đầu.
- Nếu chưa cấp được suất, hệ thống không được hiển thị “đang giữ chỗ”.

Hai dữ kiện cần có là created_at và expires_at. Chỉ lưu “10 phút” rồi tính lại từ lúc người dùng mở màn hình sẽ dẫn đến gia hạn ngoài ý muốn.

### 4.2. Công thức hạn

Với giữ chỗ tự đăng ký:

```text
expires_at = min(created_at + 10 phút, thời điểm đóng đợt)
```

Với lời mời có giữ chỗ từ danh sách chờ:

```text
expires_at = min(offer_created_at + 5 phút, thời điểm đóng đợt)
```

Ví dụ độc lập:

| Tình huống | Thời điểm cấp | Hạn cuối |
|---|---|---|
| Tự đăng ký giữa đợt | 09:00 | 09:10 |
| Tự đăng ký sát đóng đợt | 09:58 | 10:00, chỉ được 2 phút |
| Cấp lời mời từ hàng chờ | 09:10:02 | 09:15:02 |
| Cấp lời mời sát đóng đợt | 09:58 | 10:00, chỉ được 2 phút |

Yêu cầu đến lúc 10:00 không được cấp giữ chỗ mới. Ví dụ không có thời gian ân hạn.

### 4.3. Quy ước tại đúng thời điểm hết hạn

HM chọn khoảng hiệu lực **bao gồm lúc bắt đầu, không bao gồm lúc hết hạn**:

```text
created_at ≤ decision_at < expires_at
```

decision_at là thời điểm hệ thống có thẩm quyền chốt quyết định xác nhận trong bước phân xử cuối cùng. Đây không phải đồng hồ thiết bị của sinh viên hoặc thời điểm yêu cầu vừa vào hàng đợi.

Vì vậy, với expires_at = 09:10:00:

- Quyết định xác nhận lúc 09:09:59 có thể thành công nếu các điều kiện khác đạt.
- Quyết định lúc 09:10:00 không còn hợp lệ.
- Sinh viên bấm lúc 09:09:58 nhưng hệ thống chỉ phân xử lúc 09:10:01 thì không được xác nhận theo phiên bản chính sách này.

Một cơ sở khác có thể chọn mốc tiếp nhận yêu cầu thay vì mốc phân xử. Khi đó phải đặc tả cơ chế chứng minh thời điểm tiếp nhận và cách ngăn hai quyền cùng chiếm suất. Không trộn hai cách trong cùng một đợt.

### 4.4. Sự cố và gia hạn

Trong ví dụ, sự cố mạng cá nhân không tự động kéo dài giữ chỗ. Lỗi hệ thống diện rộng cũng không khiến từng bộ phận tự cộng thêm phút.

Nếu HM quyết định gia hạn do sự cố, cần có quyết định riêng nêu:

- Nhóm sinh viên, lớp và khoảng thời gian bị ảnh hưởng.
- Giữ chỗ đang hiệu lực, đã hết hạn hay cả hai nhóm có được xem xét.
- Hạn mới và có đổi thời điểm đóng đợt hay không.
- Cách xử lý suất đã cấp cho sinh viên khác.
- Người phê duyệt và thông báo chính thức.

Không “hồi sinh” giữ chỗ đã hết hạn nếu suất đã thuộc về người khác. Một quyết định hỗ trợ có thể cho sinh viên vào hàng chờ ưu tiên theo quy tắc được phê duyệt, nhưng phải đánh giá tác động công bằng trước khi áp dụng.

## 5. Sĩ số và các bất biến nghiệp vụ

Với một lớp có một quỹ suất chung như trong ví dụ:

```text
Chỗ có thể cấp ngay
= Sĩ số tối đa
- Số đăng ký chính thức đang chiếm suất
- Số giữ chỗ còn hiệu lực
```

Đây là công thức nghiệp vụ, không phải ba phép đọc tách rời rồi tin rằng số liệu vẫn đúng khi ghi kết quả.

### 5.1. Chuyển giữ chỗ thành đăng ký không tiêu thụ thêm suất

Lớp có sĩ số tối đa 40, gồm 39 đăng ký chính thức và 1 giữ chỗ hiệu lực:

```text
Trước xác nhận: 39 chính thức + 1 giữ chỗ = 40
Sau xác nhận:   40 chính thức + 0 giữ chỗ = 40
```

Nếu tăng số chính thức nhưng không kết thúc giữ chỗ tương ứng, hệ thống sẽ tính thành 41. Nếu kết thúc giữ chỗ rồi để hở một khoảng trước khi xác nhận, suất có thể bị cấp cho người khác.

Yêu cầu nghiệp vụ là **chuyển quyền chiếm suất như một kết quả thống nhất**, không tạo thời điểm mà cùng một suất vừa trống vừa đang được xác nhận.

### 5.2. Những điều luôn phải đúng

1. Tổng quyền chiếm suất còn hiệu lực không vượt quỹ suất được phép cấp.
2. Một giữ chỗ chỉ được xác nhận một lần và chỉ bởi sinh viên sở hữu hoặc người được ủy quyền hợp lệ.
3. Không tồn tại hai kết quả cuối cùng mâu thuẫn cho cùng một giữ chỗ.
4. Giữ chỗ đã hết hạn không thể dùng để xác nhận, dù màn hình chưa cập nhật.
5. Xác nhận thành công không đồng thời phát sinh một thao tác giải phóng cùng suất cho hàng chờ.
6. Gửi lại cùng yêu cầu không tạo thêm suất, giữ chỗ, tải tín chỉ hoặc đăng ký.
7. Theo chính sách HM, một sinh viên không đồng thời có nhiều quyền giữ/đăng ký cùng học phần trong kỳ.
8. Tải học tập và khung lịch của các giữ chỗ hiệu lực phải được xét cùng đăng ký chính thức khi kiểm tra lựa chọn mới.

Với chỉ tiêu dành riêng cho từng khoa, khóa hoặc đối tượng ưu tiên, không dùng công thức quỹ chung một cách máy móc. Cần bổ sung quy tắc sinh viên thuộc quỹ nào, có được chuyển quỹ và ai được phép giải phóng chỉ tiêu dành riêng.

### 5.3. Bộ lớp liên kết

Một học phần có thể yêu cầu đăng ký cả lớp lý thuyết và lớp thực hành. Khi chính sách bắt buộc đăng ký theo bộ, giữ được lý thuyết nhưng không có thực hành chưa tạo ra lựa chọn hợp lệ.

BA cần xác định đơn vị giữ chỗ là từng lớp độc lập hay cả bộ. Nếu là cả bộ, việc cấp, xác nhận và hết hạn phải giải quyết toàn bộ các suất liên quan theo một kết quả; tránh để sinh viên mất một nửa bộ nhưng vẫn bị tính đủ tải hoặc học phí.

## 6. Điều kiện học vụ cần kiểm tra ở hai thời điểm

Giữ được một suất không phải quyền bỏ qua các điều kiện học vụ.

| Nhóm điều kiện | Khi cấp giữ chỗ | Trước khi xác nhận |
|---|---|---|
| Đúng đợt, đúng khóa và tình trạng sinh viên | Kiểm tra quyền tham gia | Kiểm tra đợt còn mở và quyền chưa bị thay đổi |
| Điều kiện tiên quyết | Đối chiếu chương trình áp dụng, điểm/tín chỉ chính thức | Kiểm tra lại nếu hồ sơ có thể đã thay đổi |
| Trùng đăng ký cùng học phần | Xét đăng ký chính thức và giữ chỗ hiệu lực | Bảo đảm không xuất hiện quyền trùng từ thao tác đồng thời |
| Tải học tập | Cộng đăng ký chính thức, giữ chỗ hiệu lực và lựa chọn mới | Chuyển tải đã dành sang tải chính thức, không cộng hai lần |
| Trùng lịch | Xét lịch cụ thể theo tuần, ngày, giờ và thành phần bắt buộc | Đối chiếu lịch lớp và các lựa chọn đang hiệu lực mới nhất |
| Tình trạng lớp | Lớp được phép nhận đăng ký và còn suất đúng quỹ | Lớp chưa bị hủy, dừng nhận hoặc thay đổi làm mất điều kiện |
| Chặn đăng ký do học vụ hoặc tài chính | Theo đúng chính sách cơ sở và thời điểm có hiệu lực | Kiểm tra lại điều kiện chặn nếu được phép thay đổi |

Không nhất thiết tính lại mọi dữ kiện bằng cùng một cách ở cả hai bước. Điều quan trọng là đặc tả dữ kiện nào được cố định theo phiên bản và dữ kiện nào phải lấy kết quả chính thức mới nhất.

### 6.1. Tiên quyết, phúc khảo và công nhận tín chỉ

Giả sử CT-CNTT-K2026 v1 quy định Cấu trúc dữ liệu cần đạt Nhập môn lập trình:

- Điểm Nhập môn lập trình đang chờ phúc khảo chưa được coi là đã đạt nếu chính sách HM chỉ chấp nhận kết quả chính thức.
- Khi quyết định phúc khảo đã có hiệu lực và kết quả đạt được cập nhật chính thức, lần kiểm tra sau có thể sử dụng kết quả đó.
- Hồ sơ đề nghị công nhận tín chỉ đang chờ duyệt không thay thế quyết định công nhận.
- Một quyết định công nhận phải ánh xạ đúng học phần hoặc điều kiện tương đương trong chương trình của K2026; không chỉ so tên học phần.
- Nếu một kết quả tiên quyết bị đính chính từ đạt thành không đạt trước xác nhận, giữ chỗ không bảo vệ quyền xác nhận. Hệ thống từ chối, kết thúc giữ chỗ theo lý do học vụ và giải phóng tài nguyên liên quan.

Trong tình huống cuối, HM ghi REVOKED với lý do mất điều kiện tiên quyết, không ghi EXPIRED nếu thời hạn vẫn còn.

### 6.2. Học lại và lần thi

Một lần đăng ký học lại phải được đánh dấu mục đích theo chính sách HM. Các thông tin cần kiểm tra gồm học phần đã đạt hay chưa, có được học cải thiện không và có hạn chế số lần đăng ký không.

Giữ chỗ cho lần học lại vẫn:

- Chiếm một suất và tải học tập theo quy tắc của đợt.
- Phải thỏa điều kiện lịch.
- Có hạn riêng.
- Không sửa hoặc xóa kết quả của lần đăng ký trước.
- Không tự tạo lần thi mới.

Đăng ký thi lại không học lại, nếu cơ sở cho phép, là một nghiệp vụ khác. Không áp quy tắc giữ suất lớp học cho suất phòng thi mà chưa có chính sách khảo thí tương ứng.

### 6.3. Thay đổi lịch khi đang giữ chỗ

Nếu lớp đổi lịch và tạo xung đột mới, không thể yêu cầu sinh viên chịu một lựa chọn khác với lựa chọn họ đã giữ mà không thông báo.

HM quy định trong ví dụ: lớp bị thay đổi lịch theo cách làm giữ chỗ mất điều kiện thì giữ chỗ bị thu hồi, lưu lý do “đổi lịch gây xung đột” và thông báo cho sinh viên. Việc xử lý các sinh viên đã đăng ký chính thức thuộc một luồng điều chỉnh lớp khác, không được dùng cùng thao tác thu hồi giữ chỗ.

## 7. Luồng cấp, xác nhận và giải phóng chỗ

### 7.1. Cấp giữ chỗ tự đăng ký

1. Sinh viên chọn lớp học phần cho đúng kỳ và gửi yêu cầu.
2. Hệ thống nhận diện sinh viên, đợt, mục đích đăng ký và mã yêu cầu để nhận biết gửi lại.
3. Kiểm tra quyền tham gia và các điều kiện học vụ ban đầu.
4. Phân xử suất theo sĩ số và quy tắc ưu tiên hàng chờ.
5. Nếu đủ điều kiện, xác lập giữ chỗ, tải tín chỉ và khung lịch tương ứng.
6. Trả mã giữ chỗ, hạn cụ thể và trạng thái “chờ xác nhận”.
7. Nếu không được cấp, trả lý do rõ ràng; chỉ thêm vào danh sách chờ khi sinh viên đã chọn hoặc được chính sách cho phép.

Màn hình “đang xử lý” không được xem là bước 5 đã thành công.

### 7.2. Xác nhận

Sinh viên xác nhận bằng đúng mã giữ chỗ. Tại bước phân xử cuối:

- Xác minh quyền sở hữu và trạng thái hiện tại.
- Kiểm tra chưa đến hạn và đợt vẫn mở.
- Kiểm tra lại điều kiện học vụ có thể thay đổi.
- Chuyển giữ chỗ thành đăng ký chính thức cùng việc chuyển tải và quyền sử dụng lịch.
- Lưu kết quả để yêu cầu gửi lại trả về cùng kết quả.

Nếu phản hồi đầu tiên bị mất nhưng đăng ký đã thành công, yêu cầu xác nhận lại phải trả “đã đăng ký” cùng mã đăng ký cũ. Không báo thất bại chỉ vì giữ chỗ không còn ACTIVE, cũng không tạo thêm đăng ký.

### 7.3. Hết hạn

Khi đến hạn mà chưa có kết quả xác nhận thành công:

1. Giữ chỗ mất hiệu lực tại expires_at.
2. Kết thúc hồ sơ chờ xác nhận với lý do phù hợp.
3. Giải phóng suất, tải tín chỉ và khung lịch đã dành.
4. Thực hiện phân bổ tiếp theo cho danh sách chờ nếu đợt vẫn mở.
5. Cập nhật trạng thái hiển thị và gửi thông báo theo quy định.

Thông báo đến chậm không làm thay đổi mốc mất hiệu lực. Không phụ thuộc vào việc sinh viên đã đọc thông báo hay chưa.

### 7.4. Chủ động trả chỗ

Sinh viên có thể trả giữ chỗ trước hạn. Nếu đúng lúc đó một yêu cầu xác nhận cũng đang xử lý, hệ thống chỉ chốt một kết quả:

- Trả chỗ thắng: không có đăng ký chính thức.
- Xác nhận thắng: thao tác trả giữ chỗ nhận lại kết quả đã xác nhận; muốn bỏ lớp phải dùng quy trình hủy/rút đăng ký.

Không được vừa hiển thị trả chỗ thành công vừa để lại đăng ký chính thức mà không giải thích.

## 8. Tranh suất cuối, hàng chờ và thứ tự phân xử

### 8.1. Hai sinh viên cùng thấy còn một suất

Lớp CTDL-01 có 40 suất, 39 đăng ký chính thức và chưa có giữ chỗ:

- An và Bình cùng xem màn hình “còn 1”.
- Chỉ một yêu cầu được cấp giữ chỗ cho suất đó.
- Người còn lại nhận kết quả hết suất hoặc lựa chọn tham gia hàng chờ.
- Không dùng thời điểm tải trang để quyết định ai được ưu tiên.

BA cần đặc tả nguyên tắc phân xử và dấu vết chứng minh kết quả. Câu “ai bấm trước được trước” chưa đủ nếu không định nghĩa cách hệ thống ghi nhận và phân xử yêu cầu.

### 8.2. Hết hạn và xác nhận cùng lúc

Hai việc cạnh tranh là:

```text
A: Xác nhận giữ chỗ H
B: Kết thúc H vì hết hạn và cấp suất tiếp theo
```

Kết quả hợp lệ chỉ có một trong hai:

- A được chốt trước hạn: H thành CONFIRMED, B không giải phóng suất của H.
- H đã đến hạn trước khi A được chốt: A thất bại, B có thể cấp tiếp theo chính sách.

Không có kết quả hợp lệ kiểu “An đã đăng ký, Bình cũng được giữ cùng suất”.

Tác vụ hết hạn chạy lại phải nhận biết H đã kết thúc. Một sự kiện hết hạn cũ đến sau kết quả xác nhận không được xóa đăng ký thành công.

### 8.3. Một sinh viên thao tác ở nhiều tab

Hai tab của An cùng xin giữ chỗ ở CTDL-01 và CTDL-02. Theo HM-DKHP-2027.1, chỉ được có một quyền cho cùng học phần trong kỳ:

- Nếu CTDL-01 được cấp trước, yêu cầu CTDL-02 bị từ chối vì đã có giữ chỗ cùng học phần.
- Trả chỗ ở CTDL-01 không bảo đảm còn suất tại CTDL-02.
- Nếu cần đổi lớp mà không muốn mất suất cũ, HM phải đặc tả riêng giao dịch đổi lớp. Không ngầm cho hai giữ chỗ rồi mong một cái tự hết hạn.

Với hai học phần khác nhau, vẫn cần phân xử đồng thời tải tín chỉ và lịch. Hai yêu cầu mỗi cái riêng lẻ đều hợp lệ có thể cộng lại thành vượt 18 tín chỉ.

### 8.4. Hàng chờ không phải giữ chỗ

Có tên trong hàng chờ chỉ tạo quyền được xét theo thứ tự, chưa chiếm suất.

Khi có suất:

1. Xét người đầu hàng theo quy tắc HM.
2. Kiểm tra lại đủ điều kiện, vì trong thời gian chờ sinh viên có thể đã đăng ký lớp khác hoặc vượt tải.
3. Nếu không đủ điều kiện, kết thúc mục chờ với lý do, ghi dấu vết và xét tiếp người sau.
4. Nếu đủ điều kiện, cấp lời mời kèm giữ chỗ tối đa 5 phút và dành tải/lịch tương ứng.
5. Sinh viên xác nhận trong hạn thì chuyển sang đăng ký chính thức.
6. Hết hạn lời mời thì giải phóng và xét tiếp.

Trong ví dụ, hệ thống công bố lời mời trên cổng sinh viên đồng thời ghi nhận giữ chỗ. Email hoặc tin nhắn chỉ là kênh báo thêm. Gửi email thất bại không tự gia hạn; cần hiển thị rõ điều này khi sinh viên tham gia hàng chờ.

HM chọn chính sách ưu tiên hàng chờ. Vì vậy, khoảng trễ giữa lúc suất hết hạn và lúc tạo lời mời mới không cho phép sinh viên mới chen vào lấy suất. “Đã hết hiệu lực” và “được phép cấp tự do” là hai điều cần tách khi còn nghĩa vụ với hàng chờ.

## 9. Dữ liệu tối thiểu và dấu vết cần giữ

| Nhóm | Dữ liệu cần có | Mục đích |
|---|---|---|
| Định danh | Mã giữ chỗ, sinh viên, học phần, lớp, kỳ, đợt, mã lần đăng ký chờ | Tránh nhầm giữa các lần và các lớp |
| Thời gian | created_at, expires_at, decision_at hoặc ended_at, processed_at | Phân biệt thời điểm có hiệu lực với thời điểm hệ thống xử lý |
| Chính sách | Mã cơ sở, phiên bản đăng ký, chương trình/khóa áp dụng, quy tắc ưu tiên | Giải thích vì sao sinh viên có hạn và điều kiện này |
| Kết quả | Trạng thái, lý do kết thúc, mã đăng ký chính thức nếu có | Theo dõi chuyển quyền và khiếu nại |
| Quyền chiếm tài nguyên | Quỹ suất, tín chỉ đã dành, các thành phần lịch hoặc bộ lớp | Tránh giải phóng thiếu hoặc tính trùng |
| Chống xử lý lặp | Mã yêu cầu nghiệp vụ và kết quả đã chốt | Gửi lại không tạo thêm quyền |
| Nguồn và thẩm quyền | Tự đăng ký/hàng chờ/cán bộ, người xử lý, quyết định ngoại lệ nếu có | Xác định trách nhiệm và căn cứ |

Dấu vết quyết định tiên quyết nên tham chiếu kết quả hoặc quyết định học vụ đã dùng. Không chỉ lưu “kiểm tra đạt” rồi mất khả năng giải thích sau khi điểm bị điều chỉnh.

Thông tin hiển thị cho sinh viên cần tối thiểu:

- Mã lớp và học phần.
- Hạn giữ chỗ bằng thời gian cụ thể có múi giờ phù hợp.
- Đang giữ chỗ hay đã đăng ký.
- Việc còn phải làm để xác nhận.
- Lý do khi không thể hoàn tất và hướng xử lý tiếp theo.

Nhật ký vận hành chỉ cung cấp cho người có nhiệm vụ. Không để sinh viên xem mã hoặc thông tin học vụ của người đang nhận suất trước họ.

## 10. Sản phẩm mẫu: Hồ sơ quyết định giữ chỗ đầu-cuối

Dữ kiện chung: CTDL-01 có 40 suất, 39 sinh viên đã đăng ký. An được cấp H-A lúc 09:00:00, hạn 09:10:00. Bình vào hàng chờ lúc 09:01:00. Không có thay đổi học vụ khác.

Áp dụng ngày, kỳ, cơ sở HM, chương trình CT-CNTT-K2026 v1 và HM-DKHP-2027.1 tại mục 2. CTDL là học phần 3 tín chỉ; An và Bình mỗi người có 12 tín chỉ chính thức, không có giữ chỗ khác, đã đạt tiên quyết bằng kết quả chính thức và không trùng lịch. H-A liên kết hồ sơ lần đăng ký RG-A đang chờ xác nhận; nếu Bình nhận lời mời thì tạo H-B liên kết hồ sơ RG-B. Các mã này là dữ liệu giả định để truy vết, không phải mã lần thi.

### Nhánh A: An xác nhận kịp

| Mốc | Sự kiện | Kết quả |
|---|---|---|
| 09:00:00 | Cấp H-A | 39 chính thức, 1 giữ chỗ |
| 09:09:59 | Chốt xác nhận hợp lệ | 40 chính thức, 0 giữ chỗ |
| 09:10:20 | Tác vụ hết hạn xử lý lại H-A | Không giải phóng suất, vì H-A đã CONFIRMED |
| Sau đó | Bình xem hàng chờ | Vẫn chờ; chưa có suất phát sinh |

### Nhánh B: An không xác nhận kịp

Đây là nhánh thay thế nhánh A, không phải diễn biến tiếp sau nhánh A.

| Mốc | Sự kiện | Kết quả |
|---|---|---|
| 09:10:00 | H-A hết hiệu lực | 39 chính thức; suất phải được xét cho hàng chờ |
| 09:10:01 | Hệ thống phân xử yêu cầu xác nhận muộn của An | Từ chối vì hết hạn |
| 09:10:02 | Bình đủ điều kiện và nhận H-B | 39 chính thức, 1 giữ chỗ cho Bình; hạn 09:15:02 |
| 09:14:00 | Bình xác nhận hợp lệ | 40 chính thức, 0 giữ chỗ |
| 09:14:05 | An gửi lại mã H-A | Vẫn không thể dùng H-A; không lấy lại suất của Bình |

Nếu Bình hết hạn mà không xác nhận, hàng chờ tiếp tục được xét trong khi đợt còn mở. Việc An quay lại không làm An đứng trước những người đã chờ hợp lệ.

### Sản phẩm bàn giao và phân tích thiết kế

Hồ sơ kết quả sau sự kiện cuối của từng nhánh phải thể hiện đầy đủ chuyển quyền:

| Nhánh độc lập | Giữ chỗ và lần đăng ký | Quyền chiếm suất lớp | Tải học tập của An / Bình | Kết quả hiển thị |
|---|---|---|---|---|
| A, sau tác vụ 09:10:20 | H-A = CONFIRMED; RG-A = CONFIRMED; chưa cấp H-B/RG-B | 40 chính thức, 0 giữ chỗ | 15 / 12 tín chỉ | An đã đăng ký; Bình vẫn chờ, chưa được giữ suất |
| B, sau yêu cầu lặp 09:14:05 | H-A = EXPIRED; RG-A = NOT_COMPLETED, lý do HOLD_EXPIRED; H-B và RG-B = CONFIRMED | 40 chính thức, 0 giữ chỗ | 12 / 15 tín chỉ | An hết hạn; Bình đã đăng ký bằng RG-B |

Đây là bộ đầu ra nghiệp vụ cùng các tiêu chí AC bên dưới, không chỉ là mô tả màn hình. Khi giữ chỗ được xác nhận, tải và lịch tạm thời chuyển sang quyền chính thức; khi hết hạn, chúng được giải phóng cùng suất. Trong nhánh B, nhật ký phải lưu H-A hết hiệu lực lúc 09:10:00 dù tác vụ ghi trạng thái có thể chạy sau đó.

Ba quyết định thiết kế cần giải thích được:

1. **Giữ riêng mã giữ chỗ và mã lần đăng ký:** Có thể kết thúc H-A mà vẫn giữ lịch sử RG-A không hoàn tất; không nhầm giữ chỗ với kết quả học phần hoặc lần thi. Yêu cầu lặp dựa vào quan hệ này để trả đúng kết quả cũ.
2. **Chốt chuyển quyền suất, tải và lịch theo một kết quả:** Nhánh A không làm sĩ số thành 41, cũng không tạo khoảng hở để Bình nhận cùng suất. Nhánh B giải phóng tải của An trước khi xét lựa chọn mới, không chỉ đổi chữ trạng thái.
3. **Phân biệt hạn hiệu lực với thời điểm xử lý và ưu tiên hàng chờ:** Nhánh B không cho An xác nhận muộn và không cho người mới chen trước Bình trong khoảng 09:10:00–09:10:02. Bình vẫn phải được kiểm tra lại học vụ tại lúc cấp H-B.

Nhánh biên bắt buộc: nếu quyết định xác nhận H-A được chốt **đúng 09:10:00**, áp dụng nhánh hết hạn chứ không nhánh A. Nếu phát hiện Bình mất tiên quyết trước khi cấp H-B, không tạo H-B/RG-B cho Bình; kết thúc mục chờ có lý do và xét người tiếp theo đủ điều kiện, không tự lấy lại suất cho An. Như vậy cả ngoại lệ thời gian lẫn ngoại lệ học vụ đều có kết quả có thể đối chiếu.

## 11. Tiêu chí chấp nhận trọng yếu

Các tiêu chí sau áp dụng riêng cho HM-DKHP-2027.1 trong bối cảnh đã nêu.

### AC1. Không vượt suất cuối

**Cho trước** lớp có 40 suất, 39 đăng ký chính thức, không có giữ chỗ và không có hàng chờ.  
**Khi** hai sinh viên đủ điều kiện cùng xin giữ chỗ.  
**Thì** chỉ một người được cấp; tổng quyền chiếm suất bằng 40, không bằng 41.

### AC2. Hạn bị chặn bởi lúc đóng đợt

**Cho trước** đợt đóng lúc 10:00.  
**Khi** hệ thống cấp giữ chỗ tự đăng ký lúc 09:58.  
**Thì** expires_at là 10:00, không phải 10:08; màn hình phải thể hiện thời gian thực còn lại.

### AC3. Đúng ranh giới hết hạn

**Cho trước** H-A hết hạn lúc 09:10:00.  
**Khi** quyết định xác nhận được phân xử lúc 09:10:00.  
**Thì** không được xác nhận, dù sinh viên đã bấm trước đó hoặc trạng thái lưu vẫn là ACTIVE.

### AC4. Xác nhận thành công nhưng mất phản hồi

**Cho trước** H-A đã được xác nhận và RG-A đã được chốt chính thức.  
**Khi** cùng sinh viên gửi lại yêu cầu xác nhận H-A.  
**Thì** trả về RG-A và kết quả cũ; không tạo đăng ký mới hoặc tăng sĩ số.

### AC5. Tác vụ hết hạn đến muộn

**Cho trước** H-A đã CONFIRMED trước hạn.  
**Khi** tác vụ hết hạn đến sau hạn.  
**Thì** không làm mất đăng ký, không giải phóng suất và không cấp cùng suất cho hàng chờ.

### AC6. Thay đổi điều kiện tiên quyết

**Cho trước** H-A được cấp dựa trên một kết quả tiên quyết chính thức.  
**Khi** kết quả bị đính chính thành không đạt trước bước xác nhận.  
**Thì** việc xác nhận bị từ chối theo chương trình áp dụng; giữ chỗ kết thúc với lý do thu hồi học vụ, giải phóng suất/tải/lịch đúng một lần.

### AC7. Dữ kiện học vụ chưa được duyệt

**Cho trước** sinh viên chưa đạt tiên quyết và chỉ có yêu cầu phúc khảo hoặc công nhận tín chỉ đang chờ.  
**Khi** xin giữ chỗ.  
**Thì** không được coi yêu cầu đang chờ là kết quả đạt; trả lý do theo chính sách HM.

### AC8. Không chiếm đồng thời nhiều lớp cùng học phần

**Cho trước** sinh viên đang giữ CTDL-01.  
**Khi** sinh viên xin giữ CTDL-02 trong cùng kỳ.  
**Thì** từ chối vì quyền cùng học phần đang hiệu lực, không tạo thêm giữ chỗ ở CTDL-02.

### AC9. Cộng tải của các giữ chỗ

**Cho trước** sinh viên có 14 tín chỉ chính thức và giữ chỗ học phần A 3 tín chỉ.  
**Khi** xin giữ thêm học phần B 3 tín chỉ.  
**Thì** từ chối vì tổng dự kiến là 20, vượt 18; không chỉ xét 14 + 3 của B.

### AC10. Giải phóng đủ tài nguyên

**Cho trước** giữ chỗ học phần A dành một suất, 3 tín chỉ và các buổi lịch của lớp.  
**Khi** giữ chỗ hết hạn mà chưa xác nhận.  
**Thì** cả ba loại quyền tạm thời đều mất hiệu lực; sinh viên có thể được xét lựa chọn khác nếu đợt còn mở.

### AC11. Ưu tiên hàng chờ khi giải phóng suất

**Cho trước** Bình đang đứng đầu hàng chờ và vẫn đủ điều kiện.  
**Khi** suất của An hết hạn.  
**Thì** người đăng ký mới không được chen trước Bình trong khoảng hệ thống đang phân bổ lời mời.

### AC12. Không gia hạn do tải lại trang

**Cho trước** H-A được cấp lúc 09:00 với hạn 09:10.  
**Khi** sinh viên tải lại trang lúc 09:08 hoặc gửi lại cùng yêu cầu.  
**Thì** hạn vẫn là 09:10; số giữ chỗ không tăng.

### AC13. Từ chối người đầu hàng không còn đủ điều kiện

**Cho trước** Bình đứng đầu hàng chờ nhưng đã có lịch trùng với lớp.  
**Khi** có suất trống.  
**Thì** không cấp lời mời giữ chỗ cho Bình; ghi lý do kết thúc mục chờ và xét người tiếp theo theo thứ tự.

### AC14. Thu hồi giữ chỗ khác với hủy đăng ký

**Cho trước** lịch lớp đổi gây xung đột với H-A đang hiệu lực.  
**Khi** HM áp dụng quy tắc thu hồi đã công bố.  
**Thì** H-A bị REVOKED và có thông báo, còn các đăng ký chính thức của lớp không bị hủy bằng cùng thao tác.

## 12. Các câu hỏi cần chốt với phòng đào tạo

Trước khi đưa yêu cầu vào triển khai, cần có câu trả lời cụ thể cho các điểm sau:

| Vấn đề | Điều cần chốt |
|---|---|
| Mục đích giữ chỗ | Chỉ cho bước xác nhận, chờ duyệt ngoại lệ hay còn chờ thanh toán? |
| Đơn vị cấp suất | Một lớp, một bộ lý thuyết/thực hành hay một quỹ chỉ tiêu riêng? |
| Thời hạn | Bắt đầu ở đâu, kéo dài bao lâu, có bị chặn bởi đóng đợt không? |
| Ranh giới thời gian | Đúng bằng hạn là còn hay hết; mốc tiếp nhận hay mốc phân xử? |
| Nhiều lựa chọn đồng thời | Có cho giữ nhiều lớp cùng học phần; tính tải và trùng lịch thế nào? |
| Hàng chờ | Có ưu tiên, có giữ chỗ trong lời mời, hết lời mời có mất thứ tự không? |
| Thay đổi học vụ | Dữ kiện nào cố định, dữ kiện nào kiểm tra lại; ai được cấp ngoại lệ? |
| Thay đổi chính sách | Áp dụng cho giữ chỗ mới hay cả đang tồn tại; ai phê duyệt? |
| Sự cố | Có gia hạn không; xử lý thế nào nếu suất đã cấp cho người khác? |
| Phí | Sự kiện nào phát sinh khoản phải thu; có cần giữ suất khi thanh toán chưa rõ kết quả? |
| Bằng chứng | Cần giữ các mốc và căn cứ nào để giải quyết khiếu nại? |

Nếu cơ sở có bước thanh toán, phải bổ sung chính sách cho trường hợp tiền được ghi nhận sau khi giữ chỗ hết hạn. Không suy ra “đã trả tiền thì được lấy lại suất” và không tự động thu lại tiền cho cùng một yêu cầu. Đây là luồng cần chốt với tài chính, không có trong giả định miễn bước thanh toán của bài.

Các chỉ số hữu ích để theo dõi gồm tỷ lệ giữ chỗ chuyển thành đăng ký, tỷ lệ hết hạn, số giữ chỗ hết hiệu lực chưa cập nhật trạng thái, độ trễ cấp lời mời hàng chờ và số lần phải đối soát kết quả.

Không dùng tỷ lệ chuyển đổi thấp để tự động rút ngắn thời hạn. Có thể nguyên nhân là giao diện khó dùng hoặc bước kiểm tra học vụ mất quá nhiều thời gian.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Cho xác nhận vì bản ghi còn ACTIVE dù đã qua hạn | Tác vụ dọn dữ liệu chậm làm người đến muộn lấy suất đang phải xét cho hàng chờ | Sai: chỉ xét state. Đúng: xét kết quả đã chốt trước; với giữ chỗ chưa kết thúc, kiểm tra decision_at < expires_at và đợt còn mở |
| Cộng thêm một suất khi chuyển giữ chỗ thành đăng ký | Đếm cả H-A lẫn RG-A khiến lớp 40 suất bị ghi nhận 41, hoặc giải phóng sớm khiến suất bị cấp trùng | Chuyển loại quyền chiếm suất theo một kết quả: 39 chính thức + 1 giữ chỗ thành 40 + 0 |
| Chỉ cộng tải/lịch của đăng ký chính thức | Hai lựa chọn tạm thời riêng lẻ đều đạt nhưng cộng lại vượt tải hoặc trùng lịch | Tính cả giữ chỗ hiệu lực; kiểm thử 14 + 3 đang giữ + 3 mới = 20, phải từ chối theo giới hạn 18 |
| Tải lại trang để bắt đầu lại 10 phút | Hạn gắn với phiên truy cập thay vì lần cấp quyền, dẫn đến chiếm suất vô hạn | Giữ nguyên created_at/expires_at của H-A khi tải lại; chỉ một quyết định gia hạn có thẩm quyền mới được thay hạn |
| Xác nhận gửi lại sau hạn bị báo hết hạn dù lần đầu đã thành công | Không tra kết quả đã chốt trước khi xử lý yêu cầu lặp, làm sinh viên tưởng mất đăng ký hoặc đăng ký hai lần | Trả cùng RG-A đã CONFIRMED; tác vụ hết hạn đến muộn không giải phóng suất của RG-A |
| Có tên hàng chờ là được giữ suất, hoặc người mới lấy suất trước khi gửi lời mời | Trộn quyền được xét với quyền tạm chiếm suất; mất công bằng thứ tự | Chỉ lời mời có H-B mới dành suất; trong khoảng chuyển giao phải ưu tiên hàng chờ, kiểm tra lại điều kiện trước khi cấp |
| Dùng chương trình khóa mới nhất hoặc đơn phúc khảo đang chờ để cho qua tiên quyết | Áp sai chính sách hoặc dùng dữ kiện chưa có hiệu lực; quyết định cấp quyền không còn căn cứ | Đối chiếu cơ sở HM, CT-CNTT-K2026 v1, HM-DKHP-2027.1 và kết quả/quyết định chính thức; nếu mất điều kiện trước hạn thì REVOKED có lý do, không ghi EXPIRED |

## Bài thực hành

Bốn bài dưới đây độc lập, áp dụng HM-DKHP-2027.1, ngày 05/08/2027, múi giờ Asia/Ho_Chi_Minh và chương trình CT-CNTT-K2026 v1. Không cộng dồn kết quả giữa các bài; chỉ dùng thay đổi được nêu trong từng bài.

### Bài 1. Đối soát quyền đang chiếm suất

Lớp A có 30 suất, 26 đăng ký chính thức đang chiếm suất. Tại 09:45:00, danh sách giữ chỗ gồm H1 còn ghi ACTIVE, hạn 09:45:00; H2 ACTIVE, hạn 09:51:00; H3 CONFIRMED lúc 09:44:00 và đăng ký tương ứng đã nằm trong 26 đăng ký. Không có hàng chờ, thu hồi hay giữ chỗ khác.

**Đầu ra:** Bảng xác định từng giữ chỗ còn chiếm suất tạm thời hay không, số suất có thể cấp ngay, và hai việc đối soát cần làm để không đếm trùng hoặc cho xác nhận muộn.

### Bài 2. Lời mời sát đóng đợt

Lớp B có 20 suất, 19 đăng ký chính thức; giữ chỗ duy nhất còn lại hết hạn lúc 09:58:00. Hoa đứng đầu hàng chờ nhưng hiện trùng lịch; Lan đứng sau, đủ điều kiện, có 15 tín chỉ chính thức và không có giữ chỗ khác. Lớp B thuộc học phần HP-B, 3 tín chỉ. Hệ thống xét hàng chờ ngay lúc 09:58:00; Minh, người chưa vào hàng chờ, xin suất lúc 09:58:01. Lan không xác nhận trước 10:00:00; yêu cầu của Lan được phân xử đúng 10:00:00. Đợt không được gia hạn.

**Đầu ra:** Dòng thời gian xử lý Hoa, Lan và Minh; hạn lời mời của Lan; trạng thái giữ chỗ và hồ sơ lần đăng ký của Lan lúc 10:00:00; tải của Lan trước và sau khi lời mời hết hiệu lực. Nêu có được cấp lời mời mới sau 10:00 hay không.

### Bài 3. Bộ lớp và dữ kiện tiên quyết bị sửa

Học phần C, 3 tín chỉ, bắt buộc đăng ký bộ LT-C và TH-C. Lúc 09:20:00, LT-C có 30 suất/29 đăng ký chính thức; TH-C có 15 suất/15 đăng ký chính thức. Không lớp nào có giữ chỗ hoặc hàng chờ. Sinh viên Mai có 12 tín chỉ chính thức, đã đạt tiên quyết và không trùng lịch; Mai xin giữ bộ C lúc 09:20:00. Lúc 09:28:00, Mai được cấp giữ chỗ một học phần khác 3 tín chỉ, hạn 09:38:00, không trùng lịch bộ C. Lúc 09:30:00, một đăng ký TH-C được rút hợp lệ; Mai gửi yêu cầu giữ bộ C mới ngay lúc này, trước các yêu cầu khác. Lúc 09:35:00, kết quả tiên quyết của C được đính chính chính thức thành không đạt; Mai xác nhận bộ C lúc 09:36:00. Không có biến động khác.

**Đầu ra:** Quyết định cho từng yêu cầu, hạn của giữ chỗ bộ nếu được cấp, lý do kết thúc phù hợp, bảng suất và tải của Mai sau khi xử lý xác nhận. Phân biệt tài nguyên nào phải giải phóng và tài nguyên nào không bị động đến.

### Bài 4. Hồ sơ phân xử và phản hồi thất lạc

Lớp D có 42 suất, 40 đăng ký chính thức. H-Q được cấp lúc 09:54:00, hạn 10:00:00, chưa được xác nhận và không bị thu hồi. Lúc 09:55:00, An và Bình đồng thời xin suất cuối; cả hai đủ điều kiện, mỗi người có 12 tín chỉ chính thức, chưa có giữ chỗ khác; học phần của lớp D có 3 tín chỉ. Không có hàng chờ ban đầu. Thứ tự phân xử có thẩm quyền ghi nhận yêu cầu Bình trước An; An đồng ý vào hàng chờ khi không được cấp. Bình được cấp H-B gắn RG-B lúc 09:55:00, xác nhận được chốt lúc 09:59:59 nhưng phản hồi thất lạc. Tác vụ hết hạn xử lý cả H-Q và H-B lúc 10:00:03; Bình gửi lại cùng yêu cầu lúc 10:00:04. Không có gia hạn hoặc thay đổi học vụ.

**Đầu ra:** Bảng kết quả lúc 09:55:00, 09:59:59 và 10:00:03; kết quả trả lại Bình; quyền của An sau đóng đợt; ít nhất bốn trường dấu vết cần lưu và ba tiêu chí chấp nhận cho các rủi ro khác nhau. Không tự suy ra trạng thái kết thúc hàng chờ nếu HM chưa quy định.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. **Bài 1:** H1 không còn quyền tạm thời vì đã đúng hạn; H2 còn quyền; H3 không còn chiếm suất dưới dạng giữ chỗ, RG tương ứng đã chiếm một suất trong 26. Có thể cấp **30 − 26 − 1 = 3 suất**. Cần ghi H1 hết hiệu lực lúc 09:45:00 dù xử lý muộn và ngăn xác nhận H1; cần đối chiếu liên kết H3–RG để không cộng H3 thêm lần nữa. Mọi lần cấp mới vẫn phải được phân xử, không dựa riêng số vừa hiển thị.
2. **Bài 2:** Kết thúc mục chờ Hoa với lý do trùng lịch, xét Lan và cấp lời mời có giữ chỗ lúc 09:58:00. Hạn Lan là **10:00:00**, không phải 10:03:00, vì bị chặn bởi đóng đợt. Minh không được lấy suất đang dành cho Lan. Tải Lan trong thời gian giữ là **18 tín chỉ**; đến 10:00:00, xác nhận bị từ chối, giữ chỗ EXPIRED, hồ sơ lần đăng ký NOT_COMPLETED với lý do HOLD_EXPIRED, tải về **15**. Suất, tải và lịch tạm thời được giải phóng; không cấp lời mời mới khi đợt đã đóng. Các kết quả này theo hạn phân xử của HM, không theo lúc Lan bấm.
3. **Bài 3:** Lúc 09:20:00 phải từ chối **cả bộ**, không giữ riêng LT-C khi TH-C đầy. Lúc 09:30:00 có thể cấp bộ, tổng tải Mai là **12 + 3 + 3 = 18**, hạn **09:40:00**. Lúc xác nhận 09:36:00 vẫn còn hạn nhưng Mai đã mất tiên quyết, nên thu hồi giữ chỗ bộ với trạng thái **REVOKED**, lý do mất điều kiện tiên quyết; hồ sơ chờ xác nhận NOT_COMPLETED với lý do tương ứng. Sau xử lý, LT-C còn 29 chính thức/0 giữ chỗ, TH-C còn 14 chính thức/0 giữ chỗ; tải Mai về **15**. Giải phóng cả hai suất của bộ, 3 tín chỉ và lịch tạm thời của C đúng một lần; không giải phóng giữ chỗ học phần khác, không sửa 12 tín chỉ đã đăng ký và không tạo lần thi. Hai lớp không làm C bị tính thành 6 tín chỉ.
4. **Bài 4:** Lúc 09:55:00 có **40 chính thức + 2 giữ chỗ** (H-Q, H-B); An chỉ chờ. Hạn xác nhận của H-B là 10:00:00 do đóng đợt. Lúc 09:59:59 có **41 chính thức + 1 giữ chỗ** H-Q; H-B và RG-B đã CONFIRMED, tải Bình là **15**. Lúc 10:00:03, H-Q được ghi EXPIRED với thời điểm hết hiệu lực 10:00:00; tác vụ không thay kết quả H-B, nên còn **41 chính thức + 0 giữ chỗ**. Bình nhận lại thành công cùng RG-B, không tạo thêm đăng ký. An không nhận lời mời sau đóng đợt dù còn một suất; trạng thái kết thúc mục chờ cần quy tắc riêng. Dấu vết gồm thứ tự/mã yêu cầu của hai sinh viên, liên kết H-B–RG-B, cơ sở/chương trình/chính sách, created_at/expires_at/decision_at/processed_at, lý do kết thúc H-Q và chủ thể xác nhận. Ba tiêu chí chấp nhận: cùng hai yêu cầu chỉ cấp một H mới; xác nhận 09:59:59 giữ nguyên trước tác vụ muộn; gửi lại lúc 10:00:04 trả đúng RG-B và sĩ số vẫn 41. Chúng lần lượt kiểm soát tranh suất, hết hạn đến muộn và xử lý lặp, không phải ba cách viết lại cùng một rủi ro.

</details>

## Câu hỏi tự kiểm tra

### Đề bài

Dùng đúng HM-DKHP-2027.1 và CT-CNTT-K2026 v1 ở trên. Các câu độc lập, không cộng dồn kết quả giữa các câu.

1. Một lớp có 50 suất, 46 đăng ký chính thức, 2 giữ chỗ chưa hết hạn và 1 bản ghi còn ghi ACTIVE nhưng đã qua expires_at. Không có hàng chờ. Có bao nhiêu suất có thể cấp ngay?
2. An có 12 tín chỉ chính thức và một giữ chỗ 3 tín chỉ. An xin thêm học phần 3 tín chỉ, không trùng lịch. Nếu được cấp rồi một trong hai giữ chỗ hết hạn, tải dùng để xét lựa chọn tiếp theo còn bao nhiêu?
3. H-A được cấp lúc 09:57:30. Thời hạn tự đăng ký thông thường 10 phút, đợt đóng lúc 10:00. Yêu cầu xác nhận vào hàng đợi lúc 09:59:59, được phân xử lúc 10:00:01. Kết quả là gì?
4. Bình đứng đầu hàng chờ nhưng đã đăng ký một lớp khác có buổi học trùng tuần, ngày và giờ với lớp đang chờ. Cúc đứng sau và đủ điều kiện. Khi có một suất, ai được nhận lời mời?
5. An xác nhận H-A thành công lúc 09:09:59, nhưng không thấy phản hồi. Lúc 09:10:03 An gửi lại. Cần trả trạng thái nào, có áp dụng quy tắc hết hạn để xóa kết quả cũ không?
6. Sinh viên K2026 có quyết định công nhận tín chỉ đã có hiệu lực. Cán bộ định kiểm tra điều kiện theo chương trình K2027 mới nhất. Cần sửa bước kiểm tra nào trước khi kết luận đủ điều kiện?
7. Một sinh viên đã giữ chỗ học lại thành công nhưng chưa xác nhận. Có thể suy ra đã có đăng ký chính thức, tín chỉ tích lũy hoặc một lần thi mới không? Vì sao?

<details>
<summary>Đáp án gợi ý cho 7 câu hỏi tự kiểm tra</summary>

1. **2 suất.** Có 46 đăng ký chính thức + 2 giữ chỗ hiệu lực = 48. Bản ghi ACTIVE đã qua hạn không còn chiếm suất theo hiệu lực nghiệp vụ, nhưng hệ thống phải xử lý an toàn việc kết thúc và cấp tiếp.
2. Có thể cấp thêm vì tổng là **18 tín chỉ**. Khi một giữ chỗ 3 tín chỉ hết hạn, tải còn **15 tín chỉ**, giả sử không có thay đổi khác.
3. Hạn là **10:00**, không phải 10:07:30. Xác nhận bị từ chối vì bước phân xử sau hạn và sau lúc đóng đợt. Thời điểm vào hàng đợi không bảo vệ quyền trong chính sách ví dụ.
4. Bình không được cấp lời mời; mục chờ kết thúc với lý do trùng lịch. **Cúc được xét và nhận lời mời nếu vẫn đủ điều kiện tại lúc cấp**.
5. Trả lại **đã đăng ký thành công**, cùng mã đăng ký cũ. Không xóa kết quả đã chốt trước hạn và không tạo đăng ký lần hai.
6. Dùng **CT-CNTT-K2026 v1** cùng ánh xạ công nhận tín chỉ có hiệu lực cho sinh viên đó. Chương trình K2027 không thay thế chương trình áp dụng chỉ vì mới hơn.
7. **Không.** Giữ chỗ chỉ dành quyền tạm thời đối với suất lớp. Xác nhận mới chốt đăng ký; hoàn thành học phần và đánh giá mới cung cấp căn cứ tích lũy tín chỉ theo chương trình, còn lần thi phải được quản lý theo quy định khảo thí, không phát sinh chỉ vì giữ suất học lại.

</details>

## Checklist nghiệm thu / rà soát

- [ ] Định danh riêng học phần, lớp học phần, kỳ, đợt, giữ chỗ và lần đăng ký; không dùng mã giữ chỗ làm mã lần thi.
- [ ] Mỗi giữ chỗ truy được cơ sở, khóa, phiên bản chương trình, chính sách và căn cứ tiên quyết chính thức đã dùng.
- [ ] Đặc tả created_at, expires_at, decision_at và mốc đóng đợt; có kết quả kiểm chứng ở ngay trước, đúng bằng và sau hạn.
- [ ] Thử hai người tranh suất cuối: chỉ một người nhận quyền, tổng đăng ký chính thức và giữ chỗ hiệu lực không vượt quỹ suất.
- [ ] Xác nhận chuyển suất, tải và lịch theo cùng kết quả; không đếm cả giữ chỗ lẫn đăng ký đã xác nhận.
- [ ] Tính tải và trùng lịch có cả giữ chỗ hiệu lực; bộ lớp không bị cấp nửa bộ hoặc tính tín chỉ hai lần.
- [ ] Tác vụ hết hạn muộn và yêu cầu lặp không xóa kết quả xác nhận trước hạn, không phát sinh đăng ký mới hoặc gia hạn tự động.
- [ ] Hết hạn, trả chỗ và thu hồi có lý do riêng; mỗi nhánh giải phóng đúng các quyền tạm thời liên quan một lần.
- [ ] Mục chờ chưa được cấp lời mời không chiếm suất; cấp lời mời kiểm tra lại điều kiện và không cho người mới chen trước.
- [ ] Có ca phúc khảo/công nhận tín chỉ đang chờ và ca bị đính chính kết quả để chứng minh không vượt tiên quyết.
- [ ] Màn hình phân biệt đang giữ chỗ/đã đăng ký, hiện hạn có múi giờ và hướng xử lý; thông báo chậm không tự thay hạn.
- [ ] Chỉ người sở hữu hoặc được ủy quyền mới xác nhận; nhật ký đủ truy vết nhưng sinh viên không thấy dữ liệu học vụ của người khác.

## Kết luận

Một cơ chế giữ chỗ đáng tin cậy cần trả lời được ba câu hỏi: **ai đang có quyền với suất này, quyền đó còn hiệu lực đến khi nào và sự kiện nào kết thúc quyền**.

Đặc tả đầy đủ phải thống nhất sĩ số, tải học tập, lịch và hàng chờ; tách giữ chỗ khỏi đăng ký chính thức và lần thi; đồng thời dùng đúng chương trình của khóa và phiên bản chính sách của cơ sở đào tạo. Đồng hồ đếm ngược chỉ là cách hiển thị. Quyền đăng ký được quyết định bởi quy tắc học vụ và kết quả phân xử có thể kiểm chứng.

## Tài liệu tham khảo

Các nguồn dưới đây dùng để đối chiếu cách cơ sở đào tạo hoặc sản phẩm quản lý học vụ mô tả hàng chờ, điều kiện xét suất và lời mời có hạn. Không chuyển thời hạn hay quy tắc của nguồn thành chính sách HM; mọi con số trong bài vẫn là giả định tại mục 2.

1. **UBC Okanagan, Joining, viewing, and registering from course waitlists**. Tra cứu các bước vào hàng chờ, nhận lời mời, chấp nhận hoặc từ chối để phân biệt được chờ với đã hoàn tất đăng ký. [Hướng dẫn chính thức của UBC](https://students.ok.ubc.ca/ws-tutorial/joining-viewing-and-registering-from-course-waitlists/).
2. **Oracle PeopleSoft Campus Solutions, Managing Wait Lists**. Tra cứu các kiểm tra khi xét người trong hàng chờ, gồm chỉ tiêu dành riêng, điều kiện học kèm, giới hạn tải và trùng lịch; đối chiếu điều kiện cấp suất thay vì chỉ xét thứ tự. [Tài liệu chính thức của Oracle](https://docs.oracle.com/en/applications/peoplesoft/campus-solutions/9.2.039/student-records/managing-wait-lists.html).
3. **Fordham University, Course Registration Waitlist Instructions**. Tra cứu việc lời mời nhận suất hết hạn và chuyển cơ hội cho người tiếp theo; dùng để kiểm tra yêu cầu về hạn và thông báo, không mặc định lấy cùng thời hạn cho HM. [Hướng dẫn chính thức của Fordham](https://www.fordham.edu/about/leadership-and-administration/administrative-offices/academic-records/waitlist-instructions/).
