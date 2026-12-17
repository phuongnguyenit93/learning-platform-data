# Đồng bộ danh sách công việc từ HIS/RIS đến thiết bị

> **Trọng tâm bài học:** Đối soát danh sách công việc tại điểm cuối mô phỏng bằng đúng phạm vi, phiên bản và năm lớp bằng chứng. **Nguyên tắc cốt lõi:** Đã gửi, có biên nhận, đã áp dụng, đã quan sát và nhận trách nhiệm là các kết luận riêng; không dùng một lớp để tự tạo thực hiện, kết quả hoặc nghĩa vụ tiền.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Tách gửi, nhận kỹ thuật, áp dụng bản ghi, quan sát danh sách và nhận trách nhiệm nghiệp vụ bằng bằng chứng riêng.
- Mô tả khóa, phạm vi, nguồn và phiên bản của một dòng công việc trước khi đồng bộ.
- Đối chiếu danh sách kỳ vọng với danh sách đã quan sát mà không lấy ACK thay cho bằng chứng hiển thị.
- Xử lý đổi lịch, rút dòng, gửi lặp, phản hồi cũ và mất kết nối mà vẫn giữ chủ việc.
- Tách số bản tin, số dòng, số công việc và các khoản phí/thu/hoàn trong ca giả lập.

## 1. Phạm vi: đồng bộ bản ghi không phải điều khiển hoạt động thực tế

Một dòng công việc đã rời HIS hoặc RIS chưa chắc đã xuất hiện ở điểm nhận. Dòng đã xuất hiện cũng chưa chắc là phiên bản hiện hành, được đúng người nhận trách nhiệm hoặc đã được thực hiện. Khi hệ thống gộp các sự kiện ấy thành một cờ “đã đồng bộ”, người điều phối khó biết đang thiếu bằng chứng ở đâu và ai cần xử lý tiếp.

Bài học thuộc **Luồng hình ảnh** của `BUSINESS_DOMAIN_HEALTHCARE`, nối dữ liệu từ hồ sơ, lịch hẹn, lượt, chỉ định và công việc tới đầu ra và viện phí/bảo hiểm. Kiến thức BA nền tảng đã có trong `BUSINESS_ANALYSIS`. Ở đây, trọng tâm là hợp đồng dữ liệu, phiên bản, bằng chứng phản hồi, quyền và đối soát của danh sách công việc.

> **Giới hạn bắt buộc:** Toàn bộ cơ sở, tài khoản, mã, sự kiện, mốc giờ và số tiền bên dưới đều giả lập. “Thiết bị” trong đề bài chỉ được biểu diễn bằng **điểm cuối mô phỏng `EP-DEMO-04` có một danh sách bản ghi**. Bài không hướng dẫn kết nối, cấu hình, điều khiển hoặc vận hành thiết bị y tế thật; không đưa thông số, thủ thuật, chỉ định hình ảnh theo tình trạng người bệnh, diễn giải ảnh, chẩn đoán hay điều trị. Những xác nhận thuộc thẩm quyền chuyên môn là đầu vào có sẵn từ nguồn được phép, không do danh sách công việc suy ra. Không gửi bản tin, đặt lịch hoặc xử lý hồ sơ thật theo bài học này.

Trong ca học tập, HIS giữ hồ sơ, lượt, yêu cầu đã được xác nhận và tham chiếu tài khoản; RIS quản lý lịch dịch vụ và phân công công việc; điểm cuối mô phỏng chỉ giữ bản chiếu được phép nhận. Đây là phân công nguồn của ví dụ, không phải quy tắc mọi cơ sở phải tuân theo.

## 2. Tách đối tượng trước khi thiết kế một nút “Đồng bộ”

### 2.1. Một chuỗi có nhiều mã độc lập

| Đối tượng | Câu hỏi nó trả lời | Mã giả lập | Không được suy ra |
|---|---|---|---|
| Hồ sơ người bệnh | Bản ghi nào đại diện cho chủ thể trong cơ sở? | `HS-D04` | Không phải mã lịch hoặc mã công việc |
| Lượt phục vụ | Yêu cầu thuộc ngữ cảnh tiếp nhận nào? | `LK-D04` | Lượt đã kết thúc không chứng minh hết nợ |
| Chỉ định/yêu cầu | Phạm vi dịch vụ nào đã được nguồn có quyền xác nhận? | `CD-X`, `CD-Y` | Có chỉ định không chứng minh nơi nhận đã chấp nhận |
| Lịch dịch vụ | Thời gian dự kiến nào đã được xác nhận? | `LICH-X/v1`, `/v2` | Đổi lịch không tạo thêm dịch vụ |
| Công việc | Phần việc nào cần một đầu mối chịu trách nhiệm? | `CV-X`, `CV-Y` | Bản sao trên hai màn hình không tạo hai việc |
| Bản phát hành danh sách | Tập dữ liệu nào được chốt cho điểm nhận và thời điểm nào? | `DS-04/v1`, `/v2` | Một bản phát hành không phải một ca thực hiện |
| Dòng danh sách | Một công việc được trình bày ở điểm nhận thế nào? | `ROW-X/r1`, `/r2` | Một dòng hiển thị không phải bằng chứng đã làm |
| Thông điệp và lần gửi | Nội dung nào được chuyển, đã thử chuyển bao nhiêu lần? | `G-01`, `LGUI-01` | Gửi lại không tạo công việc mới |
| Biên nhận kỹ thuật | Điểm nhận đã ghi nhận thông điệp gì? | `ACK-G01` | Không tự chứng minh đã cập nhật danh sách |
| Xác nhận nghiệp vụ | Ai nhận đúng phần việc và phiên bản nào? | `NHAN-CVX-r2` | Không tự chứng minh đã bắt đầu hoặc hoàn thành |
| Đầu ra | Bản ghi kết quả nào do nguồn được phép cung cấp? | `OUT-X/v1` | Không được tạo chỉ vì có ACK |
| Chứng từ tài chính | Nghĩa vụ, thu, điều chỉnh và hoàn nào có căn cứ? | `PG-X`, `THU-04` | Số lần đồng bộ không phải số lần tính phí |

Khóa để đối chiếu một dòng cần chứa **phạm vi cấp mã và mã công việc**, không chỉ một chuỗi ngắn như `X`. Nếu hai cơ sở đều có công việc `CV-01`, chúng không tự trở thành cùng một đối tượng. Cũng không ghép dòng bằng tên hiển thị, ngày sinh hoặc vị trí thứ ba trong danh sách.

### 2.2. Một dòng có thể được hiển thị nhiều lần mà vẫn là một việc

`CV-X` có thể xuất hiện ở màn hình điều phối và điểm cuối mô phỏng. Mỗi nơi có bản chiếu riêng, thời điểm cập nhật riêng, quyền riêng. BA cần hỏi màn hình đó là nguồn quyết định hay chỉ là nơi phản ánh.

Trong ca này:

- HIS là nguồn của quan hệ `HS-D04`–`LK-D04`–`CD-X` đã được xác nhận.
- RIS là nguồn của lịch và phân công `CV-X` tới phạm vi điểm nhận.
- `EP-DEMO-04` là nguồn của bằng chứng đã áp dụng bản chiếu tại chính nó.
- Người được giao ở nơi nhận là nguồn của xác nhận nhận trách nhiệm nghiệp vụ.
- Viện phí là nguồn của nghĩa vụ và giao dịch tiền.

Không có nơi nào được quyền dùng trạng thái của mình để viết thay mọi nguồn còn lại.

## 3. Năm lớp bằng chứng cần được đặt tên khác nhau

