# Phạm vi một lượt khám và quan hệ với đợt phục vụ của người bệnh

> **Trọng tâm bài học:** Chốt ranh giới một lượt tiếp nhận/phục vụ và phạm vi trách nhiệm của đợt để gắn đúng lịch, yêu cầu, lần thực hiện, kết quả và dòng tiền. **Nguyên tắc cốt lõi:** Mỗi đối tượng giữ định danh, vòng đời và bằng chứng riêng; gộp hồ sơ, sửa kết quả hoặc xử lý tài chính đến sau không tự làm tăng hay giảm số lượt thực tế.

## Mục tiêu học tập

- Phân biệt chín đối tượng trong bộ thuật ngữ, đặc biệt hồ sơ người bệnh, lịch hẹn, lượt, đợt, yêu cầu và kết quả.
- Xác lập sáu thành phần định nghĩa phạm vi lượt và tách mốc sự kiện thực tế khỏi mốc hệ thống ghi nhận.
- Thiết kế quan hệ có vai trò, hiệu lực và bên nhận bàn giao để truy nguyên yêu cầu từ lượt nguồn sang lượt thực hiện mà không đổi nguồn.
- Kiểm chứng ca giả lập có hai lượt trong một đợt; tính đúng giá trị ròng 500.000 đồng, tiền nhận ròng 450.000 đồng và phải thu bảo hiểm 50.000 đồng.
- Xử lý bốn ngoại lệ đặt trùng lịch, gộp hồ sơ, hủy dịch vụ đã thu và điều chỉnh kết quả bằng bằng chứng, phê duyệt, lịch sử phiên bản và quyền truy cập theo nhiệm vụ.

## 1. Vì sao cần chốt ranh giới trước khi thiết kế luồng tiếp nhận?

Một người bệnh có thể đặt lịch hôm nay, đến cơ sở ngày mai, đi qua nhiều quầy, nhận kết quả sau khi rời cơ sở và quay lại thực hiện phần dịch vụ còn lại. Nếu mỗi bước đều tạo một mã lượt mới, báo cáo sẽ tăng số lượt dù chưa có thêm lần tiếp nhận thực tế. Nếu gom tất cả vào một lượt kéo dài vô hạn, cơ sở lại không xác định được lần phục vụ nào đã kết thúc, ai bàn giao cho ai và khoản phí thuộc lần nào.

Bài học này dùng góc nhìn **vận hành**: định danh lần tiếp nhận, theo dõi trách nhiệm phục vụ, gắn đối tượng đúng phạm vi và đối soát. Mọi mã, ngày giờ, mức giá và phân chia chi phí bên dưới đều là dữ liệu giả lập. Bài không đưa ra hướng dẫn chẩn đoán, lựa chọn dịch vụ, chỉ định chuyên môn hay điều trị; các yêu cầu dịch vụ trong ví dụ được giả định đã có căn cứ nghiệp vụ hợp lệ.

## 2. Bộ thuật ngữ vận hành của bài

Các thuật ngữ dưới đây là mô hình phân tích của cơ sở giả lập An Bình. Khi áp dụng ở nơi khác, phải thống nhất lại với tiếp nhận, đơn vị thực hiện, quản lý hồ sơ, tài chính và quản trị dữ liệu.

| Đối tượng | Câu hỏi đối tượng trả lời | Ranh giới cần giữ |
|---|---|---|
| Hồ sơ người bệnh | Đang nói đến người nào và các định danh nào được xác minh là của người đó? | Tồn tại qua nhiều lịch, lượt, đợt; một lần đến không tạo một người mới |
| Lịch hẹn | Đã dự kiến dành thời gian, nguồn lực nào cho ai? | Có thể đổi, hủy hoặc không đến; lịch xác nhận chưa chứng minh đã có phục vụ thực tế |
| Lượt khám, gọi ngắn là lượt | Lần tiếp nhận và phục vụ cụ thể nào đang được quản lý, bởi cơ sở nào? | Có mã riêng, phạm vi trách nhiệm, mốc thời gian, trạng thái và điều kiện kết thúc |
| Chặng phục vụ nội bộ | Trong một lượt, đã qua quầy, phòng hoặc đơn vị nào? | Không mặc nhiên là lượt mới ở cấp cơ sở |
| Đợt phục vụ | Trong khoảng trách nhiệm nào, cơ sở đang theo dõi các lượt và việc bàn giao có liên quan? | Có thể chứa nhiều lượt, có khoảng trống giữa các lượt; không đồng nghĩa một ngày hay một hóa đơn |
| Yêu cầu/chỉ định dịch vụ | Yêu cầu thực hiện công việc nào, do đâu phát sinh? | Không đồng nghĩa việc đã thực hiện, kết quả đã có hoặc tiền đã thu |
| Lần thực hiện dịch vụ | Công việc được giao đã được thực hiện ở đâu, khi nào và trong lượt nào? | Có thể khác lượt đã phát sinh yêu cầu, nếu quy trình cho phép và có bàn giao |
| Kết quả và phiên bản kết quả | Đã phát hành thông tin gì, phiên bản nào đang có hiệu lực? | Sửa kết quả không phải tạo thêm lần thực hiện hay thêm lượt |
| Tài khoản/bảng theo dõi viện phí | Các khoản phát sinh, thu, hoàn và trách nhiệm thanh toán được gom để đối chiếu thế nào? | Có vòng đời tài chính riêng; không phải bản sao trạng thái của lượt |

Không dùng một trường `visitId` mơ hồ để thay cả mã lịch hẹn, mã lượt và mã đợt. Nếu hệ thống cũ chỉ có một trường như vậy, cần truy nguyên ý nghĩa ở từng màn hình và từng giao diện tích hợp trước khi chuyển đổi.

### Lượt khám và đợt phục vụ khác nhau ở trách nhiệm được theo dõi

**Lượt** quản lý một lần tiếp nhận/phục vụ có ranh giới đã thỏa thuận. **Đợt** quản lý sự liên tục của một phạm vi trách nhiệm qua một hoặc nhiều lượt. Cùng người bệnh và gần nhau về thời gian chưa đủ để kết luận cùng đợt. Ngược lại, qua ngày mới cũng chưa đủ để kết luận phải mở đợt mới.

Ví dụ, ngày 05/01 người bệnh được tiếp nhận ở lượt `L-101`; ngày 06/01 quay lại thực hiện phần dịch vụ đã được bàn giao ở lượt `L-102`. Cơ sở quy định hai lần tiếp nhận thực tế này là hai lượt, cùng đợt `D-01`. Khoảng thời gian giữa hai lần đến thuộc thời gian theo dõi trách nhiệm của đợt, không phải toàn bộ thời gian người bệnh hiện diện tại cơ sở.

Một đợt có thể đang mở dù chưa có lượt thực tế, chẳng hạn cơ sở đã tiếp nhận trách nhiệm phối hợp nhưng chưa tổ chức lần phục vụ đầu tiên. Một lượt vãng lai có thể chưa thuộc đợt nào nếu cơ sở cho phép. Không được tạo đợt giả chỉ để điền cho đủ khóa bắt buộc do thiết kế thiếu linh hoạt.

## 3. Chốt phạm vi của một lượt

Một định nghĩa đủ dùng cần trả lời ít nhất sáu câu hỏi:

1. **Chủ thể:** mã hồ sơ nào được dùng và tình trạng xác minh danh tính ra sao?
2. **Đơn vị chịu trách nhiệm:** cơ sở, đơn vị điều phối và người/nhóm tiếp nhận bàn giao nào?
3. **Sự kiện mở:** lập hồ sơ dự kiến, xác nhận tiếp nhận hay bắt đầu phục vụ thực tế?
4. **Ranh giới công việc:** hoạt động nào thuộc lượt này, hoạt động nào chỉ tham chiếu từ lượt khác?
5. **Sự kiện kết thúc:** đã hoàn tất phần phục vụ trực tiếp và chuyển giao công việc còn lại cho ai?
6. **Đơn vị báo cáo:** đây là lượt cấp cơ sở, chặng cấp đơn vị hay bản ghi kỹ thuật?

### Quy ước tại An Bình

- Có thể tạo bản ghi lượt ở trạng thái **dự kiến**, nhưng chưa tính là lượt đã phục vụ.
- Mỗi lần tiếp nhận thực tế thuộc một phạm vi phục vụ đã xác định có một mã lượt cấp cơ sở. Gọi lại một thao tác do mất mạng không tạo mã mới.
- Đi qua nhiều phòng trong phạm vi đã được giao là các chặng của cùng lượt. Nếu có bàn giao tạo một phạm vi phục vụ độc lập, phải áp dụng quy tắc tách lượt đã được phê duyệt, không để từng màn hình tự quyết.
- Khi đã hoàn tất phần phục vụ trực tiếp và đã giao rõ các việc còn lại, có thể kết thúc lượt. Kết quả đến sau, hoàn tiền đang xử lý hoặc công nợ chưa tất toán được theo dõi riêng.
- Một lần quay lại để được tiếp nhận và phục vụ thực tế có thể mở lượt mới theo quy định. Việc hệ thống gửi thông báo kết quả hoặc nhân viên sửa một lỗi hành chính không tự tạo lượt mới.

