# Hủy yêu cầu hoàn chưa chi tiền và bảo toàn chuỗi phê duyệt

> **Trọng tâm:** Rút một yêu cầu hoàn tiền ở lớp hồ sơ hành chính chỉ được hoàn tất khi có căn cứ đáng tin cậy rằng phần tiền tương ứng chưa được chi và không còn công việc chi đang được tiếp tục cho yêu cầu đó. Không tìm thấy chứng cứ chi không đồng nghĩa với đã xác nhận chưa chi. Quyết định rút phải giữ nguyên lịch sử phê duyệt, xử lý đúng khoản giữ chỗ và không thay đổi các đối tượng y tế ngoài phạm vi.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt yêu cầu rút, quyết định chấp thuận rút, tình trạng chi và trạng thái khoản giữ chỗ trên cùng một hồ sơ.
2. Lập bảng quyết định cho ba mức chứng cứ: xác nhận chưa chi, chưa xác định hoặc mâu thuẫn, xác nhận đã chi.
3. Theo dõi một chuỗi phê duyệt gắn với đúng phiên bản yêu cầu, kể cả sau khi yêu cầu đã được rút.
4. Tính hạn mức còn có thể đề nghị hoàn theo từng bên chịu phí trong một ca giả lập, không giải phóng trùng khoản giữ chỗ.
5. Đặc tả cách xử lý hồ sơ trùng, yêu cầu đồng thời và chứng cứ đến muộn mà không xóa dấu vết.

## 1. Bối cảnh và phạm vi

Bài học thuộc phân tích nghiệp vụ vận hành cơ sở y tế. Tình huống, mã định danh, vai trò, chính sách và số tiền đều **giả lập**, chỉ dùng để đặc tả yêu cầu và kiểm thử nghiệp vụ. Không sử dụng thông tin người bệnh thật. Bài không hướng dẫn thao tác hủy giao dịch thanh toán, cơ chế cổng thanh toán, xử lý ngân hàng, chẩn đoán, điều trị, tư vấn pháp lý hoặc tư vấn tài chính.

Trong tên bài, “hủy yêu cầu hoàn” được hiểu là **rút hồ sơ yêu cầu hoàn khỏi luồng xử lý hành chính**, không phải hủy một khoản chi đã thực hiện. Ký hiệu trạng thái dưới đây là quy ước của mô hình học tập, không phải mã bắt buộc của một sản phẩm hoặc chuẩn trao đổi dữ liệu.

**Ranh giới mô phỏng:** Mọi kết luận “chưa chi”, “đã chi”, “chưa xác định” và “công việc chi không tiếp tục” trong bài là đầu vào giả lập **đã được vai trò có trách nhiệm kiểm định trước**. Người học chỉ kiểm tra kết luận đó có đúng hồ sơ, phiên bản, phạm vi và thẩm quyền hay không; không suy diễn hoặc tạo kết luận từ giao dịch thật. Cách tạo ra kết luận là hộp đen ngoài phạm vi; không có thao tác dừng chi, hủy giao dịch, gọi cổng thanh toán hay chuyển tiền trong bài.

Kiến thức BA nền tảng đã có ở phần BUSINESS_ANALYSIS. Bài tập trung vào các quyết định đặc thù của nghiệp vụ y tế: liên kết đúng lượt khám, đúng dịch vụ bị hủy, đúng phần viện phí, đúng người có quyền và đúng chứng cứ chi.

## 2. Đặt yêu cầu hoàn vào đúng chuỗi đối tượng

Một cơ sở y tế có thể hủy một dòng dịch vụ đã thu tiền, lập đề nghị hoàn và phê duyệt đề nghị đó. Trước khi phần chi được xác nhận hoàn tất, nhân viên phát hiện hồ sơ hoàn bị trùng hoặc người đề nghị cần rút để lập hồ sơ khác. Việc cần phân tích là hồ sơ nào được dừng và căn cứ nào cho phép dừng; không tự suy ra rằng mọi đối tượng liên quan đều phải quay về trạng thái trước đó.

| Đối tượng | Ý nghĩa trong bài | Ảnh hưởng của việc rút yêu cầu hoàn |
|---|---|---|
| Hồ sơ người bệnh | Định danh đối tượng sử dụng dịch vụ | Giữ nguyên; không xóa, gộp hoặc thay người chỉ vì rút hoàn |
| Lịch hẹn | Thời điểm và nguồn lực dự kiến | Không tự hủy hoặc mở lại |
| Lượt khám | Ngữ cảnh tiếp nhận thực tế | Không tự kết thúc, mở lại hoặc chuyển lượt |
| Chỉ định/dòng dịch vụ | Công việc chuyên môn được yêu cầu và đối tượng tính phí tương ứng | Giữ trạng thái đã được quyết định ở luồng dịch vụ; rút hoàn không tự khôi phục dịch vụ |
| Kết quả | Thông tin đầu ra, nếu đã tồn tại, có phiên bản riêng | Không sửa hoặc xóa; chỉnh sửa kết quả là luồng riêng có lưu vết |
| Chứng từ thu và phân bổ phí | Căn cứ xác định số đã thu và phần từng bên chịu | Không tự đảo số đã thu hoặc chuyển phần bảo hiểm sang người bệnh |
| Yêu cầu hoàn | Hồ sơ đề nghị hoàn một số tiền thuộc phạm vi xác định | Có thể được rút nếu đủ điều kiện nghiệp vụ |
| Quyết định phê duyệt | Bằng chứng người có thẩm quyền đã duyệt nội dung một phiên bản | Tiếp tục tồn tại sau khi rút; hiệu lực cho công việc tiếp theo được thể hiện bằng sự kiện mới |
| Khoản giữ chỗ hoàn | Lượng hạn mức đang dành cho yêu cầu để tránh đề nghị vượt mức | Chỉ giải phóng đúng phần được phép khi kết luận rút có hiệu lực |
| Chứng cứ chi | Căn cứ xác nhận đã chi, chưa chi hoặc chưa đủ rõ | Là đầu vào quyết định, không được sửa để làm hồ sơ đủ điều kiện rút |

**Ví dụ phân biệt:** Hai lịch hẹn trùng có thể làm phát sinh hai dòng dịch vụ trong dữ liệu giả lập. Đó mới là dấu hiệu cần rà soát. Muốn rút một yêu cầu hoàn vì “đã có hồ sơ khác”, phải đối chiếu đúng dòng dịch vụ và chứng từ nguồn. Hai yêu cầu có cùng người bệnh nhưng thuộc hai lượt khám khác nhau không mặc nhiên là hồ sơ trùng.

## 3. Tách ba lớp trạng thái

Một nhãn duy nhất như “đã hủy” không trả lời được tiền đã được chi hay chưa. Mô hình cần ít nhất ba lớp độc lập, được hiển thị cùng thời điểm quan sát.

### 3.1. Trạng thái hồ sơ hành chính