| Lớp bằng chứng | Nội dung đủ để kết luận trong ca | Cách diễn đạt được phép | Kết luận vượt quá bằng chứng |
|---|---|---|---|
| Đã gửi | Mã thông điệp, đích, bản phát hành, dấu nội dung, lần gửi và thời điểm | “Đã gửi `G-02` tới điểm mô phỏng” | “Điểm nhận đã có lịch mới” |
| Nhận kỹ thuật | Biên nhận đúng thông điệp và dấu nội dung, kết quả tiếp nhận | “Điểm nhận đã ghi nhận `G-02`” | “Tất cả dòng đã áp dụng” |
| Đã áp dụng | Kết quả từng dòng hoặc bản chốt có phạm vi và phiên bản rõ | “`ROW-X/r2` đã được áp dụng” | “Người được giao đã đọc và nhận việc” |
| Đã quan sát danh sách | Ảnh chụp danh sách theo đúng điểm, bộ lọc, quyền, mốc dữ liệu | “Tại 08:13, danh sách hiện hành gồm `CV-X/r2`” | “Dữ liệu chắc chắn vẫn mới ở mọi thời điểm sau đó” |
| Nhận trách nhiệm | Xác nhận đúng người có quyền, công việc, phạm vi và phiên bản | “Vai trò N đã nhận `CV-X/r2`” | “Dịch vụ đã thực hiện hoặc có kết quả” |

**ACK** trong bài chỉ là tên gọi ngắn của biên nhận kỹ thuật. Nếu sản phẩm dùng từ ACK cho nghĩa khác, hợp đồng phải định nghĩa lại rõ. Không đoán ý nghĩa chỉ từ tên nhãn.

Có hai bằng chứng tưởng giống nhưng không thay thế nhau:

1. Điểm nhận báo đã áp dụng dòng đúng phiên bản nhưng màn hình người dùng đang lọc sai ngày: vấn đề là bản chiếu/điều kiện quan sát, chưa đủ kết luận mất bản ghi.
2. Màn hình còn hiện dòng cũ trong lúc đã có ACK cho bản mới: chưa chứng minh bản mới đã được áp dụng, cũng chưa chứng minh dữ liệu nguồn sai.

Muốn đóng một hồ sơ lệch, cần ghi rõ lệch ở lớp nào và dùng bằng chứng đúng lớp ấy để kiểm lại.

## 4. Hợp đồng của một dòng danh sách

Bảng dưới là **từ điển nghiệp vụ minh họa**, không phải định dạng giao tiếp hay cấu hình để nối thiết bị.

| Nhóm dữ kiện | Dữ kiện cần chốt | Vì sao cần |
|---|---|---|
| Định danh | Cơ sở cấp mã, mã công việc, mã yêu cầu, mã lượt, tham chiếu hồ sơ | Không nối nhầm một mã có cùng hình thức |
| Phiên bản | Phiên bản công việc, lịch, bản phát hành và phạm vi liên kết | Nhận diện phản hồi đúng bản hay bản cũ |
| Phạm vi | Điểm nhận mô phỏng, đơn vị, ngày phục vụ, nhóm quyền được xem | Không gửi hoặc đối soát toàn bộ cơ sở khi chỉ được giao một phần |
| Ý định dữ liệu | Thêm dòng, thay bản chiếu hoặc rút dòng khỏi phạm vi | Phân biệt rút khỏi danh sách với xóa lịch sử yêu cầu |
| Nguồn | Hệ thống sở hữu, sự kiện căn cứ, người/nhóm phê duyệt | Truy được ai có quyền khẳng định dữ kiện |
| Thời gian | Hiệu lực tại nguồn, phát hành, gửi, nhận và áp dụng | Không dùng thứ tự tới làm thứ tự hiệu lực |
| Nội dung tối thiểu | Mã và nhãn giả lập cần cho việc nhận; không sao chép toàn bộ hồ sơ | Giới hạn dữ liệu theo mục đích |
| Đối chiếu | Mã tương quan, dấu nội dung, bản trước, số dòng kỳ vọng theo phạm vi | Phân biệt gửi lặp với thay đổi thực |
| Trách nhiệm | Chủ điều phối, đầu mối tiếp nhận, chủ hồ sơ lệch | Tránh một cảnh báo không ai xử lý |
| Phản hồi | Kết quả từng dòng, mã lý do hành chính, mốc quan sát và người xác nhận | Không dùng một ACK tổng thay mọi kết quả |

### 4.1. Cùng khóa và cùng nội dung khác với cùng khóa nhưng nội dung đổi

Nếu `G-01` đã đại diện cho `DS-04/v1`, lần chuyển lại đúng nội dung phải tìm về thông điệp ấy. Không coi mất phản hồi là lý do tạo thêm `CV-X`.

Nếu người gửi giữ mã `G-01` nhưng đổi lịch từ 09:00 sang 09:15, đó là xung đột định danh thông điệp trong mô hình này. Không âm thầm nhận như một lần thử lại. Người có quyền cần phát hành thay đổi mới có quan hệ với bản trước, còn dấu vết của `G-01` phải giữ nguyên.

### 4.2. Không phải mọi số phiên bản đều so sánh trực tiếp được

`CD-X/v3` và `LICH-X/v2` thuộc hai chuỗi phiên bản khác nhau. Số 3 không làm chỉ định “mới hơn” lịch theo một thứ tự chung. Dòng danh sách phải tham chiếu bộ phiên bản đã được nguồn xác nhận là tương thích cho đúng phạm vi.

Trong bài, `ROW-X/r2` là phiên bản trình bày thứ hai của **cùng `CV-X`**. Nó tham chiếu lịch `/v2`, không tạo `CV-X-2`. Nếu phạm vi công việc thực sự đổi, người sở hữu nguồn cần quyết định cách tạo/sửa đối tượng phù hợp, không để chức năng đồng bộ tự suy ra.

## 5. Ảnh chụp đầy đủ, tập thay đổi và sự vắng mặt của một dòng

BA cần biết một bản phát hành có nghĩa gì trước khi dùng phép so sánh tập hợp.

### 5.1. Ảnh chụp đầy đủ theo phạm vi

Một ảnh chụp đầy đủ phải nói rõ phạm vi, mốc chốt, phiên bản và rằng dữ liệu đã đủ. Ví dụ: “Toàn bộ dòng hiện hành được phép ở `EP-DEMO-04`, ngày D, đơn vị A, theo `DS-04/v2`”. Chỉ trong phạm vi ấy mới có thể xem việc một dòng không xuất hiện là dữ kiện cần đối chiếu.

Nếu bộ phận quan sát chỉ có quyền xem một nhóm công việc, sự vắng mặt ngoài nhóm không chứng minh dòng đã bị rút. Nếu danh sách bị cắt vì phân trang chưa đủ, không được coi phần chưa nhận là danh sách trống.

### 5.2. Tập thay đổi

Một tập thay đổi chỉ nói những dòng có sự kiện mới. `G-02` có thể chỉ mang bản sửa X và bản rút Y; dòng Z không được nhắc tới không tự bị hủy.

Các câu hỏi cần được chốt ở yêu cầu nghiệp vụ:

- Tập thay đổi bắt đầu sau mốc/bản phát hành nào?
- Có khoảng dữ liệu nào chưa được xác nhận đã nhận đủ?
- Dòng rút được biểu diễn bằng bằng chứng nào để tránh bản cũ quay lại?
- Nếu chưa đủ lịch sử để áp dụng tập thay đổi, ai mở hồ sơ đối soát lại?

### 5.3. Rút dòng không phải xóa đối tượng nguồn

Một dòng có thể rời danh sách vì đổi điểm nhận, đổi ngày hoặc yêu cầu đã bị hủy hợp lệ. Ba lý do này có tác động khác nhau tới yêu cầu, chủ việc, đầu ra và tiền.

Trong mọi trường hợp, cần giữ sự kiện rút, phiên bản áp dụng và quan hệ với bản trước. Không xóa mã chỉ định để làm cho danh sách hai bên trông giống nhau. Bản sao cũ xuất hiện lại phải được nhận diện là lịch sử hoặc xung đột, không tự khôi phục hiệu lực.

## 6. Vòng đời đồng bộ và người giữ việc

Một cách biểu diễn ở mức nghiệp vụ của ca học tập:

```mermaid
flowchart TD
    A["Chốt bản phát hành theo phạm vi"] --> B["Kiểm nguồn quyền và bộ phiên bản"]
    B --> C{"Đủ căn cứ phát hành?"}
    C -- Chưa --> D["Giữ chủ điều phối và mở việc xác minh"]
    C -- Đủ --> E["Ghi thông điệp và lần gửi"]
    E --> F["Nhận biên nhận kỹ thuật"]
    F --> G["Đối chiếu kết quả áp dụng từng dòng"]
    G --> H{"Khớp bản hiện hành?"}
    H -- Chưa --> I["Theo dõi lệch theo lớp bằng chứng"]
    I --> G
    H -- Có --> J["Lưu ảnh chụp danh sách đúng phạm vi"]
    J --> K["Nhận xác nhận trách nhiệm nghiệp vụ"]
    K --> L["Lưu kết luận đồng bộ và việc còn mở"]
```