Đây là quy tắc của ví dụ, không phải quy định chung cho mọi bệnh viện, loại hình phục vụ hoặc hệ thống bảo hiểm.

### Bảng quyết định ranh giới

| Tình huống | Xử lý theo quy ước ví dụ | Bằng chứng cần giữ |
|---|---|---|
| Đặt lịch xong nhưng chưa đến | Chỉ có lịch; nếu đã tạo lượt dự kiến thì không tính là lượt phục vụ | Trạng thái lịch, thời điểm dự kiến và liên kết nếu có |
| Có mặt sớm, đang chờ xác minh | Ghi nhận có mặt/tiếp nhận, chưa suy ra đã bắt đầu phục vụ | Mốc có mặt, mốc xác nhận và người thực hiện |
| Từ quầy tiếp nhận sang phòng thực hiện trong cùng phạm vi | Thêm chặng hoặc chuyển vị trí trong cùng lượt | Đơn vị giao/nhận, thời điểm hiệu lực |
| Tạm rời khu chờ rồi quay lại trong cùng lượt đang mở | Tiếp tục lượt, không tạo bản ghi mới chỉ vì quét mã lần hai | Lịch sử tạm dừng, tiếp tục và lý do |
| Quay lại ngày sau cho một lần tiếp nhận thực tế mới | Mở lượt mới; có thể nối cùng đợt | Lý do liên quan, yêu cầu được bàn giao, mã đợt |
| Kết quả được phát hành khi lượt đã kết thúc | Gắn về dịch vụ và ngữ cảnh nguồn, giữ trạng thái lượt | Thời điểm phát hành, người duyệt, người nhận bàn giao |
| Đổi phiên bản kết quả sau khi kết thúc lượt | Tạo phiên bản điều chỉnh có liên kết; không tăng lượt | Bản trước/sau, lý do, người duyệt và danh sách cần thông báo |
| Hoàn tiền cho dịch vụ hủy | Xử lý chứng từ hoàn và phân bổ tiền, không mở lượt để hợp thức hóa giao dịch | Dòng phí nguồn, giao dịch thu nguồn, phê duyệt hoàn |
| Chuyển trách nhiệm sang cơ sở khác | Xác định đối tượng mới tại cơ sở nhận và liên kết bàn giao | Mã cơ sở, mốc chuyển, bên nhận; không mặc nhiên dùng chung một đợt |

## 4. Mốc thời gian và vòng đời không được nhập làm một

Bảng mốc cần ghi rõ **thời điểm sự kiện xảy ra** và **thời điểm hệ thống ghi nhận**. Nếu tiếp nhận lúc 08:10 nhưng nhập bù lúc 08:35, cả hai mốc đều có giá trị. Không thay mốc thực tế bằng thời điểm sửa dữ liệu gần nhất.

| Mốc | Ý nghĩa vận hành | Không được tự suy ra |
|---|---|---|
| Tạo lịch | Hình thành kế hoạch sử dụng nguồn lực | Đã có lượt thực tế |
| Tạo lượt dự kiến | Chuẩn bị ngữ cảnh cho lần phục vụ sắp tới | Người bệnh đã có mặt |
| Có mặt | Người bệnh được ghi nhận có mặt hoặc kết nối theo kênh phục vụ | Đã bắt đầu toàn bộ dịch vụ |
| Xác nhận tiếp nhận | Đã xác định phạm vi và đơn vị nhận trách nhiệm lần này | Đã thu đủ tiền hoặc đã xong kiểm tra quyền lợi |
| Bắt đầu phục vụ | Bắt đầu hoạt động thực tế theo định nghĩa của cơ sở | Mọi yêu cầu của lượt đều đã được thực hiện |
| Tạm dừng/tiếp tục | Thay đổi tiến độ trong cùng phạm vi lượt | Đã kết thúc rồi mở lượt mới |
| Kết thúc phần phục vụ trực tiếp | Không còn hoạt động trực tiếp thuộc lần tiếp nhận này; việc còn lại có bên chịu trách nhiệm | Mọi kết quả đã phát hành hoặc mọi khoản phải thu đã bằng 0 |
| Kết thúc đợt | Phạm vi trách nhiệm của đợt đã được hoàn tất/chuyển giao theo quy tắc | Tất cả giao dịch tài chính đã quyết toán |
| Tất toán tài chính | Đã xử lý xong các khoản phải thu, phải trả trong phạm vi tài khoản | Lượt vừa mới kết thúc tại thời điểm đó |

```mermaid
flowchart TD
    A[Đặt lịch hoặc tiếp nhận không hẹn] --> B[Tạo ngữ cảnh lượt]
    B --> C[Xác minh và xác nhận tiếp nhận]
    C --> D[Bắt đầu phục vụ]
    D --> E[Các chặng trong phạm vi lượt]
    E --> F[Hoàn tất trực tiếp và bàn giao việc còn lại]
    F --> G[Kết thúc lượt]
    G --> H[Xử lý kết quả hoặc tài chính còn lại]
    H --> I[Hoàn tất trách nhiệm của đợt theo quy tắc]
    I --> J[Theo dõi công nợ còn lại nếu có]
    B --> K[Hủy trước phục vụ hoặc ghi nhận tạo nhầm]
```

Sơ đồ là một nhánh minh họa. Kết quả, giao dịch tiền và các công việc của đợt có thể diễn ra song song, không bắt buộc đợi lượt kết thúc mới bắt đầu. Nhánh hủy trước phục vụ và nhánh tạo nhầm phải có lý do riêng: người bệnh hủy một lần đã dự kiến khác với hệ thống vô tình tạo hai bản ghi cho cùng một lần tiếp nhận.

Lưu tối thiểu lịch sử thay đổi gồm trạng thái trước/sau, người thực hiện, vai trò, thời điểm sự kiện, thời điểm ghi nhận, lý do và phiên bản. Chuyển trạng thái không được xóa các bằng chứng đã phát sinh trước đó.

## 5. Quan hệ có phạm vi: không chỉ có một khóa `encounter_id`

Một quan hệ cần trả lời được **liên quan theo vai trò nào**, **có hiệu lực lúc nào**, **do cơ sở nào quản lý** và **là nguồn hay nơi thực hiện**.

```mermaid
flowchart LR
    P[Hồ sơ người bệnh] --> A[Lịch hẹn]
    P --> E[Lượt cấp cơ sở]
    P --> D[Đợt phục vụ]
    A -. liên kết kế hoạch và thực tế .-> E
    D -. quan hệ có loại và hiệu lực .-> E
    E --> S[Chặng nội bộ]
    E --> O[Yêu cầu phát sinh tại lượt]
    O --> W[Lần thực hiện dịch vụ]
    E -. lượt thực hiện .-> W
    W --> R[Kết quả và các phiên bản]
    W --> C[Dòng phí có định danh]
    C --> F[Phân bổ bên chịu và giao dịch tiền]
```

Sơ đồ phân biệt đối tượng nghiệp vụ, không áp đặt số bảng cơ sở dữ liệu hay số tài nguyên tích hợp. Các dịch vụ không có kết quả tài liệu vẫn có thể có bằng chứng hoàn thành riêng.

### Các quan hệ cần mô tả

| Quan hệ | Cách hiểu và ràng buộc trong mô hình ví dụ |
|---|---|
| Hồ sơ → lượt | Mỗi lượt của bài thuộc một người bệnh đã được xác định trong phạm vi cơ sở. Gộp hồ sơ trùng không tự gộp các lượt |
| Lịch ↔ lượt | Lịch có thể không dẫn đến lượt; một lịch có thể dẫn đến nhiều lượt theo cách tổ chức. Một lượt cũng có thể liên hệ nhiều lịch nguồn. Không mặc định quan hệ một-một |
| Đợt ↔ lượt | Một đợt có thể chưa có hoặc có nhiều lượt. Lượt có thể chưa gắn đợt hoặc có nhiều liên hệ theo các loại trách nhiệm; không dùng mọi liên hệ làm quan hệ chứa để cộng số lượt |
| Lượt → chặng | Cần phân biệt chặng cấp đơn vị với đơn vị đếm lượt cấp cơ sở. Nếu hệ thống dùng mô hình lượt cha/con thì lưu loại cấp và quy tắc chọn cấp báo cáo |
| Lượt nguồn → yêu cầu | Ghi nơi phát sinh yêu cầu và người có thẩm quyền. Không thay bằng lượt mới nhất của người bệnh |
| Yêu cầu → lần thực hiện | Theo dõi phần đã nhận, hoàn thành, hủy hoặc chuyển giao. Việc nhận lại cùng một thông điệp không tạo lần thực hiện mới |
| Lần thực hiện → lượt thực hiện | Phản ánh nơi diễn ra hoạt động thực tế. Nếu khác lượt nguồn, phải có liên kết bàn giao hợp lệ |
| Kết quả → lần thực hiện/yêu cầu | Giữ ngữ cảnh nguồn và chuỗi phiên bản. Bản sửa không trở thành một dịch vụ mới chỉ vì có mã phiên bản mới |
| Dòng phí → dịch vụ và tài khoản | Giữ nguồn phát sinh, thời điểm, đơn vị, phiên bản giá và bên chịu. Một quan hệ tham chiếu thêm vào đợt không được sinh thêm dòng thu |