- **Đang soạn:** Nội dung chưa gửi xét duyệt.
- **Chờ phê duyệt:** Đã gửi, còn bước xét duyệt theo chính sách giả lập.
- **Đã phê duyệt:** Có quyết định cho đúng phiên bản; chưa nói lên kết quả chi.
- **Chờ quyết định rút:** Đã nhận đề nghị rút; chưa đủ căn cứ thông báo rút thành công.
- **Chờ làm rõ:** Chứng cứ thiếu, cũ, mâu thuẫn hoặc phạm vi không khớp.
- **Đã rút:** Quyết định rút đã có hiệu lực cho phạm vi xác định.
- **Đã hoàn tất:** Hồ sơ có kết quả hoàn đã được xác nhận theo phạm vi.

Đối với bản nháp chưa hề gửi, chính sách có thể cho phép người lập đóng bản nháp. Không áp dụng việc đóng bản nháp để bỏ qua kiểm soát của hồ sơ đã có phê duyệt hoặc đã được bộ phận khác tiếp nhận.

### 3.2. Tình trạng chứng cứ chi

| Mức chứng cứ | Cách diễn giải trong mô hình | Quyết định hành chính phù hợp |
|---|---|---|
| **Xác nhận chưa chi** | Người có trách nhiệm xác nhận chưa chi cho đúng yêu cầu, phiên bản, số tiền và phần phân bổ; đồng thời xác nhận công việc chi của yêu cầu không còn được tiếp tục sau quyết định rút | Có thể xét chấp thuận rút nếu các điều kiện khác đều đạt |
| **Chưa xác định** | Chưa có chứng cứ; chứng cứ quá cũ; phạm vi không rõ; hoặc các nguồn chưa thống nhất | Chờ làm rõ, giữ bảo lưu hạn mức liên quan; không công bố đã rút |
| **Xác nhận đã chi** | Có chứng cứ đáng tin cậy xác nhận một phần hoặc toàn bộ khoản chi đã xảy ra | Không dùng luồng rút “chưa chi” cho phần đó; chuyển hồ sơ sang đối chiếu phù hợp |

“Đã phê duyệt”, “đã đưa vào danh sách công việc”, “không thấy dòng chi trên màn hình” và “người đề nghị nói chưa nhận” đều không tự chứng minh **xác nhận chưa chi**. Nếu bộ phận thực hiện không xác nhận được rằng công việc chi đã được dừng trong phạm vi kiểm soát, điều kiện rút chưa đạt dù chưa có chứng cứ đã chi.

### 3.3. Trạng thái khoản giữ chỗ

Trong bài, **giữ chỗ** là bảo lưu một phần hạn mức có thể hoàn trong sổ theo dõi nội bộ giả lập. Nó không có nghĩa tiền đã bị phong tỏa trong tài khoản hay đã được chuyển đi.

- **Đang giữ:** Khoản yêu cầu đang chiếm hạn mức.
- **Giữ để làm rõ:** Vẫn chiếm hạn mức vì kết quả chi hoặc quyết định rút chưa rõ.
- **Đã giải phóng:** Đã ghi nhận giải phóng vì rút hợp lệ; mỗi phần chỉ được giải phóng một lần.
- **Đã chuyển thành số đã hoàn:** Có xác nhận đã chi; số tương ứng được tính vào khoản đã hoàn thay vì tiếp tục tính ở khoản giữ chỗ.

Hai thao tác cuối có ý nghĩa khác nhau. Chuyển 450.000 đồng từ “đang giữ” sang “đã hoàn” không làm tăng hạn mức còn có thể đề nghị hoàn; giải phóng 450.000 đồng do rút hợp lệ thì có.

## 4. Điều kiện quyết định rút và các nhánh ngoại lệ

Giả sử chính sách nội bộ dùng cho bài tập là `POL-RUT-01/v2`. Đây là chính sách học tập do bài đặt ra, không phải quy định áp dụng cho mọi cơ sở y tế.

### 4.1. Điều kiện đồng thời

Một yêu cầu đã gửi chỉ được ghi nhận **đã rút** khi đồng thời thỏa mãn:

1. Xác định đúng yêu cầu, phiên bản, dòng dịch vụ nguồn và các phần tiền đề nghị rút.
2. Người đề nghị có quyền trong phạm vi được phân công và nêu lý do có thể kiểm chứng.
3. Người quyết định rút có thẩm quyền; trong chính sách giả lập, người này độc lập với người đề nghị.
4. Có xác nhận chưa chi còn phù hợp tại thời điểm quyết định, bao phủ đủ mọi phần tiền trong phạm vi rút.
5. Có xác nhận rằng công việc chi của yêu cầu này không còn tiếp tục dựa vào phê duyệt cũ. Nếu không bảo đảm được điều đó, phải chờ làm rõ.
6. Không xuất hiện phiên bản mới, quyết định rút trước đó hoặc chứng cứ khác làm thay đổi căn cứ đang xét.
7. Xác định chính xác khoản giữ chỗ được giải phóng, người chịu trách nhiệm và dấu vết liên kết; không tác động đến khoản của yêu cầu khác.

Ghi nhận đề nghị rút chỉ là mở một công việc xem xét. Màn hình phải phân biệt “đã tiếp nhận đề nghị rút” với “đã rút”, kể cả khi hai việc diễn ra gần nhau.

### 4.2. Bảng quyết định nghiệp vụ

| Tình huống khi xem xét | Kết quả hồ sơ | Xử lý hạn mức giả lập | Dấu vết cần có |
|---|---|---|---|
| Xác nhận chưa chi, đủ thẩm quyền, đúng phiên bản, công việc chi đã được xác nhận không tiếp tục | Chấp thuận rút | Giải phóng đúng phần giữ chỗ thuộc yêu cầu | Lý do, quyết định, xác nhận chưa chi, chuỗi phê duyệt cũ, số trước/sau |
| Chỉ không tìm thấy chứng cứ chi | Chờ làm rõ | Giữ nguyên phần liên quan | Ghi rõ nguồn đã xem và phần chưa được xác nhận |
| Chứng cứ chưa chi chỉ bao phủ phần người bệnh, chưa bao phủ phần bảo hiểm | Chờ làm rõ đối với yêu cầu rút toàn bộ | Giữ toàn bộ khoản của yêu cầu rút toàn bộ; chưa giải phóng riêng phần NB | Phạm vi bao phủ và người phụ trách làm rõ |
| Có xác nhận đã chi toàn bộ | Không chấp thuận rút theo luồng “chưa chi” | Chuyển phần được xác nhận từ giữ chỗ sang đã hoàn, không tính hai lần | Chứng cứ chi và quyết định phân luồng đối chiếu |
| Có xác nhận đã chi một phần | Không gắn nhãn đã rút cho cả yêu cầu | Phần đã chi tính vào đã hoàn; phần còn chưa rõ tiếp tục bảo lưu | Danh sách từng phần và kết luận từng phần |
| Hai nguồn bằng chứng xung đột | Chờ làm rõ | Không giải phóng chỉ dựa vào nguồn thuận tiện hơn | Cả hai nguồn, thời điểm và kết quả xác minh độc lập |
| Yêu cầu đã được rút hợp lệ, nhận lại cùng đề nghị | Trả kết quả đã có, không sinh quyết định rút thứ hai | Không giải phóng lần hai | Liên kết lần gửi lặp tới quyết định gốc |
| Đề nghị dựa trên phiên bản cũ | Chưa chấp thuận | Không đổi hạn mức | Nêu phiên bản hiện hành cần được xét lại |