Sơ đồ không phải quy trình thực hiện dịch vụ. Việc một dòng được nhận trách nhiệm vẫn để riêng trạng thái chưa bắt đầu, bản đầu ra và viện phí.

| Khoảng chờ | Chủ theo dõi trong ca | Việc cần làm rõ |
|---|---|---|
| Chưa phát hành vì thiếu liên kết | Điều phối RIS | Xin xác minh từ đúng nguồn, không tự sửa hồ sơ |
| Đã gửi, chưa có ACK | Đầu mối đồng bộ theo phân công | Tra dấu vết lần gửi và thông điệp gốc, chưa kết luận đã mất |
| Có ACK, thiếu kết quả áp dụng | Đầu mối đồng bộ và đầu mối điểm nhận | Đối chiếu đúng thông điệp/dòng/bản phát hành |
| Đã áp dụng, quan sát còn sai | Chủ hồ sơ lệch bản chiếu | Kiểm phạm vi, mốc, quyền và bản quan sát |
| Dòng đúng nhưng chưa nhận nghiệp vụ | Điều phối và đầu mối đơn vị nhận | Xác nhận người có quyền đang nhận phần việc nào |
| Bản nguồn đổi trong lúc chờ | Chủ nguồn và điều phối | Chốt ảnh hưởng bản mới, không dùng phản hồi cũ để đóng |

Chủ hồ sơ lệch chỉ đóng phần mình đã kiểm chứng. Nếu kết luận danh sách khớp mà tài chính còn phải hoàn, việc hoàn vẫn phải có đầu mối riêng.

## 7. Phiên bản, thời gian và phản hồi không theo thứ tự

### 7.1. Giữ nhiều mốc thay vì một ô “cập nhật lúc”

Một dòng nên cho phép phân biệt ít nhất:

1. Thời điểm thay đổi có hiệu lực tại nguồn.
2. Thời điểm bản phát hành được chốt.
3. Thời điểm gửi và điểm nhận ghi nhận.
4. Thời điểm áp dụng tại bản chiếu.
5. Thời điểm ảnh chụp được quan sát.
6. Thời điểm người có quyền xác nhận nhận trách nhiệm.

Nếu một nguồn thiếu giờ hiệu lực, bản ghi phải thể hiện thiếu dữ kiện và có người xác minh, không điền giờ nhận thay cho giờ nguồn mà không chú thích. Tất cả mốc trong ca dùng UTC+07:00 để tránh phép so sánh giữa hai múi giờ không rõ.

### 7.2. Phản hồi cũ không làm lùi bản hiện hành

Giả sử ACK cho `G-01` đến sau ACK của `G-02`. ACK muộn vẫn có giá trị giải thích lần gửi cũ. Nó không chứng minh bản phát hành `/v1` trở lại hiện hành và không được ghi đè kết luận đã áp dụng `/v2`.

Ngược lại, nếu chỉ có ACK `/v2` nhưng chưa có bằng chứng áp dụng, không được báo danh sách đã ở `/v2`. “Không làm lùi” và “chưa đủ căn cứ đi tới” là hai yêu cầu khác nhau.

### 7.3. Sửa liên kết và nghi trùng hồ sơ

Khi nguồn phát hiện `HS-D04-B` có thể trùng `HS-D04-A`, chức năng đồng bộ không tự gộp hồ sơ hoặc thay mã ở mọi dòng. Cần quyết định định danh có thẩm quyền, ánh xạ có hiệu lực, phạm vi bị ảnh hưởng và bản phát hành kế tiếp.

Ảnh chụp cũ giữ mã nó từng biết. Bản mới tham chiếu ánh xạ được duyệt; việc đọc lịch sử vẫn truy được mã nguồn. Quyết định gộp hồ sơ không tự chuyển số tiền, quyền xem hoặc nội dung đầu ra sang một tài khoản khác.

## 8. Sản phẩm mẫu: đổi lịch X, rút Y và một ACK đến muộn

### 8.1. Bộ dữ kiện đóng

Ca thuộc cơ sở giả lập `CS-D04`, ngày D, mọi thời điểm dùng UTC+07:00. Không có hoạt động hay giao dịch thật. HIS cung cấp sẵn các quan hệ đã được xác minh:

| Phạm vi | X | Y |
|---|---|---|
| Hồ sơ/lượt | `HS-D04` / `LK-D04` | Cùng hồ sơ và lượt đã được xác minh |
| Yêu cầu | `CD-X/v1`, còn hiệu lực | `CD-Y/v1` trước quyết định hủy |
| Công việc | `CV-X`, nơi nhận dự kiến `EP-DEMO-04` | `CV-Y`, cùng điểm mô phỏng |
| Lịch đầu | `LICH-X/v1`, 09:00 | `LICH-Y/v1`, 10:00 |
| Dòng đầu | `ROW-X/r1` | `ROW-Y/r1` |
| Chủ theo dõi trước nhận | Điều phối `DP-04` | Điều phối `DP-04` |

Chính sách ca: một công việc có tối đa một phân công nhận có hiệu lực trên cùng phạm vi. Nhận dòng không phải bắt đầu; các sự kiện bắt đầu/hoàn thành nếu có phải do nguồn riêng cung cấp. Thời hạn rà soát hành chính của hồ sơ lệch là 08:20, không phải thời hạn chuyên môn.

Tại 08:06, nguồn có thẩm quyền cung cấp hai thay đổi độc lập:

- X đổi sang `LICH-X/v2` lúc 09:15, không đổi phạm vi `CD-X`; RIS tạo `ROW-X/r2` của cùng `CV-X`.
- Y có quyết định `QD-HUY-Y/v1` và xác nhận nguồn rằng chưa có thực hiện trong phạm vi được hủy. Chỉ định chuyển bản hủy `/v2`; `ROW-Y/r2` là bản rút khỏi danh sách. Chưa có ai nhận nghiệp vụ Y.

Không có quyết định tạo công việc hoặc yêu cầu mới cho X. Mọi thay đổi tiền ở mục 10 có căn cứ riêng, không được suy ra từ bản rút Y.

### 8.2. Sổ sự kiện

| Mốc | Sự kiện giả lập | Bằng chứng thu được | Điều vẫn chưa chứng minh |
|---|---|---|---|
| 08:00 | Chốt `DS-04/v1` gồm X/r1 và Y/r1 | Nguồn, hai dòng kỳ vọng, phạm vi ngày D | Chưa gửi, chưa có dữ liệu điểm nhận |
| 08:02 | Gửi `G-01`, lần `LGUI-01` | Dấu nội dung của v1 | Chưa có ACK |
| 08:03 | Gửi lại đúng `G-01`, lần `LGUI-02` vì chưa thấy phản hồi | Hai lần gửi, cùng nội dung | Không tạo hai công việc X/Y |
| 08:04 | Điểm mô phỏng trả biên nhận `ACK-G01` | Một thông điệp được ghi nhận | Chưa đủ để kết luận dòng đã được áp dụng |
| 08:05 | Quan sát bản chiếu `OBS-01` đầy đủ theo v1 | Hiện X/r1 và Y/r1, đúng phạm vi | Chưa có nhận nghiệp vụ hoặc thực hiện |
| 08:06 | Nguồn đổi lịch X và hủy Y như mục 8.1 | Bộ phiên bản mới và hai căn cứ hợp lệ | Bản chiếu đang là v1 vẫn chưa được thay |
| 08:07 | Chốt `DS-04/v2`, gửi `G-02` chứa sửa X/r2 và rút Y/r2 | Tập thay đổi có tham chiếu v1 | Chưa chứng minh v2 ở điểm nhận |
| 08:08 | Nhận `ACK-G02` | Tiếp nhận kỹ thuật của G-02 | Chưa có kết quả áp dụng từng dòng |
| 08:09 | Một phản hồi cho lần gửi cũ G-01 đến muộn | Lưu vào lịch sử G-01/LGUI-02 | Không làm v1 hiện hành trở lại |
| 08:10 | `OBS-02` còn X/r1 và Y/r1 | Có hai dòng lệch so với v2 | Không được đóng chỉ vì ACK-G02 thành công |
| 08:12 | `APPLY-02` xác nhận X/r2 hiện hành và Y/r2 đã rút | Kết quả áp dụng từng dòng, dấu nội dung khớp | Chưa có người nhận X |
| 08:13 | `OBS-03` đầy đủ: X/r2 hiện hành, Y không còn ở tập hiện hành; dấu vết rút Y còn | Khớp tập kỳ vọng v2 tại mốc quan sát | Không khẳng định dữ liệu mãi không đổi |
| 08:14 | Vai trò `NV-NHAN-04` còn quyền xác nhận `NHAN-CVX-r2` | Đã nhận trách nhiệm X đúng r2 | X chưa có bằng chứng bắt đầu/hoàn thành/đầu ra |