### Đợt chính và liên hệ tham khảo

Để một báo cáo phân bổ số lượt theo đợt không đếm hai lần, An Bình quy định: **trong một loại báo cáo trách nhiệm và tại một thời điểm hiệu lực, mỗi lượt có tối đa một liên kết đợt chính**. Các liên kết khác chỉ là tham khảo hoặc thuộc một loại trách nhiệm khác.

Một bản ghi quan hệ có thể gồm:

```text
relation_id: LK-101
encounter_id: L-101
episode_id: D-01
relation_type: PRIMARY_FOR_FACILITY_ACTIVITY_REPORT
organization_id: AB-01
valid_from: 2027-01-05T08:10:00+07:00
valid_to: null
reason: Tiếp nhận theo phạm vi trách nhiệm D-01
approved_by_role: DieuPhoiCoSo
```

Đây là trường nghiệp vụ minh họa, không phải tài nguyên FHIR. `valid_to: null` chỉ nói liên kết chưa hết hiệu lực, không nói lượt hoặc đợt vẫn đang mở. Nếu phân loại lại, kết thúc hiệu lực quan hệ cũ và tạo quan hệ mới có căn cứ. Không sửa mất dấu quan hệ cũ rồi phát hành lại báo cáo như thể dữ liệu chưa từng thay đổi.

Nếu cơ sở thực sự yêu cầu nhiều đợt cùng chịu trách nhiệm một lượt, phải chọn rõ: báo cáo số lượt duy nhất trên tập hợp, báo cáo số liên hệ, hoặc phân bổ tỷ trọng có tổng bằng 1. Không vừa gán toàn bộ một lượt cho từng đợt vừa gọi tổng cộng là số lượt cơ sở.

## 6. Bộ dữ liệu tối thiểu để kiểm chứng phạm vi

Không cần thiết kế toàn bộ hệ thống trong bài này. Tuy vậy, thiếu các nhóm dữ liệu dưới đây sẽ khó phân biệt đúng đối tượng khi xảy ra ngoại lệ.

| Nhóm | Dữ liệu tối thiểu phục vụ bài toán ranh giới |
|---|---|
| Định danh | Mã người bệnh, mã định danh nguồn, cơ sở phát hành, tình trạng xác minh, lịch sử liên kết hồ sơ trùng |
| Lượt | Mã lượt ổn định, mã người bệnh, cơ sở quản lý, loại/cấp lượt, phạm vi phục vụ, trạng thái, lý do mở và kết thúc |
| Thời gian | Các mốc dự kiến/thực tế, múi giờ, thời điểm ghi nhận, lịch sử tạm dừng và tiếp tục nếu có |
| Đợt | Mã đợt, người bệnh, tổ chức chịu trách nhiệm, phạm vi trách nhiệm, thời hạn và điều kiện kết thúc |
| Quan hệ | Mã quan hệ, loại liên kết, nguồn/đích, hiệu lực, căn cứ, người có quyền phê duyệt |
| Yêu cầu/thực hiện | Mã yêu cầu và dòng dịch vụ, lượt nguồn, lượt thực hiện, trạng thái riêng, chứng cứ bàn giao |
| Kết quả | Mã kết quả logic, mã phiên bản, trạng thái phát hành, bản thay thế, lý do điều chỉnh, người duyệt |
| Tài chính | Mã dòng phí, tài khoản, trách nhiệm từng bên, giao dịch thu/hoàn, phân bổ, chứng từ điều chỉnh và công nợ |
| Kiểm soát | Khóa chống tạo lặp cho thao tác, phiên bản dữ liệu để tránh ghi đè đồng thời, nhật ký truy cập/thay đổi |

Khóa chống tạo lặp chỉ xử lý các lần gửi lại cùng thao tác. Nó không thay thế kiểm tra trùng nghiệp vụ giữa hai yêu cầu khác mã. Kiểm tra số điện thoại giống nhau cũng không đủ để gộp danh tính hay hủy lượt của người khác.

## 7. Sản phẩm mẫu: hai lượt, một đợt và nhiều sự kiện đến sau

### 7.1. Dữ kiện và quy ước

Tất cả dữ liệu thuộc cơ sở giả lập `AB-01`, múi giờ `UTC+07:00`. Các mốc dưới đây chỉ phục vụ kiểm thử phần mềm và phân tích quy trình.

- `NB-001` và `NB-009` là hai hồ sơ được xác minh về sau là của cùng một người giả lập. Trước khi phê duyệt gộp, đây chỉ là nghi vấn trùng.
- `H-01` là lịch hợp lệ ngày 05/01/2027. `H-02` là lịch bị tạo trùng qua kênh khác; việc tiếp nhận từ `H-02` được giữ lại để rà soát, chưa sinh lượt thứ hai.
- `D-01` là đợt theo dõi trách nhiệm phục vụ tại An Bình.
- `L-101` là lần tiếp nhận thực tế ngày 05/01. `L-102` là lần tiếp nhận thực tế ngày 06/01 để thực hiện phần việc được bàn giao.
- Cả hai lượt có liên kết đợt chính tới `D-01` trong báo cáo hoạt động cấp cơ sở.
- Ba dòng dịch vụ giả lập `DV-A`, `DV-B`, `DV-C` có yêu cầu phát sinh từ `L-101`. `DV-A` thực hiện tại `L-101`; `DV-B` bị hủy trước thực hiện; `DV-C` được bàn giao và thực hiện tại `L-102`.
- Các khoản bên bảo hiểm chịu trong bảng đã được xác nhận theo hợp đồng giả lập tại thời điểm chụp dữ liệu. Đây không phải tỷ lệ bảo hiểm thực tế và không dùng để suy ra quyền lợi của người thật.

### 7.2. Dòng sự kiện

| Thời điểm | Sự kiện | Hệ quả về phạm vi |
|---|---|---|
| 05/01 08:05 | Tiếp nhận phát hiện `H-02` có dấu hiệu trùng `H-01` và đặt yêu cầu từ `H-02` vào diện rà soát | Không tự gộp hồ sơ; không sinh lượt thứ hai trong lúc chưa xác minh |
| 05/01 08:10 | Xác nhận tiếp nhận theo `H-01`, tạo `L-101` và liên kết chính với `D-01` | Có một lượt đã được tiếp nhận |
| 05/01 08:20 | Bắt đầu phục vụ trong `L-101`; yêu cầu hợp lệ có ba dòng dịch vụ | Việc tạo ba dòng yêu cầu không tạo ba lượt |
| 05/01 08:25 | Thu trước 400.000 đồng từ người bệnh theo phân bổ dự kiến | Tiền thu trước không chứng minh cả ba dịch vụ đã thực hiện |
| 05/01 09:00 | `DV-A` đã hoàn thành; `DV-B` được phê duyệt hủy trước thực hiện | Giữ bằng chứng hoàn thành A, hủy B và dấu vết phí nguồn; không xóa `L-101` |
| 05/01 10:00 | Kết thúc phần phục vụ trực tiếp của `L-101`; `DV-C` được bàn giao sang lần tiếp nhận ngày sau, có bên nhận | `L-101` kết thúc, `D-01` còn trách nhiệm theo dõi; không giữ lượt mở chỉ để đợi C |
| 05/01 11:00 | Hoàn 200.000 đồng đã thu cho phần người bệnh chịu của `DV-B` | Giao dịch tài chính đến sau kết thúc lượt, không mở lượt mới |
| 05/01 13:00 | Quản lý hồ sơ phê duyệt gộp `NB-009` vào `NB-001` sau xác minh; xác nhận `H-02` là lịch trùng và hủy lịch này | Giữ định danh cũ, liên kết lịch và nhật ký. `L-101` không bị đổi thành mã khác |
| 05/01 14:00 | Phát hành `KQ-A/v1` gắn với lần thực hiện `DV-A` tại `L-101` | Không tạo lượt nhận kết quả chỉ vì phát hành điện tử |
| 06/01 08:30 | Tiếp nhận thực tế `L-102` và thực hiện `DV-C` theo bàn giao | Lượt nguồn yêu cầu vẫn là `L-101`; lượt thực hiện C là `L-102` |
| 06/01 09:30 | Kết thúc phần phục vụ trực tiếp của `L-102` | Tổng hai lượt cấp cơ sở, cùng một đợt |
| 06/01 10:00 | Người có thẩm quyền phát hành `KQ-A/v2` điều chỉnh thông tin hành chính, thay thế bản v1; thông báo cho bên nhận bản v1 theo phạm vi được phép | Một kết quả logic, hai phiên bản; không tăng lượt, dịch vụ hay phí |
| 06/01 10:30 | Ghi nhận đã nhận 250.000 đồng từ bên bảo hiểm | Ghi vào phần trách nhiệm bảo hiểm, không trừ vào nghĩa vụ của người bệnh |
| 06/01 11:00 | Đơn vị điều phối xác nhận xong trách nhiệm của `D-01` theo quy tắc ví dụ | Đợt kết thúc dù còn 50.000 đồng công nợ bảo hiểm do tài chính tiếp tục theo dõi |