Trong chính sách giả lập của bài, thao tác rút mặc định áp dụng **toàn bộ yêu cầu**. Nếu đã chi một phần, hồ sơ phải đi qua đối chiếu theo từng phần; không tự tách số còn lại và gọi cả hồ sơ là “chưa chi”. Việc cho phép rút riêng từng phần là một phạm vi thiết kế khác, phải có nhận dạng phần, thẩm quyền và phê duyệt tương ứng.

## 5. Luồng công việc hành chính

```mermaid
flowchart TD
    A["Tiếp nhận đề nghị rút đúng hồ sơ và phiên bản"] --> B{"Đủ quyền và đúng phạm vi?"}
    B -->|Không| C["Ghi nhận không chấp thuận và lý do"]
    B -->|Có| D["Đọc kết luận giả lập đã được kiểm định"]
    D --> E{"Kết luận về phạm vi tiền?"}
    E -->|Chưa xác định hoặc mâu thuẫn| F["Chờ làm rõ và giữ bảo lưu liên quan"]
    E -->|Đã chi một phần hoặc toàn bộ| G["Không rút theo nhánh chưa chi"]
    G --> H["Chuyển hồ sơ đối chiếu theo từng phần"]
    E -->|Xác nhận chưa chi| I{"Công việc chi không tiếp tục và căn cứ còn phù hợp?"}
    I -->|Chưa bảo đảm| F
    I -->|Có| J["Người có thẩm quyền quyết định rút"]
    J --> K["Giữ lịch sử duyệt và kết thúc hiệu lực xử lý tiếp của hồ sơ"]
    K --> L["Ghi giải phóng đúng khoản giữ chỗ một lần"]
    L --> M["Thông báo đã rút kèm mã quyết định"]
```

Sơ đồ mô tả trách nhiệm và kết quả ở mức nghiệp vụ. Nó không phải hướng dẫn dừng một phương tiện thanh toán. Nếu không đủ kiểm soát để bảo đảm công việc chi không tiếp tục, người xử lý phải để hồ sơ chờ làm rõ thay vì thử các thao tác thanh toán thực tế.

Bàn giao giữa bộ phận tiếp nhận, xét duyệt và đối chiếu cần cùng một mã hồ sơ, phiên bản và phạm vi tiền. Một ghi chú chung “nhờ dừng giúp” không đủ xác định hồ sơ đã dừng. Hồ sơ chờ làm rõ phải có người chịu trách nhiệm và mốc rà soát theo chính sách giả lập; hết mốc chỉ là dấu hiệu cần đôn đốc, không tự chuyển thành đã rút hoặc đã chi.

## 6. Bảo toàn chuỗi phê duyệt theo phiên bản

### 6.1. Tính bất biến ở mức nghiệp vụ

Giả sử `YC-HT-010/v1` đã qua kiểm tra và được phê duyệt bởi vai trò `DUYET-02`. Sau đó có quyết định rút hợp lệ. Không xóa quyết định duyệt, không đổi nó thành “chưa từng duyệt” và không sửa ngày duyệt cho phù hợp với lý do rút.

Lịch sử cần diễn giải được cả hai mệnh đề:

- Ở thời điểm trước, người có thẩm quyền đã phê duyệt nội dung của `YC-HT-010/v1` theo `POL-RUT-01/v2`.
- Từ quyết định rút có hiệu lực, hồ sơ này không còn được dùng làm căn cứ tiếp tục công việc chi; quyết định duyệt vẫn là bằng chứng lịch sử.

Tính bất biến trong bài là yêu cầu nghiệp vụ về lịch sử, không chỉ là một cột trạng thái. Nếu ghi nhận sai một sự kiện, tạo ghi nhận đính chính tham chiếu bản sai, nêu lý do và thẩm quyền; không sửa lặng lẽ để mất khả năng tái dựng diễn biến.

### 6.2. Dữ liệu tối thiểu của chuỗi

| Nhóm dữ liệu | Nội dung cần theo dõi | Lý do |
|---|---|---|
| Nhận dạng | Mã yêu cầu, phiên bản, dòng dịch vụ, lượt khám liên quan | Tránh áp quyết định của hồ sơ này sang hồ sơ khác |
| Nội dung được duyệt | Số tiền, bên chịu phí, căn cứ hoàn và phiên bản phân bổ | Biết người duyệt đã duyệt điều gì |
| Từng bước duyệt | Vai trò, quyết định, lý do, thời điểm có hiệu lực và thời điểm ghi nhận | Tái dựng thứ tự và phân biệt ghi nhận muộn |
| Đề nghị rút | Mã đề nghị, người đề nghị theo vai trò, lý do, phiên bản được nhắm tới | Phân biệt ý định rút và kết quả rút |
| Căn cứ chi | Tham chiếu chứng cứ giả lập, phạm vi, kết luận, người xác nhận | Kiểm tra điều kiện chưa chi |
| Quyết định rút | Mã quyết định, người có thẩm quyền, phạm vi, kết quả, liên kết duyệt cũ | Giữ quan hệ giữa duyệt ban đầu và kết thúc hồ sơ |
| Biến động giữ chỗ | Mã khoản, số trước/sau, phần theo bên chịu phí, lý do biến động | Chống giải phóng trùng và sai bên |
| Quan hệ hồ sơ mới | Mã hồ sơ mới, quan hệ thay thế hoặc tham chiếu, lý do tạo mới | Tránh dùng lại phê duyệt của hồ sơ đã rút |

Không cần đưa thông tin định danh cá nhân, kết quả chuyên môn hoặc nội dung tài khoản thanh toán vào bộ dữ liệu học tập để đạt các mục tiêu trên.

### 6.3. Hồ sơ thay thế không kế thừa quyền thực hiện

Nếu người đề nghị rút vì sai phân bổ, hồ sơ thay thế phải nêu rõ quan hệ với hồ sơ đã rút. Liên kết lịch sử có tác dụng giải thích nguồn gốc, **không tự chuyển quyết định duyệt cũ thành quyền thực hiện cho nội dung mới**.

Theo chính sách giả lập của bài, hồ sơ mới được đánh giá lại và phê duyệt lại. Đặc biệt, thay đổi số tiền, bên chịu phí, đối tượng nhận hoặc dòng dịch vụ là thay đổi trọng yếu; không được đổi nội dung dưới cùng phiên bản đã duyệt. Hồ sơ đã rút không được mở lại chỉ để dùng số phê duyệt cũ.

## 7. Sản phẩm mẫu: rút một yêu cầu hoàn đã được phê duyệt

### 7.1. Dữ kiện độc lập của ca

Cơ sở giả lập `CS-MAU` có hồ sơ `HS-MAU-10`, lịch hẹn `LH-MAU-10`, lượt khám `LK-MAU-10`, dòng dịch vụ `DV-MAU-10`. Việc hủy dòng dịch vụ đã được xử lý ở luồng khác. Bài này không xét điều kiện chuyên môn để hủy dịch vụ và không thay đổi kết quả nếu có.