### 8.3. Bảng kết luận tại 08:14

| Đối tượng | Kết luận đúng | Chủ việc hoặc bằng chứng còn giữ |
|---|---|---|
| `CV-X` | Danh sách áp dụng r2, lịch tham chiếu 09:15; nhận nghiệp vụ r2 | `NV-NHAN-04` là chủ sau nhận; nguồn xác nhận và dấu vết DP-04 còn |
| `CV-Y` | Dòng đã rút đúng r2; không có nhận nghiệp vụ mới | DP-04 giữ tham chiếu QD-HUY-Y và APPLY-02; tài chính có việc riêng |
| `G-01` | Hai lần gửi của một thông điệp | ACK muộn ở lịch sử, không tính thêm công việc |
| `G-02` | Một lần gửi, hai thay đổi có kết quả áp dụng | Sửa X và rút Y, không gọi cả hai là “hai dòng đang chờ” |
| Danh sách hiện hành | Một dòng X tại `OBS-03` | Phạm vi điểm/đơn vị/ngày/quyền và mốc 08:13 được lưu |
| Thực hiện/kết quả | Chưa có bằng chứng trong ca đồng bộ | Không sinh hoạt động hoặc bản kết quả từ việc nhận X |

Đối soát số đếm: **2 yêu cầu lịch sử, 2 công việc lịch sử, 2 thông điệp, 3 lần gửi, 1 dòng hiện hành sau rút, 1 xác nhận nhận nghiệp vụ X**. Không dùng tổng số phiên bản dòng làm số dịch vụ.

### 8.4. Nhánh biên độc lập

Nếu tại 08:12 chỉ X/r2 áp dụng còn rút Y thất bại, kết luận là **áp dụng một phần**, không phải v2 đã khớp toàn bộ. Hồ sơ Y tiếp tục mở, có chủ và hạn rà soát 08:20. Không gửi lại X bằng một mã công việc mới để xử lý Y.

Nếu điểm nhận báo X/r1 đã được một người nhận lúc 08:06 nhưng RIS chưa biết khi phát hành r2, cần hồ sơ mâu thuẫn về phiên bản nhận. Không tự tuyên bố r2 được người đó chấp nhận hoặc xóa r1. Điều phối đối chiếu phạm vi, thời điểm và quyền rồi chuyển đúng nguồn quyết định; mọi chỉ dẫn chuyên môn, nếu cần, nằm ngoài bài học.

### 8.5. Bộ đầu ra nghiệm thu của ca D04

Bộ sản phẩm BA gồm sổ sự kiện ở mục 8.2, bảng kết luận ở mục 8.3, biên bản dưới đây và các tiêu chí kiểm chứng. Đây là biểu mẫu học tập cho người được giao đối soát, không phải bản tin gửi thiết bị hoặc màn hình cho mọi vai trò.

| Trường biên bản `BB-D04/v1` | Giá trị đã kiểm chứng | Phạm vi chưa được kết luận thay |
|---|---|---|
| Phạm vi và mốc | CS-D04, EP-DEMO-04, đơn vị A, ngày D; quan sát 08:13, xác nhận nghiệp vụ 08:14, UTC+07:00 | Không suy sang ngày/đơn vị khác hoặc mọi thời điểm sau đó |
| Bộ nguồn | DS-04/v2 kế tiếp v1; CD-X/v1 không đổi, LICH-X/v2; Y tham chiếu QD-HUY-Y/v1 và bản hủy yêu cầu /v2 | Số phiên bản lịch không tự đổi phiên bản chỉ định |
| Sổ truyền | G-01 có LGUI-01/LGUI-02; G-02 có một lần gửi; ACK muộn được giữ đúng lịch sử | 3 lần gửi không thành 3 thông điệp hoặc 3 dịch vụ |
| Áp dụng từng dòng | APPLY-02 xác nhận ROW-X/r2 hiện hành và ROW-Y/r2 đã rút | Rút khỏi tập hiện hành không xóa CV-Y, CD-Y hoặc chứng từ gốc |
| Quan sát hai chiều | OBS-03 đầy đủ trong phạm vi: kỳ vọng X/r2 và quan sát X/r2; không có dòng thừa hiện hành | OBS-01/OBS-02 vẫn giữ nội dung cũ và kết luận tại mốc cũ |
| Nhận trách nhiệm | NHAN-CVX-r2 do NV-NHAN-04 có quyền xác nhận 08:14; điều phối giữ liên kết bàn giao | Không có bằng chứng bắt đầu, hoàn thành hoặc đầu ra |
| Đóng phần lệch danh sách | Đủ áp dụng, quan sát đúng phạm vi và xác nhận X; lưu người lập/kiểm tra theo quyền của ca | Không đóng công nợ, hoàn tiền hoặc mọi trách nhiệm của lượt |
| Tham chiếu tài chính riêng | PG-X/PG-Y, QD-TC-Y, DC-Y và hồ sơ hoàn thuộc viện phí; dùng đúng mốc tiền ở mục 10 | Không gán trạng thái đã hoàn tại 08:14 khi ca không cung cấp giờ xác nhận giao dịch |

**Bốn lý do thiết kế:**

1. **Hai sổ định danh để không nhân công việc:** sổ việc giữ CV-X/CV-Y, sổ truyền giữ G và LGUI. Mất phản hồi bổ sung lần gửi chứ không phát sinh yêu cầu hay phí; nhờ đó biên bản giải thích được 2 việc/2 thông điệp/3 lần gửi.
2. **Đối chiếu theo dòng và đủ phạm vi:** một ACK chung không chỉ ra Y đã rút. APPLY-02 và OBS-03 cho biết từng thay đổi đã hiệu lực, còn kiểm hai chiều phát hiện cả dòng thừa không còn ở nguồn.
3. **Ghim nhiều chuỗi phiên bản và mốc quan sát:** lịch X/v2 đi với CD-X/v1, không có thứ tự chung giữa hai con số. Giữ OBS-01/02/03 tránh lấy bằng chứng 08:13 để viết lại điều hệ thống từng thấy lúc 08:05.
4. **Chia phạm vi đóng và quyền hạn:** NV-NHAN-04 nhận X không có quyền kết luận tài chính. Phí ròng 750.000, phải thu BH 300.000 và hồ sơ hoàn NB 150.000 được đối soát bằng nguồn riêng; danh sách khớp không chứng minh đã chi.

| AC sản phẩm | Given — đầu vào | When — hành vi kiểm chứng | Then — đầu ra chấp nhận |
|---|---|---|---|
| SP-01 | G-01 đã có nội dung v1; phản hồi lần đầu chưa thấy | Gửi lại cùng mã/nội dung và nhận ACK muộn sau G-02 | Sổ vẫn 2 thông điệp/3 lần gửi ở cuối ca; giữ lịch sử G-01, không tạo CV mới hay làm v1 hiện hành trở lại |
| SP-02 | ACK-G02 đã có, OBS-02 lúc 08:10 vẫn X/r1 và Y/r1 | Lập kết luận đối soát theo DS-04/v2 | Mở lệch hai dòng đúng lớp bản chiếu, có DP-04/đầu mối tiếp nhận và hạn rà 08:20; chưa báo áp dụng xong |
| SP-03 | APPLY-02 và OBS-03 đầy đủ cùng phạm vi đã khớp | NV-NHAN-04 còn quyền xác nhận X/r2 lúc 08:14 | Ghi một nhận nghiệp vụ X/r2; danh sách hiện hành 1 dòng; trạng thái thực hiện/đầu ra chưa có bằng chứng vẫn giữ riêng |
| SP-04 | Nhánh độc lập: X/r2 áp dụng nhưng rút Y bị từ chối | Tổng hợp kết quả bản phát hành | Áp dụng một phần, Y còn chủ/hạn và lịch sử; không nhân X để xử lý Y |
| SP-05 | Đã ghi DC-Y, duyệt hoàn 150.000 nhưng chưa có bằng chứng chi | Chốt bảng tài chính đúng mốc | 750.000 = 600.000 + 300.000 − 150.000; chưa báo đã hoàn. Chỉ sau xác nhận thành công mới dùng 450.000 + 300.000 |