Tại thời điểm chụp dữ liệu **06/01/2027 12:00 +07:00**: một người bệnh đã được xác minh, một đợt, hai lượt thực tế, hai dịch vụ hoàn thành, một dịch vụ hủy, một kết quả logic có hai phiên bản. Hai hàng lịch từng tồn tại không làm số lượt tăng thành ba hoặc bốn.

### 7.3. Phân biệt nguồn và nơi thực hiện

| Dòng dịch vụ | Lượt phát sinh yêu cầu | Lượt thực hiện | Trạng thái tại thời điểm chụp | Quan hệ phải bảo toàn |
|---|---|---|---|---|
| `DV-A` | `L-101` | `L-101` | Hoàn thành | `KQ-A/v1`, `KQ-A/v2` cùng về lần thực hiện A |
| `DV-B` | `L-101` | Không có lần thực hiện | Hủy trước thực hiện | Phí dự kiến/đã ghi nhận, điều chỉnh và khoản hoàn vẫn truy về dòng B |
| `DV-C` | `L-101` | `L-102` | Hoàn thành | Chứng cứ bàn giao từ lượt nguồn sang lượt thực hiện |

Nếu báo cáo khối lượng theo **nơi thực hiện**, A thuộc `L-101`, C thuộc `L-102`. Nếu báo cáo yêu cầu theo **nơi phát sinh**, cả A, B, C có nguồn `L-101`, nhưng B nằm trong cột hủy. Hai báo cáo trả lời hai câu hỏi khác nhau; không cộng chúng thành tổng số dịch vụ đã thực hiện.

### 7.4. Sản phẩm đầu ra: bộ tiêu chí nghiệm thu phạm vi

Bộ sản phẩm gồm dòng sự kiện mục 7.2, bảng nguồn/thực hiện mục 7.3, bảng đối chiếu tiền mục 8 và các tiêu chí dưới đây. Kiểm tra từng tiêu chí theo mốc sự kiện của ca An Bình; lưu mã đối tượng và lịch sử để đối chứng, không chỉ nhìn con số cuối màn hình.

| Mã | Given: dữ kiện có trước | When: thao tác/sự kiện | Then: kết quả nghiệm thu |
|---|---|---|---|
| AC-01 | H-01 đã tiếp nhận thành L-101 với khóa thao tác TN-H01-01 | Máy trạm gửi lại cùng thao tác do mất phản hồi | Trả lại L-101, không thêm lượt hay dòng thu; H-02 khác mã vẫn phải rà soát trùng nghiệp vụ riêng |
| AC-02 | L-101 đã kết thúc phần trực tiếp, C có bên nhận bàn giao | Có lần tiếp nhận thực tế ngày sau để thực hiện C | Tạo L-102 theo quy tắc cơ sở, cùng đợt chính D-01; C vẫn có lượt nguồn L-101 và lượt thực hiện L-102 |
| AC-03 | NB-009 đang nghi trùng NB-001, chưa có phê duyệt | Quản lý hồ sơ xác minh và phê duyệt liên kết sau đó | Trước duyệt không tự gộp; sau duyệt truy nguyên được cả hai định danh, giữ mã các lượt thực tế đã có; đánh giá lại quyền, không hợp nhất quyền tự động |
| AC-04 | B chưa thực hiện, phần người bệnh 200.000 đã thu và bảo hiểm 300.000 đã xác nhận | Người có quyền duyệt hủy B, tài chính hoàn thành công khoản hoàn | Dòng B có điều chỉnh -500.000; hoàn người bệnh đúng 200.000, giảm nghĩa vụ bảo hiểm 300.000, không tạo hoàn bảo hiểm khi chưa nhận tiền cho B |
| AC-05 | A hoàn thành tại L-101, KQ-A/v1 đã phát hành | Người có quyền phát hành v2 sửa thông tin hành chính khi cả hai lượt đã kết thúc | Một kết quả logic có hai phiên bản; v2 thay v1 nhưng vẫn truy về A và L-101; không thêm lượt, lần thực hiện hay phí; thông báo đúng bên đã nhận v1 và còn được phép nhận |
| AC-06 | Chụp dữ liệu lúc 06/01/2027 12:00 +07:00, hoàn 200.000 thành công, bảo hiểm trả 250.000 | Lập báo cáo hiện hành cấp cơ sở | Một người chuẩn, hai lượt, một đợt, hai dịch vụ hoàn thành, một hủy, một kết quả logic/hai phiên bản; giá trị ròng 500.000 = nhận ròng 450.000 + phải thu bảo hiểm 50.000 |

### 7.5. Vì sao chọn các điểm thiết kế này?

1. **Giữ lịch và lượt riêng, kiểm tra hai loại trùng riêng:** khóa thao tác làm lần gửi lại TN-H01-01 trả cùng L-101, còn H-02 qua kênh khác cần xác minh nghiệp vụ. Chỉ dùng một trong hai cơ chế sẽ bỏ lọt trùng hoặc chặn nhầm một lần tiếp nhận độc lập.
2. **Tách lượt nguồn và lượt thực hiện:** C cần nguồn yêu cầu L-101 để đối chiếu trách nhiệm và nơi thực hiện L-102 để báo cáo khối lượng. Ghi đè nguồn bằng lượt mới nhất làm mất bàn giao; giữ nguyên nguồn mà bỏ nơi thực hiện lại làm sai báo cáo ngày sau.
3. **Tách kết thúc lượt/đợt khỏi tài chính và phiên bản kết quả:** A phát hành muộn, sửa bản và B hoàn sau khi L-101 kết thúc. Các luồng riêng có chủ sở hữu cho phép kết thúc đúng phạm vi phục vụ mà không bỏ việc, cũng không tạo lượt giả để hợp thức hóa chứng từ.
4. **Quan hệ đợt và quyền có vai trò, thời hạn:** liên kết chính phục vụ đếm lượt không thay thế phân công xử lý hay quyền xem kết quả. Điều phối hoàn tất D-01 lúc 06/01 11:00 không xóa công việc theo dõi 50.000 của tài chính; quyền còn hiệu lực phải gắn đúng nhiệm vụ đó.

**Nhánh ngoại lệ để thử bộ sản phẩm:** Nếu khoản hoàn B bị lỗi thay vì thành công, AC-04 chưa đạt bước hoàn và AC-06 phải hiển thị tiền nhận ròng thực tế 650.000, phải hoàn người bệnh 200.000, phải thu bảo hiểm 50.000. Đối chiếu lúc đó là 500.000 = 650.000 + 50.000 - 200.000; số lượt/đợt vẫn 2/1. Tài chính kiểm tra kết quả giao dịch bằng mã gốc trước khi gửi lại với cơ chế chống lặp, không ghi đã trả chỉ vì có phê duyệt hoàn.

## 8. Tài chính: cùng đợt không đồng nghĩa cùng một khoản thu

Bảng sau là **giá trị bảng kê trước và sau điều chỉnh**, không phải quy tắc ghi nhận doanh thu kế toán. Toàn bộ số tiền là đồng giả lập, không có thuế, chiết khấu hay phí khác trong bài.

| Dòng | Giá trị trước điều chỉnh | Người bệnh chịu trước điều chỉnh | Bảo hiểm chịu trước điều chỉnh | Điều chỉnh vì hủy | Giá trị ròng |
|---|---:|---:|---:|---:|---:|
| `DV-A` | 300.000 | 100.000 | 200.000 | 0 | 300.000 |
| `DV-B` | 500.000 | 200.000 | 300.000 | -500.000 | 0 |
| `DV-C` | 200.000 | 100.000 | 100.000 | 0 | 200.000 |
| **Tổng** | **1.000.000** | **400.000** | **600.000** | **-500.000** | **500.000** |

Sau hủy B:

- Nghĩa vụ ròng của người bệnh: `400.000 - 200.000 = 200.000`.
- Nghĩa vụ ròng của bảo hiểm: `600.000 - 300.000 = 300.000`.
- Người bệnh đã nộp `400.000`, đã hoàn thực tế `200.000`, tiền nhận ròng từ người bệnh là `200.000`; không còn công nợ người bệnh trong ca này.
- Bảo hiểm đã thanh toán `250.000`, còn phải thu `300.000 - 250.000 = 50.000`.
- Tổng tiền nhận ròng: `400.000 - 200.000 + 250.000 = 450.000`.
- Đối chiếu cuối ca: `500.000 = 450.000 + 50.000`.