Bộ phận phụ trách đã xác nhận **hạn mức đủ điều kiện hoàn trong dữ liệu bài tập** cho nhóm dòng phí nguồn là 1.200.000 đồng, với phân bổ cố định:

- Phần người bệnh, ký hiệu **NB**: 700.000 đồng.
- Phần bên bảo hiểm giả lập, ký hiệu **BH**: 500.000 đồng.

BH trong ca là một bên thanh toán mô phỏng; không khẳng định quyền lợi hoặc thủ tục của một chương trình bảo hiểm thực tế. Hạn mức trên đã được xác lập từ hồ sơ nguồn giả lập, không được suy ra chỉ từ việc đã duyệt hoàn. Mỗi phần phải theo đúng bên và phạm vi đủ điều kiện; phần BH còn dư không tự trở thành phần trả cho NB.

Sổ theo dõi trước khi xử lý đề nghị rút:

| Khoản mục | NB | BH | Tổng cộng |
|---|---:|---:|---:|
| Hạn mức đủ điều kiện hoàn | 700.000 | 500.000 | 1.200.000 |
| Đã hoàn có xác nhận từ hồ sơ trước | 200.000 | 0 | 200.000 |
| Giữ chỗ của yêu cầu khác `YC-KHAC` | 150.000 | 0 | 150.000 |
| Giữ chỗ của yêu cầu đang xét `YC-HT-010/v1` | 350.000 | 100.000 | 450.000 |
| Còn có thể đề nghị hoàn | 0 | 400.000 | 400.000 |

Đơn vị tất cả các bảng số liệu là **đồng giả lập**, không có phần thập phân. Không cộng các nhánh A, B, C bên dưới với nhau; mỗi nhánh bắt đầu từ bảng dữ liệu gốc này.

Công thức đối chiếu theo từng bên `b`:

```text
Còn có thể đề nghị_b
  = Hạn mức đủ điều kiện_b
  - Đã hoàn có xác nhận_b
  - Giữ chỗ còn hiệu lực_b
```

Phần giữ chỗ còn hiệu lực bao gồm cả phần đang chờ làm rõ. Cùng một khoản không đồng thời được tính là “đã hoàn” và “đang giữ chỗ”. Nếu kết quả âm, cần ghi nhận chênh lệch và làm rõ nguồn, không tự đưa số âm về 0 để che sai lệch.

### 7.2. Chuỗi sự kiện chung trước khi phân nhánh

| Thứ tự | Sự kiện giả lập | Kết quả và liên kết |
|---|---|---|
| E01 | Tạo `YC-HT-010/v1` cho NB 350.000 và BH 100.000 | Liên kết đúng hồ sơ nguồn, ghi khoản giữ chỗ `GC-010` |
| E02 | Vai trò kiểm tra xác nhận đủ dữ kiện theo chính sách | Bổ sung kết quả kiểm tra, không thay nội dung v1 |
| E03 | `DUYET-02` phê duyệt v1 | Quyết định `QD-DUYET-010`, số tiền 450.000 |
| E04 | Vai trò tiếp nhận đề nghị rút do phát hiện hồ sơ có khả năng trùng | Tạo `DNR-010`, trạng thái chờ quyết định rút; chưa kết luận trùng chỉ từ cùng mã người bệnh |
| E05 | Vai trò đối chiếu tập hợp chứng cứ và trạng thái công việc | Rẽ nhánh A, B hoặc C theo kết luận có căn cứ |

### 7.3. Nhánh A: đủ căn cứ chưa chi và rút hợp lệ

Chứng cứ giả lập `CC-CHUACHI-010` xác nhận chưa chi cho đủ 350.000 NB và 100.000 BH của v1. Người phụ trách công việc xác nhận công việc chi của hồ sơ này không còn tiếp tục dựa trên quyết định duyệt cũ. Phiên bản yêu cầu và phân bổ chưa thay đổi. Người quyết định rút có thẩm quyền, độc lập với người đề nghị.

Các kết quả nghiệp vụ cần ghi nhận:

1. Ban hành `QD-RUT-010`, dẫn tới đề nghị rút, căn cứ chưa chi và `QD-DUYET-010`.
2. Ghi yêu cầu đã rút; giữ nguyên các sự kiện E01–E05 và nội dung quyết định duyệt cũ.
3. Giải phóng `GC-010`: NB 350.000, BH 100.000, đúng một lần.
4. Không thay đổi khoản đã hoàn 200.000 hoặc khoản giữ chỗ 150.000 của `YC-KHAC`.
5. Không khôi phục dịch vụ, mở lại lượt khám, sửa hồ sơ người bệnh hoặc sửa kết quả.

| Khoản mục sau nhánh A | NB | BH | Tổng cộng |
|---|---:|---:|---:|
| Hạn mức đủ điều kiện hoàn | 700.000 | 500.000 | 1.200.000 |
| Đã hoàn có xác nhận | 200.000 | 0 | 200.000 |
| Giữ chỗ còn hiệu lực | 150.000 | 0 | 150.000 |
| Còn có thể đề nghị hoàn | 350.000 | 500.000 | 850.000 |

Tổng hạn mức còn có thể đề nghị tăng 450.000 đồng, bằng khoản vừa giải phóng. Đây không phải ghi nhận dòng tiền mới. Cơ sở vẫn cần luồng xử lý riêng nếu sau này lập yêu cầu hoàn thay thế.

### 7.4. Nhánh B: tình trạng chi chưa xác định

Nguồn theo dõi đang có kết luận không thống nhất, hoặc chỉ phần NB có xác nhận chưa chi. Không được lựa chọn nguồn thuận lợi hơn để tuyên bố toàn bộ yêu cầu đã rút.

- Hồ sơ chuyển **chờ làm rõ**, ghi người phụ trách và phạm vi chưa được xác nhận.
- `GC-010` vẫn bảo lưu 450.000 đồng trong ca rút toàn bộ.
- Khoản đã hoàn giữ nguyên 200.000, khoản giữ chỗ còn hiệu lực tổng cộng 600.000, hạn mức còn có thể đề nghị vẫn là 400.000 đồng.
- Không tạo hồ sơ thay thế chiếm thêm chính 450.000 đồng này khi chưa giải quyết trùng phạm vi.
- Không dùng một mốc thời gian trôi qua làm chứng cứ chưa chi.

Thông báo nội bộ phù hợp là “Đã tiếp nhận đề nghị rút; chưa có quyết định rút do còn đối chiếu phần BH”. Không thông báo “đã hủy hoàn thành công” rồi mới đi tìm chứng cứ.

### 7.5. Nhánh C: xác nhận đã chi đủ 450.000 đồng

Chứng cứ giả lập `CC-DACHI-010` xác nhận đủ NB 350.000 và BH 100.000 đã được chi. Hồ sơ không còn thuộc nhánh rút yêu cầu chưa chi.

- Không phê duyệt rút theo `POL-RUT-01/v2` cho toàn bộ khoản đó.
- Ghi nhận kết quả đã chi theo chứng cứ; chuyển khoản 450.000 từ giữ chỗ sang đã hoàn trong sổ theo dõi giả lập, không cộng trùng hai nhóm.
- Bảo lưu chuỗi phê duyệt và đề nghị rút chưa được chấp thuận.
- Mở hoặc liên kết hồ sơ đối chiếu nếu lý do “có khả năng trùng” vẫn cần làm rõ. Việc này không đồng nghĩa đã thu hồi được tiền hoặc đã hủy một giao dịch thực tế.