Nếu nguồn đổi sau OBS-03 nhưng trước lần xác nhận tiếp theo, phải kiểm lại bộ phiên bản và quyền của hành động đó. Biên bản v1 không bảo đảm bản mới đã được áp dụng hoặc người nhận đã chấp nhận phạm vi mới; mở lần đối soát kế tiếp và giữ kết luận v1 như lịch sử.

## 9. Đối soát hai chiều và phạm vi quan sát

### 9.1. Tìm thiếu, thừa, cũ và sai liên kết

Với cùng điểm nhận, phạm vi, quyền và mốc đã chốt:

| Loại lệch | Cách nhận diện ở mức dữ liệu | Không được sửa bằng cách |
|---|---|---|
| Thiếu | Nguồn kỳ vọng có CV-X/r2 nhưng không có ở tập quan sát đầy đủ | Tạo CV-X mới không có căn cứ |
| Thừa | Điểm nhận vẫn coi Y/r1 hiện hành sau bản rút đã được áp dụng | Xóa CD-Y hoặc chứng từ để hai bảng khớp |
| Cũ | Đúng CV-X nhưng danh sách chỉ phản ánh r1 | Ghi nhận r2 đã áp dụng vì có ACK |
| Sai liên kết | Đúng mã việc nhưng trỏ sai hồ sơ/lượt/phiên bản nguồn | Sửa mã tại bản chiếu thay nguồn có thẩm quyền |
| Chưa biết | Ảnh chụp thiếu phạm vi hoặc không đủ dòng | Báo danh sách rỗng hay đồng bộ thành công |

Phải kiểm cả chiều ngược: một dòng ở điểm nhận không còn căn cứ hiện hành tại nguồn cũng cần được đưa ra đối soát. Chỉ chạy báo cáo bắt đầu từ các dòng nguồn hợp lệ có thể làm mất các dòng mồ côi ở điểm nhận.

### 9.2. Rỗng có xác nhận khác với chưa có dữ liệu

Nếu một bản chốt đầy đủ hợp lệ quy định không có dòng nào trong phạm vi, kết quả “0 dòng hiện hành” có thể đúng. Nếu quá trình quan sát thất bại, dữ liệu là **chưa xác định**, không phải số 0.

Tương tự, một người dùng không có quyền xem Y không thể dùng việc không thấy Y trên màn hình của mình để xác nhận rút Y thành công. Người đối soát dùng bằng chứng tối thiểu phù hợp quyền, không mở toàn bộ hồ sơ để kiểm một mã dòng.

### 9.3. Biên bản cần giữ ảnh chụp cũ

`OBS-01` đúng cho dữ liệu nó thấy ở 08:05. Sau khi có `OBS-03`, không sửa `OBS-01` thành r2. Mỗi lần đối soát ghi bản nguồn, bản quan sát, mốc và kết luận riêng. Nhờ đó có thể giải thích vì sao tại 08:10 vẫn cảnh báo trong khi 08:14 đã đóng phần lệch danh sách.

## 10. Viện phí không nhân theo lần đồng bộ

### 10.1. Dữ kiện tài chính độc lập

Ca học tập cung cấp sẵn chính sách và quyết định tài chính giả lập, không suy ra quyền lợi bảo hiểm thật. Trước thay đổi, hai dòng phí đã được ghi có căn cứ riêng:

| Dòng phí | Nghĩa vụ ban đầu | NB chịu | Bên bảo hiểm giả lập chịu | Tiền NB đã thu | Tiền BH đã nhận |
|---|---:|---:|---:|---:|---:|
| `PG-X` | 750.000 | 250.000 | 500.000 | 250.000 | 200.000 |
| `PG-Y` | 450.000 | 150.000 | 300.000 | 150.000 | 0 |
| **Tổng** | **1.200.000** | **400.000** | **800.000** | **400.000** | **200.000** |

Các khoản tiền đã xác nhận và phân bổ như bảng. Nghĩa vụ BH là dữ kiện đã được bên có thẩm quyền xác nhận trong ca, không chỉ là dự kiến quyền lợi. X có phí hợp lệ được nguồn tài chính cung cấp sẵn; việc r2 xuất hiện không phải sự kiện tính phí mới.

Đối với Y, chính sách học tập không có phí hủy; quyết định `QD-TC-Y` cho điều chỉnh giảm toàn bộ 450.000. Viện phí ghi `DC-Y` tham chiếu `PG-Y`, giảm NB 150.000 và BH 300.000. `PG-Y` không bị xóa. Chỉ 150.000 của NB đã nộp cần xử lý hoàn; 300.000 BH chưa nộp là giảm nghĩa vụ/phải thu, không phải tiền chi cho BH.

### 10.2. Hai mốc tiền trước và sau xác nhận hoàn

| Mốc tài chính độc lập | Phí ròng | Tiền đang ghi nhận ròng | Phải thu BH | Phải hoàn NB |
|---|---:|---:|---:|---:|
| Sau DC-Y, trước xác nhận chi | 750.000 | 600.000 | 300.000 | 150.000 |
| Sau hoàn 150.000 thành công | 750.000 | 450.000 | 300.000 | 0 |

Trước hoàn: **750.000 = 600.000 + 300.000 − 150.000**.

Sau hoàn: **750.000 = 450.000 + 300.000**. Tiền ròng gồm NB 250.000 và BH 200.000; BH còn phải thu 300.000 cho X. Chưa thể gọi tài khoản đã tất toán.

Nếu phản hồi giao dịch hoàn chưa rõ kết quả, theo sổ hiện có chưa ghi giảm tiền đã nhận; giữ nghĩa vụ hoàn, một chủ viện phí và liên kết giao dịch gốc để đối soát. Không tạo lệnh mới chỉ vì chưa thấy phản hồi. Không khẳng định tiền chắc chắn chưa được chi ở nguồn ngoài; đó là điều đang cần xác minh.

### 10.3. Những điều không được tự động làm từ danh sách

- Không tạo phí X lần hai vì G-01 được gửi hai lần hoặc vì X có r1/r2.
- Không ghi đã hoàn Y vì dòng Y biến mất ở `OBS-03`.
- Không hủy chứng từ thu vì yêu cầu Y bị hủy.
- Không chuyển nghĩa vụ của BH sang NB vì BH chưa trả.
- Không cộng tiền đang giữ 600.000 vào giá 750.000 để tạo “tổng dịch vụ” 1.350.000.
- Không tự áp dụng số tiền ở ví dụ này khi nguồn có thêm thực hiện, giảm giá hoặc quyết định khác; phải chốt lại dữ kiện.

## 11. Quyền truy cập, nguồn gốc và ba lớp dấu vết

| Vai trò giả lập | Quyền cần cho phạm vi bài | Quyền không tự có |
|---|---|---|
| Điều phối DP-04 | Xem tình trạng dòng trong đơn vị; phát hành thay đổi đã được duyệt | Quyết định chuyên môn, tự hủy nghĩa vụ tiền |
| Đầu mối đồng bộ | Xem mã tương quan, kết quả xử lý, lý do hành chính cần thiết | Xem toàn bộ nội dung kết quả hoặc sửa hồ sơ |
| Người nhận NV-NHAN-04 | Xem và nhận công việc đúng phân công, đúng phiên bản | Nhận việc ngoài cơ sở/phạm vi, sửa chỉ định nguồn |
| Người quản lý hồ sơ | Xác minh liên kết, trình/quyết định theo phân quyền | Ghi tiền hoàn thay thu ngân |
| Viện phí | Đối soát dòng phí, khoản thu, điều chỉnh/hoàn trong quyền | Sửa danh sách để tạo căn cứ thu |
| Người kiểm tra quyền/nhật ký | Xem dấu vết được giao phục vụ kiểm tra | Dùng nhật ký làm cách đọc nội dung ngoài quyền |