Khoản giảm trách nhiệm bảo hiểm 300.000 của B **không phải** tiền hoàn cho người bệnh. Không có giao dịch bảo hiểm đã thanh toán cho B trong ca này nên cũng không tạo một khoản hoàn bảo hiểm giả. Khoản 100.000 người bệnh chịu cho C là tiền thu trước cho phần việc ngày sau; chưa thực hiện C không có nghĩa được thu thêm 100.000 khi mở `L-102`.

Tài khoản `TC-01` trong ca được chọn để gom cả hai lượt của đợt cho thuận tiện đối chiếu. Cơ sở khác có thể tách tài khoản theo hợp đồng, bên thanh toán hoặc kỳ thu. Dù chọn cách nào, từng dòng phí vẫn phải có nguồn và từng giao dịch vẫn có phân bổ rõ. Không sao chép nguyên khoản thu của `L-101` sang `L-102` rồi cộng cả hai ở báo cáo đợt.

### Hai trạng thái cần tách khi hoàn tiền

`Đã duyệt hoàn` và `đã hoàn thành công` là hai sự kiện khác nhau. Nếu giao dịch hoàn 200.000 lỗi, người bệnh vẫn có khoản chờ hoàn 200.000; không được ghi tiền ra thực tế như ca đã hoàn tất. Gửi lại cùng yêu cầu hoàn phải kiểm tra mã giao dịch gốc và khóa chống lặp, tránh trả tiền hai lần.

Tương tự, quyền lợi bảo hiểm đang chờ xác nhận không được trình bày như khoản chắc chắn được chi trả. Cần tách số dự kiến, số đã xác nhận, số đã nhận và số đang tranh chấp nếu có. Ca này chỉ dùng số đã xác nhận để tập trung vào ranh giới lượt/đợt.

## 9. Báo cáo không đếm hai lần

### 9.1. Khai báo đơn vị đếm trước khi viết truy vấn

Một chỉ tiêu phải có: tên, đối tượng đếm, trạng thái được tính, cấp lượt, mốc thời gian dùng để vào kỳ, cơ sở chịu trách nhiệm, quy tắc xử lý dữ liệu sửa và thời điểm chụp dữ liệu.

Ví dụ định nghĩa của An Bình:

| Chỉ tiêu | Đơn vị và điều kiện | Kết quả ca tại 06/01 12:00 |
|---|---|---:|
| Người bệnh duy nhất hiện hành | Mã người chuẩn sau gộp đã phê duyệt | 1 |
| Lượt cấp cơ sở đã bắt đầu | Mã lượt cấp cơ sở có mốc bắt đầu thực tế trong 05–06/01, loại bản tạo nhầm | 2 |
| Lượt đã kết thúc phục vụ trực tiếp | Mã lượt cấp cơ sở có mốc kết thúc thực tế trong 05–06/01 | 2 |
| Đợt đã có hoạt động trong kỳ | Mã đợt có ít nhất một lượt chính bắt đầu trong kỳ | 1 |
| Dịch vụ đã thực hiện | Mã lần thực hiện hợp lệ, không dùng số dòng yêu cầu hay số phiên bản kết quả | 2 |
| Dòng dịch vụ hủy trước thực hiện | Mã dòng yêu cầu bị hủy, không gộp vào dịch vụ hoàn thành | 1 |
| Kết quả logic đã phát hành | Mã kết quả có ít nhất một phiên bản được phát hành | 1 |
| Phiên bản kết quả đã phát hành | Mã phiên bản, có bao gồm bản đã bị thay thế khi thống kê lịch sử | 2 |
| Giá trị ròng | Tổng dòng phí sau điều chỉnh, mỗi dòng nguồn tính đúng một lần | 500.000 |
| Tiền nhận ròng | Thu thành công trừ hoàn thành công, theo phân bổ trong phạm vi ca | 450.000 |
| Phải thu còn lại | Nghĩa vụ đã xác nhận trừ thanh toán ròng được phân bổ | 50.000 |

Ngày 05/01 có một lượt bắt đầu; ngày 06/01 có một lượt bắt đầu. Số người bệnh duy nhất toàn kỳ là 1, không phải cộng hai số người duy nhất hằng ngày thành 2. Tương tự, số đợt có hoạt động từng ngày không phải một đại lượng luôn cộng được qua các ngày.

### 9.2. Nguyên nhân nhân bản hàng thường gặp

Khi nối lượt → dịch vụ → kết quả → phiên bản → bên thanh toán, một lượt có thể xuất hiện ở nhiều hàng. Nếu cộng giá của A trên mỗi hàng phiên bản `KQ-A/v1` và `KQ-A/v2`, A bị tính hai lần. Nếu nối thêm hai bên chịu tiền, sai số tiếp tục tăng.

Cách xử lý nghiệp vụ:

1. Chọn đúng tập mã lượt cấp cơ sở theo trạng thái và mốc thời gian.
2. Tổng hợp dịch vụ tại cấp **lần thực hiện**; chọn kết quả hiện hành khi cần hiển thị nội dung, giữ riêng báo cáo lịch sử phiên bản.
3. Tổng hợp phí tại cấp **dòng phí và điều chỉnh**; không cộng lại mỗi khi dòng phí xuất hiện trong một quan hệ tham khảo.
4. Tổng hợp tiền tại cấp **giao dịch/phân bổ**, tránh nhân cả số tiền giao dịch khi một khoản thu phân bổ cho nhiều dòng.
5. Ghép các bảng đã tổng hợp theo phạm vi đã xác định.

`COUNT(DISTINCT ma_luot)` có thể giúp đếm lượt nhưng không sửa được một phép `SUM(so_tien)` đã bị nhân hàng. Cũng không dùng `SUM(DISTINCT so_tien)` để chữa, vì hai dòng phí hợp lệ có thể có cùng giá trị.

### 9.3. Báo cáo hiện hành và báo cáo đã chốt

Sau phê duyệt gộp hồ sơ, báo cáo hiện hành có thể quy về một người chuẩn. Báo cáo đã chốt trước đó phải có phiên bản, thời điểm chụp và quy trình điều chỉnh; không âm thầm thay bản cũ. Gộp người bệnh không giảm từ hai lượt xuống một nếu thực tế có hai lần phục vụ. Chỉ được loại một lượt tạo nhầm khi có bằng chứng và phê duyệt riêng đối với chính lượt đó.

## 10. Quyền truy cập gắn với nhiệm vụ, không chỉ với cùng một đợt

Cùng `D-01` không phải giấy phép để mọi nhân viên xem toàn bộ dữ liệu. Quyền phải xét vai trò, cơ sở, đơn vị nhận việc, quan hệ được phân công, mục đích sử dụng, thời hạn và các hạn chế của dữ liệu. Ví dụ ma trận dưới đây là thiết kế giả lập, không thay thế chính sách bảo mật hay yêu cầu pháp lý thực tế.

| Vai trò | Phạm vi cần dùng | Hành động bị chặn nếu không có quyền bổ sung |
|---|---|---|
| Tiếp nhận | Danh tính tối thiểu, lịch, mốc tiếp nhận và thông tin điều phối cần thiết | Tự gộp hồ sơ chỉ vì giống tên; đọc/sửa mọi kết quả trong đợt |
| Điều phối đợt | Quan hệ lượt/đợt, tiến độ và bên nhận bàn giao | Sửa kết quả hoặc quyết định lại phần bảo hiểm chịu |
| Đơn vị thực hiện `DV-C` | Yêu cầu C, dữ liệu cần thiết để nhận bàn giao, ngữ cảnh nguồn và lượt thực hiện | Tự chuyển A sang `L-102` hoặc truy cập mọi hồ sơ cũ không liên quan |
| Người duyệt kết quả được phân quyền | Bản nguồn, bản sửa và bằng chứng trong phạm vi được giao | Ghi đè xóa v1 hoặc sửa dòng tiền để khớp với thay đổi kết quả |
| Thu ngân/tài chính | Dòng phí, phần từng bên chịu, chứng từ thu/hoàn, trạng thái đối chiếu | Sửa nội dung kết quả; coi quyền thu tiền là quyền gộp người bệnh |
| Quản lý hồ sơ | Bằng chứng xác minh và phê duyệt liên kết định danh | Tự xóa lượt, hóa đơn, kết quả chỉ để dọn hồ sơ trùng |
| Kiểm toán được ủy quyền | Dấu vết cần thiết theo phạm vi kiểm tra | Thay đổi giao dịch hoặc phát hành bản kết quả mới |

Khi `L-101` kết thúc, quyền thao tác phục vụ đang mở có thể hết; quyền nhận kết quả muộn hoặc thực hiện đối soát được cấp theo nhiệm vụ còn hiệu lực. Không đóng toàn bộ quyền một cách máy móc khiến không ai xử lý việc đã bàn giao, cũng không để quyền rộng kéo dài vô thời hạn chỉ vì đợt từng liên quan.

Khi hồ sơ được gộp, phải đánh giá lại quyền trên dữ liệu sau liên kết. Không tự hợp nhất mọi quyền truy cập của hai hồ sơ thành một tập quyền lớn hơn. Khi điều chỉnh kết quả, thông báo đến những bên đã nhận phiên bản cũ theo đúng quyền và kênh được phép; không gửi rộng cho mọi người có tên trong đợt.