| Khoản mục sau nhánh C | NB | BH | Tổng cộng |
|---|---:|---:|---:|
| Hạn mức đủ điều kiện hoàn | 700.000 | 500.000 | 1.200.000 |
| Đã hoàn có xác nhận | 550.000 | 100.000 | 650.000 |
| Giữ chỗ của `YC-KHAC` | 150.000 | 0 | 150.000 |
| Còn có thể đề nghị hoàn | 0 | 400.000 | 400.000 |

Tổng 650.000 đã hoàn + 150.000 đang giữ + 400.000 còn có thể đề nghị = 1.200.000 đồng. Không có căn cứ để tăng hạn mức còn có thể đề nghị chỉ vì người lập muốn rút yêu cầu.

### 7.6. Điểm thiết kế và tiêu chí chấp nhận

- **Đúng đối tượng:** Từ yêu cầu rút có thể lần về yêu cầu hoàn, phiên bản, dòng dịch vụ và phần NB/BH; cùng người bệnh chưa đủ để xác định trùng.
- **Đúng chứng cứ:** Chỉ nhánh A được gắn trạng thái đã rút. Nhánh B giữ bảo lưu; nhánh C không dùng luồng rút chưa chi.
- **Đúng tiền:** Các bảng cân đối được theo từng bên; không dùng số BH bù vào khoảng thiếu của NB.
- **Đúng lịch sử:** `QD-DUYET-010` còn nguyên sau nhánh A; quyết định rút nối tiếp chứ không thay thế nội dung quyết định duyệt.
- **Đúng một lần:** Gửi lặp đề nghị trong nhánh A không làm hạn mức tăng từ 850.000 thành 1.300.000.
- **Đúng phạm vi:** Trạng thái lịch hẹn, lượt khám, chỉ định/dịch vụ và kết quả không tự thay đổi bởi quyết định rút hoàn.


### 7.7. Bộ tiêu chí nghiệm thu đầu-cuối

Sản phẩm đặc tả của ca gồm bảng quyết định ở mục 4.2, chuỗi E01–E05, quyết định và bảng đối chiếu cho từng nhánh A/B/C, kèm các tiêu chí dưới đây. Mỗi dòng là một ca kiểm thử độc lập dùng lại dữ kiện gốc; không thực hiện nối tiếp ba nhánh.

| Mã | Cho trước (Given) | Khi (When) | Thì (Then) |
|---|---|---|---|
| AC-01 | Đầu vào đã kiểm định của nhánh A bao phủ v1, NB 350.000, BH 100.000; đủ quyền và xác nhận công việc không tiếp tục | Người có thẩm quyền ghi quyết định rút | Có QD-RUT-010 liên kết QD-DUYET-010; GC-010 được giải phóng một lần; còn có thể đề nghị NB 350.000, BH 500.000 |
| AC-02 | Nhánh B chỉ có kết luận chưa chi của phần NB, BH chưa rõ | Tiếp nhận đề nghị rút toàn bộ | Chờ làm rõ; GC-010 vẫn giữ 450.000; chưa có quyết định rút hiệu lực; tổng còn có thể đề nghị 400.000 |
| AC-03 | Đầu vào đã kiểm định của nhánh C xác nhận đã chi đủ 450.000 | Xem xét đề nghị rút toàn bộ | Không chấp thuận theo luồng chưa chi; tổng đã hoàn 650.000, đang giữ 150.000, còn có thể đề nghị 400.000 |
| AC-04 | Nhánh A đã có QD-RUT-010 hiệu lực và số cuối 850.000 | Nhận lại cùng đề nghị hoặc đề nghị khác trùng đúng phạm vi | Liên kết quyết định đã có; không tạo hiệu lực rút hay biến động GC-010 lần hai; tổng vẫn 850.000 |
| AC-05 | Chỉ vai trò tiếp nhận đang xem hồ sơ nhánh A | Vai trò đó đề nghị tự phê duyệt rút | Không cho ban hành quyết định; không đổi khoản giữ chỗ; ghi sự kiện bị từ chối đúng phạm vi và chuyển người có thẩm quyền |

Ba lựa chọn thiết kế cần bảo vệ khi bàn giao:

1. **Kết luận có phạm vi và phiên bản:** Tổng 450.000 khớp chưa đủ nếu hai bên NB/BH hoặc phiên bản khác nhau; nhờ vậy không dùng bằng chứng của phần này cho phần khác.
2. **Quyết định rút nối vào lịch sử duyệt:** Giữ được lý do vì sao hồ sơ từng được phép xử lý và vì sao sau đó không còn hiệu lực cho công việc tiếp theo, thay vì làm mất trách nhiệm phê duyệt.
3. **Theo dõi giữ chỗ tách khỏi đã hoàn:** Phân biệt nhánh A làm tăng hạn mức còn có thể đề nghị với nhánh C chỉ chuyển nhóm theo dõi; tránh báo cáo nhầm một thay đổi hành chính thành dòng tiền.

## 8. Quyền truy cập và phân tách trách nhiệm

Các vai trò dưới đây chỉ là thiết kế giả lập. Quyền thực tế của cơ sở cần được xác nhận riêng; không mặc định mọi thu ngân có cùng thẩm quyền.

| Vai trò | Quyền phục vụ nghiệp vụ trong bài | Giới hạn |
|---|---|---|
| Tiếp nhận/CSKH | Xem tóm tắt đúng phạm vi, ghi đề nghị rút và lý do | Không tự xác nhận chưa chi, không tự phê duyệt rút |
| Nhân viên quản lý hồ sơ hoàn | Kiểm tra mã nguồn, phiên bản, phân bổ; chuẩn bị hồ sơ quyết định | Không sửa quyết định phê duyệt cũ hoặc chứng cứ chi |
| Người có thẩm quyền quyết định | Xem đủ căn cứ trong phạm vi; chấp thuận hoặc không chấp thuận rút | Không tự duyệt đề nghị do mình lập trong chính sách giả lập |
| Vai trò đối chiếu | Kết luận tình trạng chứng cứ chi theo trách nhiệm và phạm vi được giao | Không thay kết luận cũ mà không có ghi nhận bổ sung; không tự tạo quyền rút |
| Kiểm soát/kiểm toán được phân quyền | Đọc chuỗi sự kiện và báo cáo biến động hạn mức liên quan | Không dùng quyền đọc để sửa lịch sử |
| Người bệnh hoặc đại diện hợp lệ trong bối cảnh giả lập | Được cung cấp thông tin phù hợp về hồ sơ liên quan qua kênh được phê duyệt | Không xem dữ liệu người khác, dữ liệu nội bộ thừa hoặc chi tiết nghiệp vụ của bên thứ ba |

Màn hình thông thường chỉ cần trạng thái, phạm vi, số tiền theo bên, lý do phù hợp và công việc tiếp theo. Nhật ký chi tiết và căn cứ hạn chế truy cập chỉ dành cho người cần dùng. Không đưa dữ liệu lâm sàng vào lý do rút nếu chỉ cần ghi “hồ sơ hoàn trùng phạm vi” hoặc “cần xác minh phân bổ phí”.