Ba lớp cần được nối bằng mã nhưng không đánh đồng:

1. **Sổ quyết định nghiệp vụ:** ai duyệt đổi lịch, hủy, phát hành, nhận việc; phạm vi nào được chấp nhận; bản nào trước/sau.
2. **Nguồn gốc dữ liệu:** phiên bản dòng được tạo từ lịch/yêu cầu/ánh xạ nào, bởi ai hoặc hệ thống nào, vì sự kiện gì.
3. **Nhật ký truy cập và xử lý:** ai đã xem, nhận, bị từ chối, xuất báo cáo; thời điểm, phạm vi và kết quả.

Nhật ký xử lý thông điệp không thay chứng từ thu/hoàn. Nhật ký truy cập không tự chứng minh người dùng đã nhận trách nhiệm. Một lần tải danh sách không phải một lần thực hiện.

Khi thu hồi quyền, chặn các lần truy cập mới trong khả năng hệ thống và ghi thời điểm thực thi. Không tuyên bố mọi bản đã hiển thị hoặc xuất trước đó đều bị thu hồi chỉ vì quyền hiện tại thay đổi. Cần đường xử lý và phạm vi lưu giữ được đơn vị có thẩm quyền xác định; không xóa lịch sử để che dữ liệu từng được cấp.

## 12. Ngoại lệ cần thiết kế trước

| Ngoại lệ | Trạng thái cần thể hiện | Chủ theo dõi và đường xử lý dữ liệu |
|---|---|---|
| Mất phản hồi sau gửi | Chưa biết kết quả, tham chiếu thông điệp gốc | Đầu mối đồng bộ đối chiếu lần gửi và biên nhận, không tạo việc mới |
| Một dòng hợp lệ, dòng khác bị từ chối | Áp dụng một phần với kết quả từng dòng | Điều phối giữ phần lệch mở, không đánh dấu cả lô thành công |
| ACK có mã thông điệp sai | Phản hồi chưa ghép được | Đầu mối xác minh nguồn/tương quan; không gán theo giờ gần nhất |
| Cùng mã thông điệp nhưng dấu nội dung khác | Xung đột | Giữ bản gốc và bản tranh chấp; người sở hữu nguồn xử lý |
| Nguồn đổi khi điểm nhận chưa nhận bản trước | Đang đối chiếu các phiên bản | Điều phối chốt bản hiện hành và phần còn thiếu, không bỏ lịch sử |
| Điểm nhận có bản mới nhưng người quan sát chỉ xem bản cũ | Mốc/bộ lọc quan sát chưa phù hợp | Chủ hồ sơ lệch xác minh đúng phạm vi và quyền |
| Quyền hết hạn khi nhận nghiệp vụ | Bị từ chối hành động, công việc vẫn còn chủ | Người quản lý phân công chỉ định đầu mối hợp lệ theo quy trình |
| Y có bằng chứng đã bắt đầu đến muộn | Mâu thuẫn phạm vi hủy | Chuyển người có thẩm quyền xác minh, không giữ giả định chưa làm cho tiện |
| Ảnh chụp chưa đủ dòng | Chưa xác định độ đầy đủ | Chưa dùng phép vắng mặt để rút hoặc thêm dòng |
| Phát hiện liên kết sai sau khi đã quan sát/nhận | Mở đính chính liên quan, giữ bằng chứng trước sửa | Sửa tại nguồn được phép; đánh giá phạm vi bản chiếu/tiền theo luồng riêng |

Với mọi ngoại lệ, mô tả tối thiểu bốn điều: dữ kiện đang biết, điều chưa biết, người giữ việc và bằng chứng để đóng. Một thông báo “lỗi đồng bộ” không đáp ứng được bốn điều này.

## 13. Chỉ số theo dõi phải có mẫu số và mốc

Một tỷ lệ đồng bộ 100% có thể vô nghĩa nếu chỉ đếm số ACK thành công. Có thể dùng nhiều chỉ số khác nhau nhưng tên và công thức phải phản ánh đúng lớp:

| Chỉ số | Mẫu số/phạm vi | Điều không được gọi thay |
|---|---|---|
| Nhận kỹ thuật | Thông điệp duy nhất được chờ ACK, không đếm lần gửi lại thành thông điệp mới | Tỷ lệ hoàn thành công việc |
| Áp dụng đúng phiên bản | Dòng thay đổi được kỳ vọng có hiệu lực trong bản phát hành | Tỷ lệ ảnh/kết quả hoàn tất |
| Đối soát bản chiếu | Dòng kỳ vọng và dòng quan sát đầy đủ trong cùng phạm vi/mốc | Chỉ đếm chiều thiếu từ nguồn |
| Nhận nghiệp vụ | Công việc cần có chủ nhận trong phạm vi đã giao | Số dịch vụ đã làm |
| Tuổi hồ sơ lệch | Từ thời điểm phát hiện đến mốc báo cáo, kèm trạng thái còn mở | Mức độ khẩn cấp chuyên môn |

Trong ca, tại 08:08 đã có ACK cho hai thông điệp duy nhất nhưng chưa có bằng chứng áp dụng v2. Tại 08:13 có hai thay đổi đã khớp, danh sách hiện hành chỉ còn một dòng. Tại 08:14 có một nhận nghiệp vụ. Ba số “2”, “1”, “1” không mâu thuẫn vì chúng đếm ba loại đối tượng khác nhau.

Nếu báo cáo cần thời gian áp dụng, X và Y có thể có mốc khác nhau; không lấy mốc nhanh nhất làm mốc hoàn thành của cả bản phát hành. Nếu thiếu dữ kiện, hiển thị chưa tính được thay vì tự điền số 0 phút.

## Lỗi thường gặp và cách sửa

| Sai lầm | Hệ quả | Cách làm rõ yêu cầu |
|---|---|---|
| Có ACK là đã hiện lên đúng màn hình | Đóng hồ sơ khi bản chiếu vẫn cũ | Định nghĩa bằng chứng áp dụng và mốc quan sát riêng |
| Cùng tên người bệnh là cùng công việc | Nối sai yêu cầu/lượt, lộ thông tin | Dùng loại mã, nguồn cấp, phạm vi và quan hệ đã xác minh |
| Gửi lại bằng mã công việc mới | Tạo việc hoặc khoản phí trùng | Giữ mã việc, tách thông điệp/lần gửi và kiểm căn cứ thay đổi |
| Không thấy dòng là đã hủy | Biến thiếu quyền/bộ lọc thành quyết định nguồn | Chỉ kết luận sau ảnh chụp đủ phạm vi và bằng chứng rút |
| Phản hồi tới sau luôn mới hơn | Bản cũ ghi đè lịch mới | Đối chiếu chuỗi phiên bản và giờ hiệu lực, không theo thứ tự tới |
| Chỉ sửa dữ liệu tại điểm nhận | Bản sửa bị lần đồng bộ sau phủ lại, nguồn vẫn sai | Sửa đúng nguồn có quyền rồi phát hành thay đổi có lưu vết |
| Rút dòng là xóa mọi dấu vết | Không giải thích được người từng thấy/nhận bản cũ | Giữ sự kiện rút, lý do, bản trước và phạm vi hiệu lực |
| Đổi điểm nhận tự chuyển tất cả quyền | Dữ liệu được thấy ngoài mục đích | Kiểm quyền tại phát hành, quan sát và nhận nghiệp vụ |
| Thu phí theo số dòng hiển thị lịch sử | Tăng viện phí dù không có dịch vụ mới | Đối soát theo dòng phí/sự kiện tài chính đã được duyệt |
| Bản chiếu khớp thì mọi nghĩa vụ đã đóng | Bỏ sót việc hoàn hoặc công nợ | Kết luận theo phạm vi; duy trì chủ tài chính riêng |