## 11. Bốn ngoại lệ phải chứng minh bằng dữ liệu

### 11.1. Đặt trùng lịch

Phát hiện dấu hiệu trùng theo danh tính đã xác minh, thời gian, nguồn lực và phạm vi dịch vụ. Đặt cảnh báo hoặc giữ xử lý khi còn nghi vấn. Nếu xác nhận là cùng một nhu cầu, chọn lịch giữ lại theo quy trình, hủy/đánh dấu lịch trùng có lý do và kiểm tra liên kết lượt đã có. Không tự hủy lịch của hai người dùng chung số điện thoại. Một lần gửi lại xác nhận tiếp nhận của `H-01` phải trả lại `L-101`, không sinh `L-103`.

### 11.2. Gộp hồ sơ trùng

Thu thập bằng chứng, kiểm tra các đối tượng đang mở, có người có thẩm quyền phê duyệt, giữ mã nguồn và nhật ký. Cần biết lịch, lượt, yêu cầu, kết quả, phí đang trỏ tới hồ sơ nào trước/sau khi liên kết. Nếu phát hiện gộp nhầm, phải có quy trình sửa liên kết được phê duyệt và đánh giá lại các dữ liệu đã gửi; không xóa hồ sơ nguồn rồi mất khả năng truy nguyên.

Trong ca này, `NB-009` trở thành định danh nguồn đã liên kết với `NB-001`; điều đó không phải lý do đổi chủ thể hoặc số lượng một cách mù quáng cho mọi đối tượng có cùng tên. Kết quả báo cáo cần nói rõ đang nhìn danh tính hiện hành hay danh tính tại thời điểm đã chốt.

### 11.3. Hủy dịch vụ đã thu tiền

Kiểm tra B chưa thực hiện, có quyền hủy và có dòng thu được phân bổ cho B. Ghi lý do hủy, điều chỉnh nghĩa vụ người bệnh 200.000 và bảo hiểm 300.000, tạo khoản hoàn người bệnh 200.000 rồi theo dõi trạng thái giao dịch thực. Không xóa B để biến lịch sử thành “chưa từng thu”. Nếu dịch vụ đã thực hiện, không áp dụng máy móc nhánh hủy trước thực hiện của bài; chuyển theo quy trình xử lý sai sót/điều chỉnh đã được cơ sở phê duyệt.

### 11.4. Điều chỉnh kết quả sau kết thúc lượt

Giữ `KQ-A/v1`, phát hành v2 với căn cứ, người duyệt, quan hệ thay thế và dấu vết thông báo. Màn hình thường dùng phải phân biệt bản hiện hành và bản bị thay thế. Truy xuất nguồn vẫn trở về A tại `L-101`; không gắn sang `L-102` chỉ vì v2 được phát hành ngày 06/01. Không tự thu thêm phí, mở lượt hay mở lại đợt do có phiên bản mới.

Nếu phát hiện kết quả gắn sai người hoặc sai dịch vụ, đây là sự cố cần khoanh vùng và xử lý theo quyền được phê duyệt; không coi việc đổi khóa liên kết trực tiếp trên dữ liệu là cách sửa thông thường. Phải đánh giá các bản đã gửi và bên nhận bị ảnh hưởng.

## 12. Câu hỏi cần chốt với cơ sở trước khi triển khai

- “Lượt khám” ở màn hình hiện tại là lượt cấp cơ sở, lượt cấp đơn vị hay dòng thanh toán? Các báo cáo đang dùng cùng định nghĩa không?
- Sự kiện nào tạo mã lượt và sự kiện nào khiến lượt đủ điều kiện được tính là đã phục vụ? Có phân biệt dự kiến, có mặt và bắt đầu thực tế không?
- Di chuyển nội bộ, quay lại cùng ngày, phục vụ qua kênh từ xa và qua ngày được xử lý theo quy tắc nào?
- Đợt phản ánh trách nhiệm của tổ chức nào, mở/kết thúc vì sự kiện nào, có thể tồn tại nhiều đợt đồng thời không?
- Nếu một lượt liên quan nhiều đợt, đâu là quan hệ chính cho từng báo cáo? Người nào được sửa phân loại và có hiệu lực từ lúc nào?
- Yêu cầu phát sinh ở lượt trước được thực hiện ở lượt sau thế nào? Ai nhận trách nhiệm với kết quả đến muộn?
- Còn việc chưa xong nào được phép bàn giao khi kết thúc lượt? Bên nhận phải xác nhận bằng dữ liệu gì?
- Thu trước, hủy, hoàn, bảo hiểm chậm trả và công nợ có làm thay đổi trạng thái lượt/đợt không? Nếu có, vì quy tắc cụ thể nào?
- Quyền truy cập còn hiệu lực sau kết thúc lượt theo nhiệm vụ nào và hết hạn khi nào?
- Báo cáo đang tính đối tượng duy nhất, số liên hệ hay số dòng? Dữ liệu sửa sau chốt được phát hành lại ra sao?

Một biên bản thống nhất tốt phải có ví dụ đầu vào, kết quả mong đợi và chủ sở hữu quyết định. Chỉ ghi “theo quy trình hiện tại” không đủ để kiểm chứng khi các phòng đang hiểu khác nhau.

## Lỗi thường gặp và cách sửa

| Biểu hiện/cách làm sai | Nguyên nhân hoặc hệ quả | Cách sửa có thể kiểm chứng |
|---|---|---|
| Mỗi lịch xác nhận được tính ngay là một lượt phục vụ | Trộn kế hoạch với thực tế, lịch trùng H-02 cũng bị đếm | Tách mã lịch/lượt; lọc lượt đã bắt đầu theo định nghĩa và kiểm tra mốc thực tế. H-01 + H-02 trong ca không phải hai lượt ngày 05/01 |
| Qua mỗi phòng hoặc quét mã lần nữa thì tạo thêm lượt cơ sở | Nhầm chặng nội bộ với đơn vị báo cáo; gửi lại mạng tạo bản ghi lặp | Công bố cấp lượt; các phòng ghi chặng trong L-101. Cùng khóa tiếp nhận trả cùng lượt, phạm vi mới phải có căn cứ tách |
| Mở lượt mới khi KQ-A/v2 phát hành ngày 06/01 | Lấy thời điểm phát hành làm sự kiện tiếp nhận, vừa tăng lượt vừa tăng khối lượng | Giữ v2 trong chuỗi KQ-A của lần thực hiện A/L-101; chỉ tạo lượt nếu có sự kiện tiếp nhận độc lập theo quy tắc |
| Chuyển nguồn yêu cầu C sang L-102 vì C thực hiện ở đó | Chỉ thiết kế một khóa lượt, mất nơi yêu cầu và dấu vết bàn giao | Lưu riêng lượt nguồn L-101, lượt thực hiện L-102 và chứng cứ bên nhận; báo cáo chọn đúng vai trò quan hệ |
| Cộng phí trên từng hàng kết quả, phiên bản hoặc bên chịu tiền | Phép nối nhân bản A và tiền thu; đếm lượt duy nhất không sửa được tổng tiền | Tổng hợp riêng dòng phí/điều chỉnh và giao dịch/phân bổ trước khi ghép; không dùng tổng các số tiền khác nhau để thay cho định danh dòng |
| Gộp NB-009 thì gộp cả lượt hoặc mở toàn bộ quyền của hai hồ sơ | Nhầm liên kết định danh với sửa sự kiện và cộng quyền; rủi ro mất lịch sử, truy cập quá mức | Có xác minh, phê duyệt, giữ mã nguồn; giữ hai lượt thật và xét lại quyền theo vai trò/nhiệm vụ/thời hạn, không lấy hợp của hai tập quyền |
| Phê duyệt hoàn được ghi như tiền đã ra, hoặc hoàn cả 500.000 của B cho người bệnh | Trộn nghĩa vụ từng bên với tiền thực nhận; lệch quỹ và tạo hoàn sai đối tượng | Chỉ ghi tiền ra khi giao dịch thành công; B hoàn người bệnh 200.000, giảm trách nhiệm bảo hiểm 300.000. Nếu hoàn lỗi, giữ khoản phải hoàn 200.000 |

## Bài thực hành

Các bài là các ca kiểm thử độc lập, không cộng dồn thay đổi giữa các bài. Mọi mã, ngày giờ và số tiền đều giả lập; chỉ phân tích vận hành, không lựa chọn dịch vụ chuyên môn.

### Bài 1: Thay đổi một sự kiện

Giữ nguyên ca An Bình, nhưng DV-C được thực hiện tiếp trong L-101 trước khi kết thúc ngày 05/01; người bệnh không quay lại ngày 06/01 và không có lần tiếp nhận mới. Dữ kiện chốt để tự giải: chỉ có đợt D-01; A và C hoàn thành, B hủy; A có KQ-A/v1 ngày 05/01 và v2 ngày 06/01, C không có kết quả tài liệu riêng trong bài. Tiền thu/hoàn và nghĩa vụ từng bên giữ nguyên, chụp dữ liệu 06/01/2027 12:00 +07:00.