## 9. Tình huống đồng thời và chứng cứ đến muộn

### 9.1. Hai người cùng đề nghị rút

Hai đề nghị có thể cùng nhắm tới `YC-HT-010/v1`. Hệ thống nghiệp vụ phải cho biết đã tồn tại đề nghị đang mở hoặc quyết định đã có. Một lần xét duyệt hợp lệ chỉ tạo một hiệu lực rút và một biến động giải phóng `GC-010`; các lần gửi còn lại liên kết tới kết quả đó. Không sửa số tiền đã giải phóng bằng cách cộng tiếp từng lần nhận yêu cầu.

### 9.2. Phiên bản thay đổi trong lúc xem xét

Nếu phân bổ phí hoặc yêu cầu được thay đổi qua một phiên bản mới trước khi có quyết định rút, chứng cứ và đề nghị đang nhắm vào v1 có thể không còn đủ căn cứ cho phiên bản hiện hành. Chuyển sang chờ làm rõ, nêu rõ sai lệch phiên bản và yêu cầu người có trách nhiệm đánh giá lại. Không tự áp quyết định dự kiến của v1 lên nội dung mới.

### 9.3. Công việc chi và đề nghị rút cùng đang được xem xét

Thời điểm nhận đề nghị rút không đủ xác định quyền ưu tiên. Trước khi quyết định có hiệu lực phải có kết luận nghiệp vụ thống nhất về phần đang xét và việc không tiếp tục công việc chi. Nếu bộ phận liên quan chưa xác nhận được điều này, giữ trạng thái chờ làm rõ. Bài không đưa ra cách kỹ thuật để ngăn hoặc hủy một giao dịch thanh toán.

### 9.4. Chứng cứ đã chi xuất hiện sau khi ghi đã rút

Đây là tình huống cần kiểm soát ngoại lệ, không phải lý do xóa quyết định rút khỏi lịch sử.

1. Ghi sự kiện nhận chứng cứ muộn, phân biệt lúc sự việc xảy ra và lúc hồ sơ được ghi nhận.
2. Liên kết cả quyết định rút và chứng cứ mới, giữ nguyên bản đã ghi.
3. Chuyển hồ sơ liên quan sang đối chiếu chênh lệch; chưa cấp thêm hạn mức hoàn cho phần tranh chấp khi chưa làm rõ.
4. Nếu phần giữ chỗ từng được giải phóng đã được yêu cầu khác sử dụng, ghi rõ xung đột hạn mức và người chịu trách nhiệm xử lý; không âm thầm lấy phần của yêu cầu khác để che lệch.
5. Mọi đính chính tiếp theo phải có lý do, căn cứ và thẩm quyền riêng. Không coi việc đổi trạng thái hành chính là đã đảo được khoản chi.

## Lỗi thường gặp và cách sửa

| Sai sót | Hậu quả trong nghiệp vụ y tế | Đặc tả đúng hơn |
|---|---|---|
| Dùng “chưa có dòng chi” làm điều kiện duy nhất | Giải phóng hạn mức khi khoản chi còn chưa rõ | Yêu cầu kết luận chưa chi cho đúng phạm vi và xác nhận công việc chi không tiếp tục |
| Chấp thuận rút rồi xóa toàn bộ phê duyệt | Không chứng minh được ai đã cho phép nội dung nào | Giữ quyết định duyệt theo phiên bản, thêm quyết định rút và liên kết |
| Rút yêu cầu hoàn đồng thời khôi phục dịch vụ | Tạo công việc chuyên môn ngoài yêu cầu hành chính | Tách các vòng đời, chỉ thay đối tượng được phép |
| Giải phóng cả các khoản của cùng người bệnh | Làm sai nhiều lượt khám hoặc nhiều bên thanh toán | Giải phóng theo mã khoản giữ chỗ và yêu cầu nguồn |
| Gửi lặp làm tăng hạn mức nhiều lần | Có thể lập nhiều hồ sơ hoàn trên cùng phần tiền | Một hiệu lực rút cho một phạm vi; các lần lặp dùng kết quả gốc |
| Coi đã duyệt là đã chi | Báo sai số tiền thực tế đã hoàn | Theo dõi chứng cứ chi độc lập với quyết định phê duyệt |
| Chuyển phần BH sang NB cho đủ tổng | Sai trách nhiệm tài chính dù tổng tiền vẫn khớp | Đối chiếu riêng từng bên và giữ phiên bản phân bổ |
| Tạo hồ sơ mới rồi dùng lại quyết định duyệt cũ | Nội dung mới chưa được người có thẩm quyền xét | Hồ sơ mới có liên kết nguồn và chuỗi phê duyệt mới |
| Tự ghi chưa chi sau khi hết hạn chờ | Biến thời gian trôi qua thành chứng cứ không tồn tại | Hết hạn chỉ kích hoạt nhắc việc hoặc chuyển cấp xử lý nội bộ |

## Bài thực hành

Các bài dưới đây độc lập với ca xuyên suốt và độc lập với nhau. Chỉ dùng dữ liệu trong từng bài, không cộng dồn kết quả giữa các bài.

### Bài 1. Chọn nhánh quyết định

Yêu cầu giả lập `YC-BT-01/v1` đã duyệt 300.000 đồng, có giữ chỗ đủ 300.000. Người lập đề nghị rút. Màn hình tóm tắt chưa hiển thị kết quả chi, nhưng vai trò đối chiếu chưa xác nhận được tình trạng công việc chi.

- Có thể gắn “đã rút” không?
- Khoản 300.000 cần được thể hiện thế nào?
- Nêu hai dữ kiện còn thiếu cho việc xét rút.

### Bài 2. Đối chiếu theo bên chịu phí

Một nhóm phí giả lập có hạn mức NB 600.000 và BH 400.000. Đã hoàn có xác nhận NB 100.000, BH 0. Yêu cầu cần rút đang giữ NB 200.000, BH 100.000. Một yêu cầu khác giữ NB 50.000, BH 150.000. Toàn bộ điều kiện rút hợp lệ đã được xác nhận cho yêu cầu cần rút.

- Tính hạn mức còn có thể đề nghị trước và sau rút theo NB, BH, tổng cộng.
- Chỉ rõ khoản nào không được thay đổi.
- Nếu nhận lặp cùng đề nghị rút, kết quả sau rút thay đổi thế nào?

### Bài 3. Giữ lịch sử và xử lý phần đã chi

`YC-BT-03/v1` được duyệt NB 240.000 và BH 160.000. Sau khi nhận đề nghị rút toàn bộ, xuất hiện chứng cứ xác nhận phần NB đã chi; phần BH chưa được kết luận. Người lập đề xuất xóa quyết định duyệt và giảm yêu cầu về 160.000 để tiếp tục rút.

- Nêu ba điểm không đúng trong đề xuất.
- Phân loại riêng phần NB và BH ở mức nghiệp vụ.
- Nếu sau này cần hồ sơ thay thế, quan hệ với v1 và yêu cầu phê duyệt cần được thể hiện ra sao?