## Bài thực hành

Các bài dưới là ca độc lập, không cộng số tiền hoặc sự kiện của chúng vào ca D04.

### Bài A: ACK thành công nhưng danh sách còn cũ

Ca `EX-A` có `CV-A/r4` hiện hành, lịch nguồn `/v3`. Bản chốt đầy đủ `DS-A/v5` quy định điểm mô phỏng chỉ có dòng này trong đơn vị A ngày D. `G-A5` đã có ACK, ảnh chụp hợp lệ lúc 11:00 vẫn hiện `CV-A/r3` tham chiếu lịch `/v2`. Chưa có xác nhận áp dụng r4 hoặc nhận nghiệp vụ r4.

Yêu cầu: phân loại lệch, lập dòng hồ sơ có chủ và điều chưa biết; nêu bằng chứng cần thêm để đóng. Giải thích vì sao chưa được tạo `CV-A-NEW` hoặc ghi nhận công việc hoàn tất.

### Bài B: Một lô có hai kết quả khác nhau

Ca `EX-B` gửi hai thay đổi: `CV-B1/r2` sửa lịch và `CV-B2/r2` rút dòng theo quyết định nguồn hợp lệ. Điểm mô phỏng báo áp dụng B1/r2 nhưng từ chối B2/r2 vì tham chiếu phiên bản nguồn không khớp. Ảnh chụp đầy đủ còn cả B1/r2 và B2/r1. Chưa có thực hiện trong dữ kiện ca, chưa có quyết định sửa tham chiếu.

Yêu cầu: lập bảng trạng thái từng dòng và trạng thái toàn bản phát hành; nêu ai phải xác minh tham chiếu, bằng chứng trước/sau cần giữ và vì sao không gửi lại B1 bằng một mã việc mới.

### Bài C: Lặp bản tin không phải lặp phí

Ca `EX-C` có hai yêu cầu với phí đã được nguồn tài chính xác nhận: C1 là 600.000, NB 200.000/BH 400.000; C2 là 300.000, NB 100.000/BH 200.000. NB đã nộp 300.000, BH chưa trả. C2 bị hủy hợp lệ, chính sách giả lập không phí hủy, điều chỉnh toàn bộ C2 và duyệt hoàn NB 100.000 nhưng chưa có bằng chứng chi. Bản rút C2 được gửi ba lần, cùng mã thông điệp và cùng nội dung.

Yêu cầu: tính phí ròng, tiền đang giữ, phải thu BH, phải hoàn NB; tính lại sau xác nhận hoàn thành công. Phân biệt số thông điệp, số lần gửi và số nghĩa vụ hoàn. Chỉ ra vì sao không có khoản “hoàn BH 200.000”.

### Bài D: Vắng mặt chưa đủ để xác nhận rút

Ca `EX-D` có dòng `CV-D/r7` được nguồn kỳ vọng rút khỏi điểm mô phỏng theo bản chốt `/v8`. Người kiểm tra chỉ có quyền xem ngày D, nhưng dòng trước đây thuộc ngày D+1; màn hình ngày D không có dòng. Chưa có xác nhận áp dụng rút hoặc ảnh chụp được phép cho phạm vi D+1. Nguồn đang giữ chủ theo dõi `DP-D`.

Yêu cầu: nêu kết luận được phép tại thời điểm này và dữ kiện còn thiếu. Thiết kế một dòng báo cáo gồm phạm vi kỳ vọng, phạm vi được quan sát, độ đầy đủ, kết luận, chủ việc và bằng chứng để đóng; viết hai tiêu chí Given–When–Then cho nhánh thiếu quyền và nhánh quan sát đầy đủ được người có quyền cung cấp. Không đề xuất mở toàn bộ hồ sơ hoặc mở rộng quyền không có căn cứ.

<details>
<summary>Đáp án gợi ý cho bốn bài thực hành A–D</summary>

**Bài A:** Lệch cũ phiên bản ở bản chiếu. ACK chỉ chứng minh nhận kỹ thuật G-A5; hồ sơ còn chủ điều phối/đầu mối điểm nhận, chờ kết quả áp dụng r4 và ảnh chụp đúng phạm vi. Nhận nghiệp vụ là bằng chứng tiếp theo riêng, không được ghi thay. Không có căn cứ tạo công việc hoặc sự kiện thực hiện mới. Dòng hồ sơ tối thiểu: `EX-A/CV-A: kỳ vọng r4, quan sát r3 lúc 11:00, phạm vi A/ngày D đầy đủ; điều phối giữ chủ, đầu mối điểm nhận xác minh áp dụng; chưa biết r4 đã áp dụng ở nguồn bản chiếu hay chưa`. Chỉ đóng lệch phiên bản sau bằng chứng áp dụng/quan sát phù hợp; nhận nghiệp vụ r4 là việc riêng cần xác nhận đúng quyền nếu thuộc phạm vi nghiệm thu.

**Bài B:** B1 đã áp dụng, B2 còn lệch; toàn bản là áp dụng một phần. Người sở hữu tham chiếu nguồn xác minh, người có quyền phát hành bản đính chính phù hợp; giữ bản gửi, phản hồi từ chối và bản quan sát cũ. Xử lý B2 không nhân lại công việc B1.

| Dòng | Bằng chứng hiện có | Việc còn mở | Điều kiện kiểm lại |
|---|---|---|---|
| CV-B1/r2 | Đã áp dụng và ảnh chụp thấy đúng r2 | Chưa có dữ kiện nhận nghiệp vụ hay thực hiện | Nếu phạm vi mới đổi thì mở đối soát phiên bản mới, không tạo B1 khác chỉ vì B2 lỗi |
| CV-B2/r2 | Bản rút bị từ chối, bản chiếu còn r1 | Chủ nguồn xác minh tham chiếu; điều phối theo dõi hồ sơ B2 | Phát hành sửa đúng quyền, nhận kết quả áp dụng và ảnh chụp đủ phạm vi không còn B2 hiện hành, giữ r1 trong lịch sử |

Không tự sửa tham chiếu ở điểm cuối vì lần phát hành kế tiếp có thể phủ lại và nguồn vẫn sai. Không lấy việc B1 khớp để đóng B2 hoặc ghi hủy đã có hiệu lực tại điểm cuối.

**Bài C:** Phí ròng 600.000 = NB 200.000 + BH 400.000. Trước hoàn: tiền giữ 300.000, phải thu BH 400.000, phải hoàn NB 100.000; `600.000 = 300.000 + 400.000 − 100.000`. Sau chi thành công: tiền ròng 200.000, phải thu BH 400.000. Một thông điệp có ba lần gửi; một nghĩa vụ hoàn 100.000; BH chưa nộp nên 200.000 của C2 là giảm nghĩa vụ chưa thu, không phải tiền hoàn cho BH.

**Bài D:** Chưa đủ bằng chứng để xác nhận rút thành công. Không thấy dòng trong ngày D không nói được tập D+1; giữ DP-D và việc đối soát mở. Có thể dùng kết quả đối chiếu tối thiểu được cấp quyền cho đúng phạm vi hoặc chuyển người có quyền thực hiện kiểm tra, không tự mở rộng dữ liệu nhạy cảm.

Báo cáo bài D có thể biểu diễn như sau:

| Phạm vi kỳ vọng | Phạm vi quan sát được phép | Độ đầy đủ cho phép so sánh | Kết luận | Chủ việc và bằng chứng còn thiếu |
|---|---|---|---|---|
| EP của EX-D, ngày D+1, rút CV-D theo v8 | Chỉ ngày D | Không đủ cho D+1 | Chưa xác minh rút; số dòng D+1 là chưa xác định | DP-D; cần xác nhận áp dụng rút và kết quả quan sát tối thiểu đúng D+1 từ vai trò được phép |

- **D-AC1:** Given chỉ có quan sát ngày D, When lập báo cáo cho phạm vi D+1, Then ghi chưa đủ phạm vi, không báo 0 dòng hay đã rút; DP-D tiếp tục theo dõi.
- **D-AC2:** Given sau đó người có quyền cung cấp xác nhận áp dụng rút v8 và quan sát đầy đủ D+1 không có CV-D hiện hành, When đối soát đúng bản nguồn, Then được đóng phần lệch danh sách với mốc mới; giữ ảnh chụp cũ và sự kiện rút, không suy ra đã hoàn tiền. Đây là điều kiện kiểm thử tiếp theo, không phải dữ kiện đã có của đề bài.