**Đầu ra:** bảng năm chỉ số gồm số lượt, đợt, dịch vụ hoàn thành, kết quả logic và phiên bản kết quả; cặp lượt nguồn/lượt thực hiện của C; một câu giải thích vì sao phát hành v2 ngày sau không đủ để tạo L-102.

### Bài 2: Hoàn tiền chưa thành công

Giữ nguyên ca gốc có hai lượt L-101/L-102 thuộc D-01, nhưng khoản hoàn người bệnh 200.000 mới được duyệt, giao dịch chưa thành công tại thời điểm chụp. Dữ kiện tài chính độc lập: giá trị ròng sau hủy B là 500.000, người bệnh chịu 200.000, bảo hiểm chịu 300.000; người bệnh đã nộp 400.000, bảo hiểm đã trả 250.000; không có giao dịch khác.

**Đầu ra:** tính tiền nhận ròng thực tế, khoản còn phải hoàn cho người bệnh, khoản còn phải thu bảo hiểm và phương trình đối chiếu; nêu hành động an toàn trước khi gửi lại lệnh hoàn. Giải thích vì sao không dùng số tiền đang giữ để kết luận đã thu vượt giá trị ròng mà bỏ qua nghĩa vụ hoàn.

### Bài 3: Một lượt có hai liên kết đợt

Có ba hàng quan hệ còn hiệu lực của cùng người giả lập: L-101 → D-01 loại chính; L-102 → D-01 loại chính; L-102 → D-02 loại tham khảo. Hai lượt đã bắt đầu thực tế tại AB-01 trong kỳ 05–06/01/2027; không có lượt khác. Quy tắc báo cáo hoạt động cấp cơ sở chỉ phân bổ theo liên kết đợt chính. Báo cáo hiện đếm ba hàng quan hệ và kết luận có ba lượt.

**Đầu ra:** số lượt duy nhất toàn cơ sở, số lượt phân bổ chính theo từng đợt và số quan hệ; mô tả cách chọn dữ liệu mà không xóa liên kết tham khảo hợp lệ. Nêu điều kiện để con số ba vẫn đúng với một chỉ tiêu khác.

### Bài 4: Trùng lịch hay hai người khác nhau?

Tại cơ sở giả lập AB-02 ngày 09/02/2027, hai lịch H-21/H-22 cùng giờ dùng chung số điện thoại gia đình nhưng tên và định danh nguồn khác nhau, chưa xác minh. Nhân viên tiếp nhận chỉ có quyền rà soát lịch và tiếp nhận, không có quyền phê duyệt gộp hồ sơ. Sau xác minh được phép, bằng chứng cho thấy hai người khác nhau, cả hai được phục vụ trong hai phạm vi tiếp nhận độc lập. Khung nguồn lực cho phép hai lịch theo quy tắc của AB-02, không có vi phạm công suất. Yêu cầu tiếp nhận H-21 được gửi lại hai lần với cùng khóa K-21.

**Đầu ra:** bảng quyết định trước/sau xác minh cho thao tác hủy lịch, gộp hồ sơ, tạo lượt và xử lý gửi lại; số người và số lượt sau cùng; tối thiểu bốn dữ liệu phải lưu làm bằng chứng. Không kế thừa quy tắc gom đợt của An Bình khi AB-02 chưa định nghĩa.

### Bài 5: Thiết kế kiểm thử thời điểm và quyền sau kết thúc lượt

Cơ sở giả lập AB-03 có người NB-31, lượt duy nhất L-31 và đợt D-31 đã kết thúc phần trách nhiệm phục vụ lúc 10/03/2027 16:00 +07:00. Yêu cầu X phát sinh và hoàn thành tại L-31, không có phục vụ mới; kết quả logic KQ-X/v1 phát hành lúc 15:00. Ngày 11/03 lúc 08:00, hệ thống nhận bản sửa hành chính v2 được người có quyền duyệt lúc 07:55; lưu cả mốc phát hành 07:55 và mốc nhận 08:00. Người R1 được giao xử lý bản sửa từ 07:30–09:00 ngày 11/03, tài khoản T1 chỉ có quyền đối chiếu tiền, không quyền xem nội dung kết quả; bên nhận v1 có mã BN-1 còn được phép nhận bản cập nhật qua kênh đã duyệt. Không có phí mới hay công nợ. Báo cáo Q0 đã chốt lúc 10/03 17:00, báo cáo Q1 chụp lúc 11/03 08:05; Q0 là bản cố định, chỉ thay bằng phiên bản báo cáo điều chỉnh được phê duyệt.

**Đầu ra:** bốn tiêu chí Given–When–Then kiểm chứng (1) lượt/đợt và nguồn, (2) hai loại mốc thời gian, (3) quyền R1/T1 và nhật ký thông báo BN-1, (4) bản Q0 so với Q1. Nêu kết quả/phiên bản nào hiển thị hiện hành và có được thu thêm tiền hay không.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

1. **Bài 1:** Một lượt, một đợt, hai dịch vụ hoàn thành, một kết quả logic và hai phiên bản; nguồn/thực hiện C đều là L-101. Không có L-102 vì không phát sinh tiếp nhận mới, v2 chỉ đổi phiên bản của kết quả cũ. Việc sang ngày hay thêm phiên bản không phải ranh giới lượt theo quy ước bài.
2. **Bài 2:** Nhận ròng thực tế 400.000 + 250.000 = **650.000**; phải hoàn người bệnh **200.000**; phải thu bảo hiểm 300.000 - 250.000 = **50.000**. Đối chiếu 500.000 = 650.000 + 50.000 - 200.000. Số đang giữ bao gồm nghĩa vụ phải trả lại, không phải giá trị ròng tăng thêm. Trước khi gửi lại, tra trạng thái giao dịch bằng mã gốc, phân biệt lỗi chắc chắn với chưa rõ kết quả và dùng khóa chống lặp; giữ dấu vết phê duyệt riêng với hoàn thành công. Số lượt/đợt không tăng do hoàn còn treo.
3. **Bài 3:** Có **hai lượt duy nhất**, D-01 được phân bổ chính hai lượt, D-02 không có lượt chính trong dữ kiện và có một lượt liên hệ tham khảo. Có **ba quan hệ**; con số ba chỉ đúng nếu gọi rõ là số liên kết. Lọc loại chính cho báo cáo phân bổ, chọn mã lượt duy nhất ở cấp cơ sở, tổng hợp trước khi ghép; giữ nguyên hàng tham khảo vì không phải dữ liệu lỗi.
4. **Bài 4:** Trước xác minh, ghi nghi vấn, giữ xử lý nếu chính sách yêu cầu và không tự hủy lịch hay gộp hồ sơ bằng số điện thoại. Sau xác minh hai người khác nhau, giữ cả H-21/H-22, tạo hai lượt theo hai lần tiếp nhận độc lập; gửi lại K-21 trả cùng lượt H-21, không tạo lượt thứ ba. Kết quả có **hai người, hai lượt**; chưa đủ dữ kiện kết luận số đợt. Bằng chứng gồm mã lịch/định danh nguồn, kết quả xác minh và người xác minh, mốc thực tế/mốc ghi nhận, khóa K-21 và mã lượt trả về, vai trò thực hiện/nhật ký xử lý. Nhân viên tiếp nhận không được vượt quyền gộp dù có bằng chứng giống nhau.
5. **Bài 5:** Có thể viết bốn tiêu chí như sau:
   - Given L-31/D-31 đã kết thúc và X có nguồn/thực hiện L-31, When nhận v2 mà không có phục vụ mới, Then vẫn một lượt/một đợt, KQ-X giữ nguồn X/L-31, không tự mở lại lượt/đợt hoặc phát sinh phí.
   - Given phát hành v2 lúc 07:55 và hệ thống nhận 08:00 ngày 11/03, When xem lịch sử, Then lưu/hiển thị đúng cả hai mốc +07:00, không ghi đè mốc kết thúc lượt 16:00 ngày 10/03. Vì mốc sự kiện khác mốc ghi nhận, truy vấn theo kỳ phải công bố mốc dùng.
   - Given phân công R1 còn hạn lúc 08:05 và T1 chỉ đối chiếu tiền, When hai người yêu cầu xem bản sửa, Then R1 được truy cập đúng nhiệm vụ còn T1 bị từ chối nội dung; ghi nhật ký kiểm tra quyền. Thông báo BN-1 qua kênh đã duyệt phải ghi bên nhận, phiên bản, thời điểm gửi, trạng thái giao nhận/thất bại để theo dõi, không coi đã gửi là đã nhận.
   - Given Q0 đã chốt trước v2 còn Q1 chụp sau khi nhận v2, When đối chiếu, Then Q0 giữ ảnh chụp v1 và mã phiên bản báo cáo; Q1 dùng v2 hiện hành, cho phép truy lịch sử v1 bị thay thế. Có một kết quả logic, hai phiên bản trong lịch sử tại Q1; không sửa âm thầm Q0. Do không có hoạt động/phí mới, không thu thêm tiền.