### Bài 4. Thiết kế kiểm thử phiên bản, quyền và gửi lặp

Ca độc lập có yêu cầu giả lập `YC-BT-04/v2`, quyết định duyệt `QD-BT-04/v2` và khoản giữ chỗ `GC-BT-04` cho NB 180.000, BH 120.000. Khoản khác `GC-KHAC-04` giữ NB 40.000, BH 60.000 và không thuộc yêu cầu này. Người tiếp nhận `TN-04` được lập đề nghị rút nhưng không có quyền duyệt; `DUYET-04` có quyền quyết định và độc lập với người lập.

- Lượt xem xét A: đầu vào đã kiểm định `KQ-04-A` xác nhận chưa chi và công việc không tiếp tục nhưng chỉ cho **v1**, NB 200.000, BH 100.000.
- Lượt xem xét B: bổ sung `KQ-04-B` đã kiểm định cho đúng **v2**, NB 180.000, BH 120.000, công việc không tiếp tục và mọi điều kiện khác đạt; `TN-04` đề nghị tự duyệt.
- Lượt xem xét C: với cùng `KQ-04-B` còn phù hợp, `DUYET-04` xem xét và quyết định rút.
- Lượt xem xét D: sau quyết định C, nhận lại hai đề nghị nhắm cùng `YC-BT-04/v2` và cùng phạm vi.

Lập bảng bốn dòng A–D nêu kết quả hành chính, biến động giữ chỗ NB/BH và căn cứ phải liên kết. Liệt kê ít nhất năm nhóm dữ liệu cần có để kiểm toán tái dựng quyết định C. Chỉ rõ bản ghi nào phải giữ nguyên; không thiết kế cơ chế thanh toán hay thao tác trên giao dịch thật.

## Đáp án gợi ý bài thực hành

<details>
<summary>Bài 1</summary>

Chưa đủ căn cứ ghi đã rút. Hồ sơ chờ làm rõ, bảo lưu 300.000 trong hạn mức liên quan. Còn thiếu xác nhận chưa chi cho đúng yêu cầu/phiên bản/phạm vi và xác nhận công việc chi không tiếp tục dựa trên phê duyệt cũ. Ngoài hai dữ kiện này vẫn phải kiểm tra quyền, phiên bản và điều kiện quyết định rút; màn hình không có kết quả chi chỉ là tình trạng quan sát.

</details>

<details>
<summary>Bài 2</summary>

Trước rút: NB = 600.000 − 100.000 − 200.000 − 50.000 = 250.000; BH = 400.000 − 0 − 100.000 − 150.000 = 150.000; tổng 400.000.

Sau rút hợp lệ: NB = 600.000 − 100.000 − 50.000 = 450.000; BH = 400.000 − 150.000 = 250.000; tổng 700.000. Chênh lệch tăng 300.000 đúng khoản được giải phóng. Không đổi 100.000 đã hoàn và 200.000 giữ chỗ của yêu cầu khác. Đề nghị gửi lặp không làm tăng thêm hạn mức; tổng vẫn 700.000.

</details>

<details>
<summary>Bài 3</summary>

Không được coi toàn bộ yêu cầu là chưa chi; không được xóa quyết định duyệt; không được sửa ngầm số tiền của v1 đã duyệt để biến nó thành nội dung khác. Phần NB 240.000 phải được phản ánh là đã chi theo chứng cứ và không đồng thời nằm trong giữ chỗ. Phần BH 160.000 chưa rõ nên tiếp tục bảo lưu và làm rõ, chưa giải phóng. Yêu cầu rút toàn bộ chưa đủ điều kiện được chấp thuận theo chính sách giả lập của bài. Hồ sơ thay thế, nếu có căn cứ lập, cần mã/phiên bản riêng, liên kết v1 và lý do thay thế; phê duyệt v1 không tự cho phép thực hiện nội dung mới.

</details>

<details>
<summary>Bài 4. Thiết kế kiểm thử phiên bản, quyền và gửi lặp</summary>

| Lượt | Kết quả | Biến động GC-BT-04 | Căn cứ và giải thích |
|---|---|---|---|
| A | Chờ làm rõ phiên bản/phạm vi | Không giải phóng; giữ NB 180.000, BH 120.000 | Liên kết KQ-04-A và sai lệch v1/v2. Tổng cùng bằng 300.000 không làm hai phân bổ trở thành tương đương |
| B | Không cho TN-04 ban hành quyết định; đề nghị vẫn chờ người có quyền | Không giải phóng; giữ NB 180.000, BH 120.000 | KQ-04-B hợp lệ không thay thế thẩm quyền; ghi lần thử tự duyệt bị từ chối và bàn giao DUYET-04 |
| C | Đã rút theo quyết định mới của DUYET-04 | Giải phóng NB 180.000, BH 120.000 đúng một lần; GC-BT-04 không còn giữ hạn mức | Liên kết đúng YC-BT-04/v2, QD-BT-04/v2, đề nghị rút, KQ-04-B và quyết định rút mới |
| D | Trả/liên kết kết quả đã có | Biến động thêm bằng 0 cho cả hai bên | Hai lần gửi lặp không tạo thêm hiệu lực rút; liên kết về quyết định C để tránh tăng hạn mức trùng |

Các nhóm dữ liệu tối thiểu: (1) yêu cầu và phiên bản; (2) dòng phí/lượt khám nguồn và phân bổ NB/BH; (3) đề nghị rút, lý do và vai trò lập; (4) quyết định duyệt cũ và nội dung được duyệt; (5) kết luận giả lập đúng phạm vi, người xác nhận và thời điểm còn phù hợp; (6) quyết định rút, vai trò quyết định, thời điểm hiệu lực/ghi nhận; (7) khoản giữ chỗ cùng số trước/sau theo bên; (8) các lần gửi lặp và lần bị từ chối quyền. Đề bài chưa cung cấp mã dòng phí/lượt khám thì đặc tả yêu cầu bổ sung liên kết, không tự bịa dữ liệu nguồn.

Giữ nguyên QD-BT-04/v2, nội dung các phiên bản yêu cầu, cả KQ-04-A lẫn KQ-04-B và lịch sử bị từ chối. GC-KHAC-04 vẫn giữ NB 40.000, BH 60.000 vì khác phạm vi. Không suy ra số đã chi hoặc hạn mức nguồn khi đầu vào chưa cung cấp.

</details>

## Câu hỏi tự kiểm tra

1. Tại sao nhãn “đã phê duyệt” không đủ để kết luận đã chi hoặc chưa chi?
2. Khoản giữ chỗ trong bài có phải số tiền bị phong tỏa tại ngân hàng không? Vì sao cần tách hai khái niệm?
3. Sau khi rút có hiệu lực, quyết định duyệt cũ còn ý nghĩa gì nếu không còn dùng để tiếp tục công việc chi?
4. Hai yêu cầu cùng mã hồ sơ người bệnh có đủ căn cứ xem là hoàn trùng không? Cần so sánh thêm những gì?
5. Vì sao rút yêu cầu hoàn không tự khôi phục dịch vụ hoặc sửa phiên bản kết quả?
6. Nếu nhận chứng cứ đã chi sau khi hồ sơ được ghi đã rút, có được xóa quyết định rút và tự tăng/giảm hạn mức cho khớp không?