</details>

## 14. Câu hỏi BA cần chốt trước khi bàn giao

Trước khi bàn giao yêu cầu sản phẩm, BA cần chốt với từng đơn vị:

- Mỗi trạng thái trên màn hình đang có nghĩa ở lớp gửi, áp dụng hay nghiệp vụ?
- Ai sở hữu từng mã và từng chuỗi phiên bản?
- Một bản chốt có đầy đủ phạm vi hay chỉ là tập thay đổi?
- Khi quyền hoặc nguồn thay đổi, bản đang chờ được xử lý thế nào?
- Ai giữ việc khi không đủ dữ liệu; điều kiện đóng và mốc rà soát nằm ở đâu?
- Sổ phí có sự kiện nguồn độc lập nào để chứng minh không thu theo số lần gửi?
- Có thể tái dựng đúng ảnh chụp quá khứ mà không dùng dữ kiện đến sau hay không?

## Câu hỏi tự kiểm tra

1. Vì sao có kết quả áp dụng đúng dòng vẫn cần nói rõ phạm vi và mốc quan sát danh sách?
2. Lịch /v3 và chỉ định /v2 có thể được so như cùng một chuỗi để chọn “bản lớn nhất” không?
3. Một bản phát hành chỉ chứa thay đổi không nhắc đến Z cho phép kết luận gì về Z?
4. Khi người được giao hết quyền trước lúc bấm nhận, điều gì phải giữ để công việc không vô chủ?
5. Bằng chứng nhận trách nhiệm có thay được nguồn xác nhận thực hiện hoặc phát hành báo cáo không?
6. Vì sao giảm công nợ bảo hiểm và hoàn cho người nộp tiền phải tách hai dòng trong ca D04?

<details>
<summary>Đáp án gợi ý cho sáu câu hỏi tự kiểm tra</summary>

1. Áp dụng là bằng chứng của bản chiếu, còn người quan sát có bộ lọc, quyền và thời điểm riêng. Phạm vi/mốc giúp phân biệt dữ liệu cũ, thiếu quan sát và lệch thật; không khẳng định một ảnh chụp đúng thì mọi màn hình và thời điểm đều đúng.
2. Không. Chúng thuộc hai đối tượng và nguồn sở hữu khác nhau. Cần bộ tham chiếu đã được xác nhận phù hợp, không lấy số lớn hơn làm bản chung; như ca D04 đổi lịch X/v2 nhưng CD-X/v1 không đổi.
3. Chỉ biết Z không có thay đổi trong tập đã nhận, chưa biết Z phải bị rút hay còn hiệu lực nếu thiếu trạng thái nền/phạm vi. Phải phân biệt tập thay đổi với ảnh chụp đầy đủ trước khi suy luận từ sự vắng mặt.
4. Từ chối hành động vượt quyền nhưng giữ lịch sử phân công và chủ theo dõi hiện tại theo chính sách ca. Điều phối/đầu mối được giao phải chuyển tiếp cho người hợp lệ có xác nhận; không xóa việc hoặc tự coi lần xem trước là đã nhận.
5. Không. Nhận trách nhiệm chỉ chứng minh đúng vai trò đã chấp nhận phạm vi và phiên bản. Thực hiện, đầu ra và tài chính có nguồn, quyền và bằng chứng riêng; không tạo chúng để làm trạng thái đẹp hơn.
6. Y có NB 150.000 đã nộp, BH 300.000 chưa nộp. Giảm nghĩa vụ BH 300.000 không có dòng tiền chi; chỉ NB 150.000 có căn cứ hoàn theo ca. Trước xác nhận chi, tiền ghi sổ vẫn 600.000 và phải hoàn 150.000; sau chi mới còn 450.000, trong khi BH phải thu 300.000 của X vẫn mở.

</details>

## Checklist nghiệm thu

- [ ] Khóa đối chiếu có loại mã, nguồn cấp, phạm vi cơ sở và mã công việc; không ghép bằng tên hoặc vị trí dòng.
- [ ] Đã phân biệt đủ năm lớp bằng chứng, không lấy ACK làm bằng chứng áp dụng/quan sát/nhận nghiệp vụ.
- [ ] Bản phát hành ghi rõ ảnh chụp đầy đủ hay tập thay đổi, phạm vi và dữ kiện nền cần dùng.
- [ ] Chỉ kết luận vắng mặt hoặc 0 dòng sau kiểm độ đầy đủ và quyền cho đúng phạm vi.
- [ ] Bộ phiên bản ghim riêng chỉ định, lịch, công việc, dòng và bản phát hành; phản hồi cũ không làm lùi bản mới.
- [ ] Gửi lại cùng mã/nội dung đi về thông điệp cũ; cùng mã khác nội dung tạo ngoại lệ có chủ, không ghi đè.
- [ ] Có bảng kết quả từng dòng và nhánh áp dụng một phần; một dòng đúng không đóng các dòng còn lệch.
- [ ] Đối soát hai chiều phát hiện thiếu, thừa, cũ, sai liên kết; sửa đúng nguồn với bằng chứng trước/sau.
- [ ] Xác nhận trách nhiệm kiểm quyền/phạm vi/phiên bản tại thời điểm thao tác; phần bị chặn vẫn có chủ theo dõi.
- [ ] Ca chính khớp 2 công việc/2 thông điệp/3 lần gửi/1 dòng hiện hành, không biến số phiên bản thành dịch vụ.
- [ ] Tài chính riêng giữ 750.000 = 600.000 + 300.000 − 150.000 trước hoàn và 750.000 = 450.000 + 300.000 sau xác nhận; không tính thêm theo số lần đồng bộ.
- [ ] Giữ OBS-01/02/03 đúng mốc và nguồn; kết luận danh sách khớp không giả có thực hiện, báo cáo hoặc tất toán tiền.

## Ghi nhớ

Điểm cốt lõi của bài là: **đồng bộ phải được mô tả bằng đúng đối tượng, phạm vi, phiên bản và bằng chứng; một dòng nhìn thấy trên bản chiếu không phải toàn bộ sự thật nghiệp vụ.**

## Tài liệu tham khảo

Các trang sau đã được mở đối chiếu cho **mô hình dữ liệu và ranh giới khái niệm**. Bài không tuyên bố FHIR R4 tự định nghĩa giao diện danh sách cho mọi thiết bị, quy trình triển khai hoặc chính sách của cơ sở. Các mã `ROW`, `DS`, `G`, các trạng thái và ngưỡng trong bài là thiết kế học tập.

1. [HL7 FHIR R4 — ServiceRequest](https://hl7.org/fhir/R4/servicerequest.html), phần Scope and Usage/Boundaries and Relationships: tham khảo cách phân biệt yêu cầu với công việc và tài nguyên đầu ra; không dùng sự tồn tại của yêu cầu làm bằng chứng hoàn tất.
2. [HL7 FHIR R4 — Task](https://hl7.org/fhir/R4/task.html), phần Scope and Usage/Boundaries and Relationships: tham khảo đối tượng theo dõi công việc và trách nhiệm; trạng thái riêng của hoạt động điều phối không thay mọi trạng thái chuyên môn.
3. [HL7 FHIR R4 — Appointment](https://hl7.org/fhir/R4/appointment.html), phần Scope and Usage: tham khảo việc đặt một sự kiện theo thời gian/nguồn lực; lịch được xác nhận không phải bằng chứng công việc đã thực hiện.
4. [HL7 FHIR R4 — Provenance](https://hl7.org/fhir/R4/provenance.html), phần Scope and Usage/Boundaries and Relationships: tham khảo nguồn gốc một phiên bản và những đối tượng/vai trò liên quan đến việc tạo hoặc sửa phiên bản ấy.
5. [HL7 FHIR R4 — AuditEvent](https://hl7.org/fhir/R4/auditevent.html), phần Scope and Usage/Background and Context: tham khảo dấu vết sự kiện phục vụ kiểm tra an toàn và truy cập; không dùng log thay quyết định nhận việc hoặc chứng từ tiền.