</details>

## Câu hỏi tự kiểm tra

1. Một bản ghi lượt dự kiến có chứng minh đã có một lượt bắt đầu phục vụ không? Cần xem mốc nào trước khi đếm?
2. Vì sao kết thúc lượt có thể không trùng với tất toán tài chính? Điều kiện nào ngăn công việc còn lại bị bỏ quên?
3. Khóa chống tạo lặp và kiểm tra trùng nghiệp vụ giải quyết hai loại vấn đề khác nhau thế nào?
4. Vì sao đếm mã lượt duy nhất không tự sửa được tổng phí bị nhân hàng khi nối dữ liệu phiên bản kết quả?
5. Cùng một đợt có đủ để nhân viên xem mọi kết quả của người bệnh không? Quyền cần xét thêm những gì?
6. Vì sao không được mặc định đợt nội bộ là EpisodeOfCare, tài khoản viện phí là Account và mã trạng thái tiếng Việt là mã FHIR?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Không.** Bản dự kiến phản ánh chuẩn bị, chưa chứng minh phục vụ. Báo cáo phải dùng mốc bắt đầu thực tế, trạng thái, cấp lượt và quy tắc loại bản tạo nhầm đã thống nhất; mốc tạo bản ghi hay có mặt sớm không thay thế mốc này.
2. Lượt quản lý phạm vi tiếp nhận/phục vụ, còn giao dịch thu/hoàn và công nợ có vòng đời riêng. Chỉ kết thúc theo quy tắc khi việc chưa xong có chủ sở hữu/bên nhận, nội dung bàn giao, thời hạn hoặc cơ chế theo dõi và bằng chứng nhận trách nhiệm; không đóng lượt rồi xóa công việc.
3. Khóa chống lặp nhận biết các lần gửi lại **cùng thao tác** để trả cùng kết quả. Kiểm tra trùng nghiệp vụ nhận biết các yêu cầu khác mã nhưng có thể cùng nhu cầu. Cần kết hợp vì hai kênh tạo hai lịch có mã khác sẽ không bị chặn chỉ bằng khóa thao tác.
4. Phép đếm chỉ khử lặp mã lượt trong chỉ tiêu đếm; mỗi bản sao dòng phí vẫn bị cộng trong tổng tiền. Phải tổng hợp đúng dòng phí/điều chỉnh và giao dịch/phân bổ trước khi ghép, không loại các dòng có giá bằng nhau vì chúng có thể đều hợp lệ.
5. **Không.** Cần vai trò, cơ sở/đơn vị, phân công, mục đích, phạm vi dữ liệu, thời hạn và hạn chế tương ứng. Liên hệ đợt chỉ là một yếu tố ngữ cảnh, không thay thế kiểm tra quyền; sau gộp hồ sơ cũng không cộng quyền tự động.
6. Đợt nội bộ có thể chỉ là nhóm lượt hoặc phạm vi điều phối, khác ngữ nghĩa theo dõi trách nhiệm của EpisodeOfCare; tài khoản nội bộ có thể chứa cấu trúc tính tiền vượt phạm vi Account. Phải chốt ngữ nghĩa, phiên bản và hồ sơ triển khai rồi ánh xạ trường/mã có kiểm chứng. Tên tương tự không chứng minh tương đương hay tuân thủ FHIR.

</details>

## Checklist trước khi xuất bản

- [ ] Định nghĩa sáu thành phần của phạm vi lượt; chỉ rõ cấp cơ sở và chặng nội bộ, có chủ sở hữu quy tắc gom/tách.
- [ ] Tách hồ sơ, lịch, lượt, đợt, yêu cầu, lần thực hiện và kết quả; mã lịch/phiên bản không được dùng làm mã lượt mặc định.
- [ ] Lưu mốc sự kiện và mốc ghi nhận kèm múi giờ; báo cáo công bố trạng thái, đơn vị đếm và mốc vào kỳ.
- [ ] Truy nguyên C từ yêu cầu tại L-101 tới thực hiện L-102, có bên nhận bàn giao và không ghi đè nguồn.
- [ ] Xác minh trước xử lý H-02 hoặc gộp NB-009; có phê duyệt đúng quyền, lịch sử định danh và kiểm thử gửi lại TN-H01-01 không thêm lượt.
- [ ] Giữ B cùng chứng từ hủy/điều chỉnh; chỉ hoàn 200.000 đã thu của người bệnh, không hoàn giả phần bảo hiểm chưa nhận.
- [ ] Kiểm chứng cả hoàn thành công và hoàn lỗi: ca gốc 500.000 = 450.000 + 50.000; ca lỗi 500.000 = 650.000 + 50.000 - 200.000.
- [ ] Phân biệt một KQ-A với v1/v2, giữ bản bị thay thế, nguồn A/L-101, căn cứ, người duyệt và nhật ký thông báo đúng bên nhận.
- [ ] Báo cáo ca gốc tại 06/01/2027 12:00 +07:00 cho 2 lượt/1 đợt; liên kết tham khảo, phiên bản và phân bổ tiền không làm nhân bản chỉ tiêu.
- [ ] Quyền sau kết thúc/gộp hồ sơ được đánh giá theo nhiệm vụ và thời hạn; thu ngân không mặc nhiên xem/sửa kết quả.
- [ ] Báo cáo đã chốt giữ ảnh chụp và phiên bản; mọi điều chỉnh có căn cứ, không ghi đè lịch sử hoặc xóa lượt thật.
- [ ] Nêu rõ mô hình nội bộ, chỉ tham khảo FHIR R4 4.0.1 khi ngữ nghĩa phù hợp; tất cả dữ liệu là giả lập và không có hướng dẫn chẩn đoán/điều trị.

## 13. Kết luận

Ranh giới lượt và đợt là ranh giới trách nhiệm vận hành, không chỉ là hai mã để nối bảng. Lượt cần có sự kiện tiếp nhận, phạm vi phục vụ và điều kiện kết thúc rõ; đợt nối các lượt theo phạm vi trách nhiệm đã xác định. Hồ sơ người bệnh, lịch, yêu cầu, lần thực hiện, phiên bản kết quả và tài chính giữ vòng đời riêng nhưng phải truy nguyên được với nhau.

Trong ca gốc, gộp hai hồ sơ, hủy một dịch vụ và phát hành bản kết quả điều chỉnh vẫn chỉ có **hai lượt thực tế trong một đợt**. Đếm đúng bắt đầu từ định nghĩa đúng đối tượng; đối chiếu đúng cần giữ nguyên nguồn phát sinh, phiên bản, phần từng bên chịu và người được quyền thao tác.

## Tài liệu tham khảo

Các tài nguyên FHIR dưới đây giúp kiểm tra ý nghĩa khi trao đổi dữ liệu. Chúng không thay thế quyết định ranh giới nghiệp vụ của cơ sở:

- [HL7 FHIR R4 Encounter, Scope and Usage và Boundaries and Relationships](https://hl7.org/fhir/R4/encounter.html): mức gom hoạt động thành Encounter có thể khác nhau giữa tổ chức; có quan hệ `partOf`. Tài liệu phân biệt Encounter với Appointment. Vì vậy phải công bố cấp lượt và quy tắc gom/tách trước khi ánh xạ.
- [HL7 FHIR R4 EpisodeOfCare](https://hl7.org/fhir/R4/episodeofcare.html): mô tả quan hệ người bệnh với tổ chức trong một khoảng trách nhiệm, trong đó có thể phát sinh các Encounter. “Đợt phục vụ” nội bộ chỉ ánh xạ sang tài nguyên này khi ngữ nghĩa phù hợp; không phải mọi nhóm lượt, gói thanh toán hay hồ sơ tổng hợp đều là EpisodeOfCare.
- [HL7 FHIR R4 Appointment](https://hl7.org/fhir/R4/appointment.html): mô tả đặt hẹn cho một thời điểm và có thể dẫn đến một hoặc nhiều Encounter. Không dùng mã lịch làm mã lượt mặc định, cũng không mặc định một lịch chỉ sinh đúng một lượt.
- [HL7 FHIR R4 Account](https://hl7.org/fhir/R4/account.html): phục vụ theo dõi tài chính và trách nhiệm thanh toán; phần tính toán/phân bổ còn phụ thuộc hệ thống viện phí. Không coi Account là hóa đơn hay bằng chứng đã thanh toán, và không suy ra quan hệ một tài khoản cho một lượt.

Các liên kết cố định ở **R4 4.0.1** để người học đối chiếu một phiên bản xác định. Các trạng thái, mã và trường nội bộ của ca không được tuyên bố là bảng mã FHIR. Khi tích hợp thực tế, cần thống nhất phiên bản chuẩn, hồ sơ triển khai, định danh, vai trò từng hệ thống và bảng ánh xạ cụ thể, thay vì suy ra chỉ từ tên tiếng Việt “lượt” hay “đợt”.