<details>
<summary>Đáp án câu hỏi tự kiểm tra 1–6</summary>

1. Phê duyệt là quyết định cho nội dung một phiên bản, còn tình trạng chi là kết luận độc lập có căn cứ và phạm vi. Gộp hai lớp khiến hồ sơ được duyệt bị báo nhầm là đã hoàn hoặc bị rút khi chưa đủ điều kiện.
2. Không. Giữ chỗ chỉ chiếm một phần hạn mức trong sổ mô phỏng; tách khái niệm giúp không diễn giải thay đổi hành chính thành biến động tiền thật hoặc quyền thao tác tài khoản.
3. Quyết định cũ chứng minh ai từng cho phép nội dung nào và vào thời điểm nào. Quyết định rút mới kết thúc hiệu lực xử lý tiếp trong phạm vi xác định nhưng không phủ nhận hoặc sửa lại sự kiện phê duyệt trước đó.
4. Chưa đủ. Cần đối chiếu lượt khám, dòng dịch vụ/dòng phí, chứng từ nguồn, phần NB/BH, phạm vi và phiên bản yêu cầu; cùng người bệnh có thể phát sinh nhiều lượt hợp lệ.
5. Yêu cầu hoàn, dịch vụ và kết quả có vòng đời, thẩm quyền và lịch sử riêng. Liên kết tham chiếu không trao quyền thay đổi chuyên môn; khôi phục dịch vụ hay đính chính kết quả cần luồng riêng được phê duyệt phù hợp.
6. Không. Giữ nguyên quyết định và chứng cứ cũ, ghi sự kiện chứng cứ đến muộn, liên kết nguồn mới và mở đối chiếu chênh lệch có người phụ trách. Chưa cấp thêm hạn mức cho phần tranh chấp; mọi đính chính cần căn cứ, lý do và thẩm quyền, vì sửa trạng thái không đảo được khoản chi.

</details>

## Checklist trước khi xuất bản

- [ ] Chỉ dùng mã, người đóng vai và số tiền giả lập; không có dữ liệu người bệnh hoặc tài khoản thanh toán thật.
- [ ] Liên kết được yêu cầu, phiên bản, lượt khám, dòng dịch vụ/dòng phí và quyết định duyệt đúng phạm vi; thiếu dữ liệu thì đánh dấu cần bổ sung, không tự suy ra.
- [ ] Tách rõ trạng thái hành chính, kết luận chi đã kiểm định và trạng thái giữ chỗ; không dùng “đã duyệt” hay màn hình trống làm chứng cứ chưa chi.
- [ ] Nhánh rút hợp lệ có kết luận chưa chi bao phủ đủ NB/BH và xác nhận công việc không tiếp tục; nhánh thiếu/mâu thuẫn giữ chờ làm rõ.
- [ ] Kiểm tra vai trò lập và quyết định độc lập theo chính sách giả lập; lần tự duyệt ngoài quyền bị từ chối và có lưu vết.
- [ ] Giữ nguyên quyết định duyệt cũ, thêm quyết định rút có lý do, căn cứ, người chịu trách nhiệm và mốc hiệu lực/ghi nhận.
- [ ] Đối chiếu hạn mức trước/sau riêng NB/BH; tổng các nhóm khớp nguồn, không bù chéo hoặc âm thầm đưa chênh lệch âm về 0.
- [ ] Gửi lặp không tạo thêm hiệu lực rút hoặc giải phóng lần hai; khoản giữ chỗ của yêu cầu khác không thay đổi.
- [ ] Phần đã chi chỉ chuyển từ giữ chỗ sang đã hoàn theo đầu vào đã kiểm định, không tính hai lần hoặc gọi là rút chưa chi.
- [ ] Có ca phiên bản cũ và chứng cứ muộn; giữ lịch sử, ghi người phụ trách đối chiếu và bảo lưu phần tranh chấp đúng phạm vi.
- [ ] Lịch hẹn, lượt khám, dịch vụ, hồ sơ người bệnh và kết quả không tự thay đổi khi rút yêu cầu hoàn.
- [ ] Thông báo phân biệt tiếp nhận đề nghị với rút có hiệu lực; phần người dùng được xem không lộ nhật ký chi tiết ngoài quyền, không có thao tác thanh toán thật.

### Câu hỏi cần trả lời trước khi chốt đặc tả

- Nhân viên đang yêu cầu rút hồ sơ hành chính hay đang nhầm với xử lý một khoản chi đã xảy ra?
- Căn cứ nào xác nhận chưa chi, bao phủ số tiền nào, bên nào và phiên bản nào?
- Ai xác nhận công việc chi không còn tiếp tục; nếu chưa xác nhận được thì ai làm rõ tiếp?
- Yêu cầu đã có quyết định rút chưa; các lần gửi lặp liên kết về đâu?
- Khoản giữ chỗ nào được giải phóng, số trước/sau theo từng bên có đối chiếu được không?
- Có giữ nguyên người duyệt, nội dung được duyệt và chuỗi đính chính không?
- Rút hoàn có vô tình làm thay đổi lịch hẹn, lượt khám, dịch vụ hoặc kết quả không?
- Nếu chứng cứ đến muộn làm thay đổi kết luận, có ghi ngoại lệ và bảo toàn được lịch sử không?

## Tài liệu tham khảo

Các nguồn sau cung cấp khái niệm về công việc, nguồn gốc phiên bản và kiểm toán. **Quy tắc rút, khoản giữ chỗ, công thức và chính sách `POL-RUT-01/v2` trong bài là mô hình nghiệp vụ giả lập do bài xây dựng**, không phải quy trình hoàn tiền được các nguồn này ban hành.

1. [HL7 FHIR R4 — Task](https://hl7.org/fhir/R4/task.html): mô tả công việc và trạng thái thực hiện; phân biệt theo dõi công việc với chi tiết nghiệp vụ của đối tượng liên quan. Nguồn này giúp đặt tên và tách vòng đời, không chứng minh một khoản tiền chưa được chi.
2. [HL7 FHIR R4 — Provenance](https://hl7.org/fhir/R4/provenance.html): theo dõi hoạt động và tác nhân tạo hoặc thay đổi một phiên bản tài nguyên; hỗ trợ tham chiếu rõ phiên bản khi cần truy nguồn. Bài vận dụng tư duy truy nguồn để liên kết yêu cầu, quyết định duyệt và quyết định rút.
3. [HL7 FHIR R4 — AuditEvent](https://hl7.org/fhir/R4/auditevent.html): cung cấp mô hình ghi sự kiện phục vụ kiểm toán và nhấn mạnh tính toàn vẹn của bản ghi. Bài dùng khái niệm này để phân biệt nhật ký sự kiện với trạng thái hiện tại; nhật ký không thay thế chứng cứ chi và không tự tạo hiệu lực phê duyệt.

Các tên trường và trạng thái nội bộ trong bài không phải bộ ánh xạ FHIR. Việc tuân thủ một chuẩn dữ liệu không tự xác lập quyền hoàn, quyền rút hay thẩm quyền quyết định của một cơ sở cụ thể.
