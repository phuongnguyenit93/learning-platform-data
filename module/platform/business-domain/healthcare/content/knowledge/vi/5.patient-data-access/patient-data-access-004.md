# Quyền thu ngân và bảo hiểm đối với dữ liệu chi phí và quyền lợi

> **Trọng tâm bài học:** Phân tích quyền của thu ngân, nghiệp vụ bảo hiểm và bên chi trả trên từng dòng phí, quyền lợi và chứng từ, thay vì mở chung toàn bộ hồ sơ người bệnh. **Nguyên tắc cốt lõi:** Chỉ cung cấp dữ liệu tối thiểu đúng nhiệm vụ, đồng thời tách trách nhiệm chi trả khỏi tiền đã nhận và giữ dấu vết mọi điều chỉnh.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt quyền trên hồ sơ người bệnh với quyền trên lượt khám, chỉ định, khoản thu và hồ sơ yêu cầu thanh toán.
2. Xác định dữ liệu tối thiểu cho từng vai trò thu ngân, nghiệp vụ bảo hiểm và bên chi trả.
3. Tách số tiền dự kiến, phần được xác nhận và dòng tiền thực tế.
4. Thiết kế xử lý ngoại lệ có kiểm soát cho gộp hồ sơ, hủy dịch vụ đã thu và điều chỉnh kết quả có lưu vết.
5. Viết tiêu chí kiểm chứng quyền truy cập bằng dữ liệu giả lập, bao gồm cả trường hợp bị từ chối.

## 1. Bài toán quyền truy cập trong thanh toán y tế

Một lượt khám có thể đi qua đặt lịch, tiếp nhận, chỉ định dịch vụ, thực hiện, trả kết quả, cấp phát thuốc, thu tiền và đối chiếu với bên chi trả. Thu ngân và nhân sự bảo hiểm cùng làm việc với số tiền nhưng không cần có cùng quyền xem hoặc sửa dữ liệu.

- **Thu ngân** cần biết đúng người, đúng khoản phải thu, ai chịu khoản đó, đã thu bao nhiêu và còn phải xử lý gì.
- **Nhân sự nghiệp vụ bảo hiểm tại cơ sở** cần biết điều kiện quyền lợi, căn cứ cho phần đề nghị bên chi trả thanh toán, trạng thái chấp thuận và lý do chênh lệch.
- **Bên chi trả bên ngoài** chỉ nhận phần dữ liệu thuộc hồ sơ yêu cầu thanh toán mà họ được phép xử lý, không mặc nhiên được tra cứu toàn bộ hồ sơ người bệnh.

Nếu giới hạn quá ít, nhân viên không thể giải thích khoản thu hoặc hoàn tất hồ sơ. Nếu cấp quyền quá rộng, một thao tác tính tiền có thể trở thành đường truy cập vào kết quả khám, dữ liệu nhạy cảm hoặc hồ sơ của người không thuộc phạm vi công việc.

Bài học này tập trung vào phân tích nghiệp vụ của **BUSINESS_DOMAIN_HEALTHCARE**: xác định dữ liệu cần dùng, quyền được thực hiện, phần viện phí từng bên chịu và cách giữ dấu vết khi thông tin thay đổi. Không hướng dẫn chẩn đoán, điều trị hay quyết định chuyên môn y tế.

> Tất cả người bệnh, hợp đồng, mức hưởng, số tiền và quy tắc bên chi trả dưới đây là **giả lập cho học tập**. Không áp dụng chúng để kết luận quyền lợi bảo hiểm thực tế. Chính sách thật phải được đối chiếu với thỏa thuận, quy trình được phê duyệt và nguồn xác nhận của bên chi trả tương ứng.

## 2. Không đồng nhất các đối tượng nghiệp vụ

Quyền truy cập cần gắn với đúng đối tượng, không chỉ gắn với một màn hình mang tên “thông tin người bệnh”.

| Đối tượng | Ý nghĩa trong quy trình | Dữ liệu thu ngân thường cần | Dữ liệu nghiệp vụ bảo hiểm có thể cần |
|---|---|---|---|
| Hồ sơ người bệnh | Danh tính và mã định danh nội bộ; có thể được liên kết sau xử lý trùng | Mã người bệnh, tên để đối chiếu, thông tin định danh được che bớt khi phù hợp | Thông tin định danh cần để khớp người được bảo hiểm, không phải toàn bộ hồ sơ sức khỏe |
| Lịch hẹn | Dự kiến thời điểm, nơi và loại tiếp nhận | Trạng thái lịch, mã đặt chỗ hoặc đặt cọc nếu liên quan | Thường không cần lịch sử hẹn; chỉ phần phục vụ điều kiện hoặc hồ sơ cụ thể nếu có |
| Lượt khám | Một lần tiếp nhận thực tế tại cơ sở | Mã lượt, thời gian, cơ sở, nhóm thanh toán, trạng thái đóng/mở | Mã lượt và thuộc tính hành chính cần chứng minh phạm vi yêu cầu thanh toán |
| Chỉ định dịch vụ hoặc thuốc | Yêu cầu thực hiện được ghi trong quy trình chuyên môn | Mã dòng tính phí, tên hiển thị cho thanh toán, số lượng, trạng thái thực hiện/hủy | Mã dịch vụ, số lượng, trạng thái, căn cứ cần thiết cho quy tắc chi trả giả lập |
| Kết quả | Sản phẩm ghi nhận sau thực hiện, có thể có các phiên bản điều chỉnh | Mặc định chỉ cần dấu hiệu “đã có kết quả”, không cần nội dung kết quả | Chỉ tài liệu hoặc phần thông tin cần thiết đã được cấp quyền để chứng minh hồ sơ; không tự động mở toàn bộ kết quả |
| Khoản phí | Giá, giảm trừ, phân bổ trách nhiệm trả và số dư | Chi tiết khoản thu, khoản hoàn, chứng từ và trạng thái | Khoản đề nghị thanh toán, giới hạn, phần loại trừ và số tiền được xác nhận |
| Hồ sơ quyền lợi | Thông tin hợp đồng/thẻ, kết quả kiểm tra quyền lợi, hạn mức được phản hồi | Tóm tắt phần người bệnh phải trả và trạng thái chờ xác nhận | Thông tin chi tiết cần để kiểm tra và giải quyết quyền lợi trong phạm vi được giao |
| Yêu cầu thanh toán | Hồ sơ gửi một bên chi trả cho một phạm vi dịch vụ | Tổng phần đã xác nhận, đang chờ và chênh lệch có ảnh hưởng đến thu tiền | Nội dung yêu cầu, bằng chứng đính kèm được phép, phản hồi, lịch sử bổ sung/điều chỉnh |

**Ba phân biệt quan trọng:**

- Đặt lịch không đồng nghĩa đã có lượt khám. Hai lịch cùng giờ không được tự tạo hai khoản viện phí đã phát sinh.
- Một chỉ định có thể chưa thực hiện, đã thực hiện hoặc bị hủy. Có chỉ định không đồng nghĩa được tính phí hay được bên chi trả chấp nhận.
- Có kết quả không đồng nghĩa mọi nhân viên liên quan đến thanh toán được đọc nội dung kết quả.

Quyền xem chứng từ viện phí cũng không kéo theo quyền sửa hồ sơ người bệnh, sửa chỉ định, ký kết quả hoặc cấp phát thuốc.

## 3. Xác định vai trò và ranh giới trách nhiệm

Tên chức danh chưa đủ để quyết định quyền. Một nhân viên có thể làm việc tại nhiều cơ sở, nhiều ca hoặc xử lý các hợp đồng khác nhau. Quyền phải xác định cả **phạm vi công việc đang được giao**.

### 3.1. Các vai trò giả lập

- **TN – Thu ngân:** lập khoản thu từ dữ liệu đã được duyệt, nhận tiền, phát hành chứng từ theo quyền, xem số dư và khởi tạo đề nghị hoàn tiền.
- **BH – Nghiệp vụ bảo hiểm nội bộ:** kiểm tra quyền lợi, chuẩn bị yêu cầu thanh toán, theo dõi phản hồi, giải thích phần chênh lệch và đề nghị điều chỉnh phân bổ.
- **TC – Kiểm soát tài chính:** duyệt các ngoại lệ tài chính được giao như hoàn tiền hoặc điều chỉnh công nợ; không mặc nhiên được xem nội dung chuyên môn.
- **HS – Quản trị hồ sơ được ủy quyền:** xác minh và thực hiện gộp hồ sơ trùng theo quy trình riêng.
- **CM – Nhân sự chuyên môn được phân quyền:** xác lập trạng thái thực hiện, điều chỉnh chỉ định/kết quả theo trách nhiệm chuyên môn.
- **BT – Bên chi trả bên ngoài:** tiếp nhận, phản hồi yêu cầu thanh toán thuộc đúng hợp đồng và phạm vi được phép.

Đây là các vai trò nghiệp vụ giả lập, không phải yêu cầu mọi cơ sở phải có đúng các chức danh trên. Nếu cơ sở nhỏ cần một người kiêm nhiệm, hệ thống vẫn cần phân biệt vai trò đang sử dụng, giao dịch tự lập và người có thẩm quyền duyệt. Không giải quyết thiếu người bằng tài khoản dùng chung hoặc bỏ bước kiểm soát.

### 3.2. Ma trận quyền tối thiểu tham chiếu

Ký hiệu: **Xem** = được đọc trong phạm vi; **Lập** = tạo đề nghị/giao dịch theo quy trình; **Duyệt** = xác nhận có thẩm quyền; **Không** = mặc định không được phép. Những ô “có điều kiện” cần được chuyển thành điều kiện kiểm chứng được.

| Nhóm dữ liệu/thao tác | TN | BH | TC | BT |
|---|---|---|---|---|
| Danh tính tối thiểu của người thuộc lượt đang xử lý | Xem | Xem | Xem nếu cần xử lý giao dịch | Chỉ trong yêu cầu được phép nhận |
| Khoản phí và phân bổ người trả | Xem; lập thu theo số đã duyệt | Xem; lập đề nghị điều chỉnh phần quyền lợi | Duyệt trong phạm vi phân công | Xem phần thuộc yêu cầu của mình |
| Kết quả kiểm tra quyền lợi | Xem tóm tắt cần thu tiền | Xem chi tiết thuộc hồ sơ được giao | Xem căn cứ tài chính cần thiết | Xem phần do mình tiếp nhận/xác nhận |
| Nội dung kết quả chuyên môn | Không mặc định | Có điều kiện, chỉ phần cần cho hồ sơ | Không mặc định | Chỉ chứng cứ được phép chia sẻ cho yêu cầu cụ thể |
| Sửa kết quả, sửa chỉ định | Không | Không | Không | Không |
| Đổi mức hưởng hoặc lý do loại trừ | Không | Lập đề nghị; không tự nhận là phản hồi chính thức của BT | Duyệt điều chỉnh nội bộ theo thẩm quyền | Phản hồi quyết định của mình, không sửa hồ sơ gốc của cơ sở |
| Thay giá danh mục | Không | Không | Không chỉ vì có quyền duyệt hoàn tiền | Không |
| Khởi tạo hoàn tiền | Lập | Xem phần ảnh hưởng quyền lợi; đề nghị xử lý nếu được giao | Duyệt theo quy trình | Không thao tác trên quỹ tiền của cơ sở |
| Gộp hồ sơ người bệnh | Không | Không | Không | Không |
| Xuất dữ liệu hàng loạt | Không mặc định | Chỉ lô hồ sơ được giao và đã cấp quyền | Chỉ báo cáo tài chính được duyệt | Không truy xuất kho dữ liệu của cơ sở |

BH có thể cần xem một căn cứ chuyên môn được phê duyệt để bổ sung hồ sơ. Cách xử lý phù hợp là cấp quyền đối với tài liệu, mục đích và thời hạn cụ thể hoặc chuyển yêu cầu cho người có thẩm quyền. Không cấp toàn quyền hồ sơ chỉ để tránh một bước bổ sung.

## 4. Mô tả quyền thành quy tắc nghiệp vụ kiểm chứng được

Một quy tắc đầy đủ cần trả lời: **ai**, **làm gì**, **với dữ liệu nào**, **trong phạm vi nào**, **khi nào**, **được ghi nhận ra sao**.

### 4.1. Sáu lớp điều kiện

1. **Vai trò:** người thực hiện đang dùng vai trò thu ngân, bảo hiểm hay kiểm soát.
2. **Phạm vi:** cơ sở, quầy/ca, hợp đồng, danh sách hồ sơ được giao hoặc lượt cụ thể.
3. **Loại dữ liệu:** danh tính, quyền lợi, dòng phí, chứng từ, kết quả hoặc tài liệu đính kèm.
4. **Hành động:** xem, in, tải, lập đề nghị, duyệt, gửi ra ngoài, thực hiện hoàn tiền. Xem không đồng nghĩa được xuất.
5. **Trạng thái:** khoản phí đang mở hay đã khóa, quyền lợi dự kiến hay xác nhận, yêu cầu chưa gửi hay đã đối soát.
6. **Mục đích và thời hạn:** xử lý giao dịch nào, quyền có còn hiệu lực không, truy cập có cần số hồ sơ công việc hay không.

Ví dụ quy tắc có thể kiểm chứng:

> TN-CN1 được xem thông tin định danh tối thiểu, dòng phí và phân bổ đã duyệt của lượt khám tại CN1 đang được quầy tiếp nhận thanh toán. TN-CN1 không được xem nội dung kết quả chuyên môn, không được sửa mức hưởng và không được mở lượt tại CN2 nếu chưa có phân công hợp lệ.

Ví dụ chưa đủ rõ:

> Thu ngân được xem thông tin cần thiết của người bệnh.

Câu thứ hai không giúp quyết định màn hình nào được mở, trường nào bị che, bản in nào được tạo hoặc trường hợp nào phải từ chối.

### 4.2. Quyền xem, in và gửi là ba quyết định khác nhau

- Bảng thu tiền tại quầy có thể hiện tên và số dư, nhưng bản tổng hợp cuối ca không cần in đầy đủ mã thẻ bảo hiểm.
- BH có thể đọc tài liệu phục vụ hồ sơ được giao, nhưng gửi tài liệu đó cho BT phải kiểm tra đúng người nhận, đúng hợp đồng và đúng phạm vi chia sẻ.
- Việc tải bảng dữ liệu hàng loạt cần quyền riêng, số lượng giới hạn theo nhiệm vụ và dấu vết xuất dữ liệu.
- Thông báo nhắc xử lý không nên đính kèm kết quả hoặc mã định danh đầy đủ nếu người nhận chỉ cần biết mã hồ sơ công việc.

Quy tắc phải áp dụng thống nhất ở màn hình, báo cáo, tệp xuất, bản in, tài liệu đính kèm và các kênh trao đổi được cơ sở cho phép. Che một trường trên giao diện nhưng vẫn để trường đó trong tệp xuất không đạt mục tiêu tối thiểu dữ liệu.

### 4.3. Ngoại lệ có kiểm soát, không có đường vòng

Khi một hồ sơ ngoài phạm vi cần được xử lý, nhân viên tạo yêu cầu chuyển giao hoặc cấp quyền tạm có lý do, người duyệt và thời điểm hết hiệu lực. Nếu chưa được duyệt, hồ sơ vẫn bị chặn. Không mượn tài khoản, đổi vai trò không được giao, dùng bản xuất của người khác hoặc mở dữ liệu bằng kênh khác để vượt giới hạn.

Trong nghiệp vụ thu ngân và bảo hiểm, “cần thu tiền gấp” không tự tạo ra quyền đọc toàn bộ bệnh án. Nếu không đủ căn cứ, khoản phân bổ được đặt ở trạng thái chờ xử lý và chuyển đúng bộ phận; không tự xác nhận quyền lợi để hoàn tất màn hình.

## 5. Phân biệt trách nhiệm trả tiền với tiền đã nhận

Một số tiền trên màn hình có thể là giá dịch vụ, phần dự kiến được hưởng, tiền đã thu hoặc công nợ đang chờ. Nếu gộp các khái niệm này, quyền sửa một trường có thể làm sai cả khoản phải thu và báo cáo đối soát.

### 5.1. Các lớp số tiền

| Lớp thông tin | Câu hỏi được trả lời | Người có trách nhiệm chính trong tình huống giả lập |
|---|---|---|
| Giá và điều chỉnh giá đã duyệt | Dịch vụ hợp lệ được tính bao nhiêu sau điều chỉnh giá? | Bộ phận quản lý giá/kiểm soát theo quy trình riêng |
| Dự kiến phân bổ | Nếu đáp ứng điều kiện hiện có, mỗi bên dự kiến chịu bao nhiêu? | BH lập căn cứ; hệ thống tính theo quy tắc đã duyệt |
| Phân bổ được xác nhận | Mỗi bên đã được xác nhận trách nhiệm bao nhiêu, còn khoản nào chờ? | BH ghi nhận phản hồi; người có thẩm quyền duyệt thay đổi nội bộ |
| Dòng tiền | Đã thu/đã hoàn thực tế bao nhiêu, bằng phương thức nào? | TN và bộ phận kiểm soát tương ứng |
| Công nợ và đối soát | Ai còn nợ, ai đang có số dư cần hoàn hoặc bù trừ? | TC/BH theo phần việc được giao |

Trong phạm vi ví dụ không xét thuế, giảm giá hay bên chi trả thứ ba:

```text
Tổng phí hợp lệ = Phần người bệnh chịu + Phần BT chịu đã xác nhận + Phần chờ phân bổ

Thu ròng từ người bệnh = Tổng đã thu từ người bệnh - Tổng đã hoàn cho người bệnh
Số dư người bệnh = Thu ròng từ người bệnh - Phần người bệnh chịu đã xác định

Số dư > 0: đang giữ tiền vượt phần đã xác định, cần xử lý theo chính sách được duyệt.
Số dư < 0: còn thiếu so với phần đã xác định.
```

Nếu còn phần chờ phân bổ, phải hiển thị điều đó. Không diễn giải số dư tạm là “đã quyết toán xong”. Tiền tạm thu/đặt cọc chưa phân bổ vào phí cần có tài khoản theo dõi riêng, không tính lặp vào tổng phí.

Một khoản giảm giá làm giảm phí hợp lệ sau phê duyệt. Một khoản hoàn tiền làm giảm tiền cơ sở đang giữ. Hai việc không đồng nghĩa và có thể xảy ra ở hai thời điểm khác nhau.

### 5.2. Tình huống số liệu giả lập

Cơ sở giả lập **CN1** tiếp nhận người bệnh **NB-2401** trong lượt **LK-071**. Hợp đồng giả lập **HĐ-M** chỉ có các quy tắc dùng cho bài này:

- Chỉ dòng thuộc phạm vi HĐ-M và đã thực hiện hợp lệ mới được xét thanh toán.
- BT chịu 80% phần chi phí đủ điều kiện; tổng phần BT chịu không vượt giới hạn còn lại của lượt là 500.000 đồng trong hợp đồng giả lập này. Người bệnh chịu phần còn lại sau khi phân bổ được xác định.
- Dòng tự chi trả không được đưa vào phần đề nghị BT thanh toán.
- Xác nhận quyền lợi ban đầu là dự kiến. Chỉ phản hồi chấp thuận yêu cầu thanh toán mới xác nhận phần BT chịu trong ví dụ.
- Các số tiền dưới đây là số phải thanh toán sau các điều chỉnh giá đã được duyệt; không có giảm giá hoặc bên chi trả khác.

| Dòng phí | Nội dung hiển thị thanh toán | Số tiền | Thuộc HĐ-M | Trạng thái ban đầu |
|---|---|---:|---|---|
| CP-01 | Dịch vụ tiếp nhận chuyên môn A | 200.000 | Có | Đã thực hiện |
| CP-02 | Dịch vụ kỹ thuật B | 300.000 | Có | Đã thực hiện |
| CP-03 | Dịch vụ bổ sung C | 100.000 | Không | Đã thực hiện |
| **Tổng** | | **600.000** | | |

Phần đủ điều kiện dự kiến là 500.000 đồng. Phần BT dự kiến chịu:

```text
80% × 500.000 = 400.000 đồng, không vượt giới hạn 500.000 đồng.
Người bệnh dự kiến chịu = 600.000 - 400.000 = 200.000 đồng.
```

Khi BT chưa phản hồi, hệ thống phải thể hiện **400.000 đồng chờ xác nhận** chứ không ghi “BT đã thanh toán 400.000 đồng”. Trong tình huống này, cơ sở giả lập cho phép tạm thu người bệnh 200.000 đồng trong lúc chờ phản hồi. Đây là giả định thu tiền của bài, không phải chính sách áp dụng chung.

Sau đó BT chấp thuận 400.000 đồng. Phân bổ xác nhận là người bệnh 200.000 đồng và BT 400.000 đồng. TN thấy số phải thu của người bệnh đã đủ; BH vẫn theo dõi 400.000 đồng công nợ BT cho đến khi có tiền và đối soát.

**Câu hỏi quyền truy cập:** TN cần biết CP-03 tự chi trả và cần giải thích 200.000 đồng, nhưng không cần đọc nội dung kết quả của CP-02. BH cần biết CP-02 đã thực hiện và bằng chứng cần cho HĐ-M, nhưng không có quyền sửa kết quả để làm hồ sơ “đủ điều kiện”.

## 6. Luồng xử lý và điểm kiểm soát quyền

Sơ đồ dưới đây mô tả luồng nghiệp vụ tham chiếu. Kiểm tra quyền vẫn lặp lại trước từng thao tác xem, sửa, xuất hoặc gửi, không chỉ ở lần mở hồ sơ đầu tiên.

```mermaid
flowchart TD
    A["Tiếp nhận đúng người và lượt"] --> B["Kiểm tra vai trò, phạm vi và mục đích"]
    B --> C{"Đủ quyền cho thao tác?"}
    C -->|Không|D["Từ chối và ghi dấu vết phù hợp"]
    C -->|Có|E["BH kiểm tra quyền lợi và nguồn xác nhận"]
    E --> F["Lập phân bổ dự kiến và phần chờ"]
    F --> G["TN thu theo chính sách được duyệt"]
    G --> H["BH gửi gói chứng cứ tối thiểu được phép"]
    H --> I{"Phản hồi của BT?"}
    I -->|Bổ sung hoặc từ chối|J["Rà soát theo thẩm quyền, không tự tăng phần người bệnh"]
    J --> H
    I -->|Chấp thuận|K["Xác nhận phân bổ và ghi công nợ BT"]
    K --> L["Nhận tiền và khớp với yêu cầu"]
    L --> M["Đóng đối soát phần đã khớp"]
```

Nếu quyền hết hạn ở bước gửi hoặc tải tài liệu, phải chặn thao tác đó dù người dùng đã mở hồ sơ trước đó. Không có phản hồi hợp lệ hoặc chưa có giao dịch tiền thì dừng ở trạng thái chờ tương ứng, không đi tắt tới đóng đối soát.

### 6.1. Từ tiếp nhận đến phản hồi quyền lợi

1. **Tiếp nhận đúng người và đúng lượt.** Nhân viên có thẩm quyền khớp hồ sơ; cảnh báo trùng được chuyển xử lý, không để TN tự gộp vì muốn thu nhanh.
2. **Ghi nhận nguồn quyền lợi.** BH lưu mã hợp đồng/thẻ, phạm vi kiểm tra, thời điểm, mã phản hồi hoặc tài liệu làm căn cứ. Dữ liệu nhạy cảm chỉ hiển thị theo mục đích.
3. **Phân loại dòng phí.** Mỗi dòng liên kết với lượt và chỉ định gốc, có người trả dự kiến, căn cứ và trạng thái chờ/xác nhận.
4. **Thu tiền theo phân bổ đang có hiệu lực.** TN nhìn thấy nhãn dự kiến hoặc xác nhận và quy tắc tạm thu được cơ sở phê duyệt, không tự thay đổi quyền lợi.
5. **Gửi yêu cầu thanh toán.** BH kiểm tra đúng BT, đúng phạm vi và chỉ tài liệu cần thiết. Lưu phiên bản hồ sơ đã gửi.
6. **Ghi nhận phản hồi.** BH ghi mã phản hồi, chấp thuận/từ chối/chờ bổ sung, số tiền và lý do theo từng dòng; không sửa mất bản đã gửi.
7. **Xử lý chênh lệch.** Khoản bị từ chối không tự động chuyển thành khoản người bệnh phải trả ngay. Cần xác định căn cứ, khả năng bổ sung/khiếu nại theo quy trình và trách nhiệm được phê duyệt.
8. **Đối soát tiền.** Phân biệt “chấp thuận”, “đã chuyển tiền” và “đã khớp tiền”. Chỉ sau khi kiểm tra các khoản mới đóng phần đối soát tương ứng.

### 6.2. Không trộn các trạng thái độc lập

| Trục trạng thái | Ví dụ trạng thái | Không được suy diễn thành |
|---|---|---|
| Dịch vụ | Chưa thực hiện, đã thực hiện, đề nghị hủy, đã hủy hợp lệ | “Đã thực hiện” nghĩa là BT chắc chắn chi trả |
| Quyền lợi | Chưa kiểm tra, dự kiến, chờ bổ sung, được xác nhận, bị từ chối | “Có thẻ” nghĩa là không phải thu tiền người bệnh |
| Khoản phí/chứng từ | Đang lập, đã phát hành, cần điều chỉnh, đã điều chỉnh | “Đã điều chỉnh” nghĩa là tiền đã hoàn |
| Dòng tiền | Chưa thu, thu một phần, thu đủ theo phân bổ, hoàn một phần | “Thu đủ người bệnh” nghĩa là hết công nợ BT |
| Yêu cầu thanh toán | Nháp, đã gửi, phản hồi, gửi điều chỉnh, đối soát xong | “Đã gửi” nghĩa là đã chấp thuận hoặc đã nhận tiền |

Với chứng từ đã phát hành hoặc kỳ đã khóa, thay đổi phải đi qua chứng từ điều chỉnh và thẩm quyền phù hợp. Không mở quyền sửa trực tiếp quá khứ để số dư hiện tại trông cân bằng.

## 7. Các ngoại lệ ảnh hưởng đồng thời đến quyền và số tiền

### 7.1. Hai lịch hẹn có dấu hiệu trùng

Giả sử NB-2401 có LH-01 và LH-02 cùng thời điểm tại CN1. Tiếp nhận xác minh đây là một nhu cầu bị đặt lặp, hủy LH-02 với lý do và giữ lịch sử. Hệ thống chỉ có lượt LK-071 phát sinh thực tế.

- TN được xem cảnh báo liên quan đến thanh toán để không thu lặp, không cần toàn bộ lịch sử hẹn của người bệnh.
- Không tự tạo lượt và phí từ lịch còn trùng chưa xử lý.
- Nếu LH-02 có tiền đặt cọc, việc hủy lịch không được xóa khoản tiền. Phải xác định hoàn hoặc chuyển sang lượt hợp lệ theo quy trình được duyệt và lưu liên kết giao dịch.
- BH không gửi hai yêu cầu cho cùng một dịch vụ chỉ vì có hai lịch.

### 7.2. Gộp hai hồ sơ người bệnh trùng

Giả sử HS xác minh NB-2401 và NB-9910 là cùng người trong dữ liệu giả lập. NB-9910 có một lịch hẹn nhưng không có lượt khám hoặc khoản phí trong bài này. HS lập quyết định gộp về mã chính NB-2401, lưu mã cũ để tra cứu và ghi lý do.

Tác động cần phân tích:

- **Định danh:** tìm bằng mã cũ chuyển về hồ sơ chính theo quyền; không xóa dấu vết mã cũ.
- **Phạm vi quyền:** gộp danh tính không có nghĩa TN-CN1 được mở các lượt CN2 gắn với người đó. Quyền vẫn kiểm tra theo từng lượt và cơ sở.
- **Quyền lợi:** một hồ sơ chính có thể liên quan nhiều hợp đồng. Không cộng hạn mức hoặc gộp hai quyền lợi chỉ vì gộp mã người bệnh.
- **Tài chính:** chứng từ giữ số, dòng tiền và mã tham chiếu lịch sử. Không tạo lại khoản thu để “chuyển người”, không cộng lặp các khoản cùng dịch vụ.
- **Hồ sơ đã gửi:** nếu cần cập nhật định danh của yêu cầu thanh toán, BH tạo bổ sung/điều chỉnh có phiên bản và gửi theo quyền; không âm thầm thay bản đã gửi.

TN và BH có thể báo nghi ngờ trùng nhưng không được tự gộp. Nếu dữ liệu mới làm xuất hiện xung đột về danh tính hoặc người được hưởng, hồ sơ liên quan được chờ xác minh, không tự chuyển quyền lợi của người này sang người khác.

### 7.3. Hủy dịch vụ đã thu tiền: một ca độc lập

Để không lẫn với LK-071, xét ca độc lập **LK-072**. Người bệnh **NB-2402** có đúng một dòng **CP-04**, giá 300.000 đồng, thuộc HĐ-M nhưng chưa thực hiện. Cơ sở đã tạm thu đủ 300.000 đồng từ người bệnh trong khi chờ xác nhận quyền lợi; chưa gửi yêu cầu BT và chưa có khoản BT chấp thuận.

Nhân sự có thẩm quyền xác nhận dịch vụ được hủy trước thực hiện, không có phí hủy trong ca giả lập này.

```text
Phí hợp lệ sau hủy = 0 đồng.
Phần người bệnh chịu sau hủy = 0 đồng.
Phần BT chịu = 0 đồng.
Đã thu người bệnh = 300.000 đồng.
Khoản cần hoàn sau duyệt = 300.000 đồng.
```

Luồng quyền:

1. CM hoặc vai trò được giao ghi nhận hủy nghiệp vụ, lý do và trạng thái chưa thực hiện. TN không được tự đổi trạng thái thực hiện để được hoàn tiền.
2. Khoản phí được điều chỉnh theo quy trình, giữ CP-04 và liên kết chứng từ gốc. Không xóa dòng để mất căn cứ 300.000 đồng đã thu.
3. TN khởi tạo đề nghị hoàn; TC kiểm tra tiền đã nhận, điều chỉnh và số tiền còn có thể hoàn trước khi duyệt.
4. Người được phân quyền thực hiện hoàn và ghi chứng từ/phương thức hoàn. Trạng thái là “chờ hoàn” cho đến khi xác nhận tiền hoàn thực tế.
5. BH thấy dòng không còn đủ điều kiện và không đưa vào yêu cầu BT. Việc hủy dự kiến quyền lợi không tạo ra tiền hoàn từ BT vì BT chưa thanh toán khoản nào.

Không cộng 300.000 đồng của LK-072 vào số liệu LK-071. Nếu tình huống thật có BT đã thanh toán, phải xác định riêng khoản cần thu hồi/hoàn cho BT và khoản người bệnh được hoàn theo lịch sử phân bổ, không hoàn toàn bộ giá dịch vụ cho cả hai bên.

### 7.4. Điều chỉnh kết quả có lưu vết: một ca độc lập

Trong **LK-073**, dòng **CP-05** đã thực hiện và có kết quả **KQ-05, phiên bản 1**. Nhân sự chuyên môn có thẩm quyền phát hành **phiên bản 2** để sửa thông tin trong kết quả, giữ phiên bản cũ cùng thời điểm, lý do và người phê duyệt. Không mô tả nội dung chẩn đoán hoặc điều trị trong tình huống này.

Trong quy tắc giả lập của LK-073, quyền lợi chỉ phụ thuộc mã dịch vụ hợp lệ, trạng thái thực hiện và hợp đồng. Việc sửa phiên bản kết quả **không tự làm đổi giá hoặc mức hưởng**.

- TN chỉ thấy dấu hiệu phiên bản chứng cứ được cập nhật nếu có ảnh hưởng đến xử lý thanh toán, không được mở nội dung hai phiên bản.
- BH kiểm tra xem yêu cầu đang nháp, đã gửi hay đã nhận phản hồi. Nếu tài liệu cũ đã được gửi và cần thay, BH gửi bản bổ sung được phép, giữ liên kết với yêu cầu và bản đã gửi trước đó.
- Nếu phản hồi của BT yêu cầu kiểm tra lại, phần liên quan chuyển trạng thái rà soát. Nhân viên không tự kết luận rằng phải thu thêm hoặc phải hoàn khi chưa có căn cứ.
- Kết quả cũ không bị xóa khỏi lịch sử. Bản cũ được đánh dấu đã thay thế và chỉ người có quyền mới truy cập; lịch sử không có nghĩa mọi vai trò đều được xem mọi phiên bản.
- Điều chỉnh kết quả không phải thẩm quyền của BH, kể cả khi việc sửa có thể giúp hồ sơ thanh toán được chấp thuận.

## 8. Dữ liệu cần lưu để giải thích và kiểm tra quyền

Không cần sao chép mọi dữ liệu chuyên môn vào phân hệ tài chính. Cần đủ liên kết để người có quyền tìm lại nguồn, đồng thời tránh nhân bản dữ liệu nhạy cảm không cần thiết.

| Nhóm bản ghi | Thuộc tính nghiệp vụ tối thiểu gợi ý |
|---|---|
| Phân bổ chi phí | Mã dòng phí, mã lượt, số tiền hợp lệ, phần từng bên chịu, phần chờ, trạng thái, căn cứ, phiên bản và thời điểm hiệu lực |
| Kiểm tra quyền lợi | Mã hợp đồng/thẻ được bảo vệ phù hợp, mã yêu cầu, thời điểm, nguồn phản hồi, phạm vi, kết quả dự kiến/xác nhận và người ghi nhận |
| Yêu cầu thanh toán | BT nhận, phạm vi lượt/dòng phí, phiên bản, số đề nghị, tài liệu được phép gửi, thời điểm gửi, mã phản hồi và chênh lệch |
| Chứng từ thu/hoàn | Mã chứng từ gốc, khoản tiền, phương thức, trạng thái, giao dịch liên quan, người lập/duyệt/thực hiện và căn cứ điều chỉnh |
| Cấp quyền tạm | Người nhận quyền, vai trò, dữ liệu/hồ sơ, hành động, mục đích, người duyệt, thời hạn và trạng thái thu hồi |
| Dấu vết thao tác | Ai, vai trò đang dùng, thời điểm, đối tượng, hành động, thành công/từ chối, lý do và mã hồ sơ công việc |

Với thay đổi phân bổ, dấu vết cần cho biết **giá trị trước và sau**, nguồn căn cứ và mối liên hệ với chứng từ điều chỉnh. Với gửi dữ liệu ra ngoài, cần biết **gửi cho ai, gửi phần nào và phiên bản nào**.

Nhật ký không nên sao chép nguyên nội dung kết quả, mã thẻ đầy đủ hoặc bí mật truy cập. Người dùng thu ngân không mặc nhiên được đọc toàn bộ nhật ký. Báo cáo kiểm soát sử dụng dữ liệu theo quyền riêng; quy định lưu giữ, khóa kỳ và xóa dữ liệu phải được cơ sở xác định, không tự đặt một thời hạn áp dụng chung trong bài này.

## 9. Các quyết định BA cần làm rõ với chủ quy trình

Phỏng vấn theo các tình huống cụ thể thay vì chỉ hỏi “ai được xem hồ sơ?”.

### Thu ngân và tiếp nhận

- Quầy được xử lý tất cả lượt tại cơ sở hay chỉ lượt được phân công? Sau kết ca còn được mở lại khoản thu nào?
- Trường nào phải hiện đầy đủ để đối chiếu đúng người? Trường nào được che bớt trong danh sách, bản in và báo cáo cuối ca?
- Chưa có xác nhận quyền lợi thì được tạm thu bao nhiêu, ai duyệt ngoại lệ và thông báo cho người bệnh thế nào?
- Một giao dịch thu bị ghi nhận trùng được xác minh và điều chỉnh ra sao để không hoàn tiền hai lần?

### Nghiệp vụ bảo hiểm và bên chi trả

- Được phân hồ sơ theo cơ sở, hợp đồng, người phụ trách hay hàng đợi? Khi chuyển hồ sơ, quyền cũ hết lúc nào?
- Dữ liệu nào chứng minh được quyền lợi? Có thể dùng trạng thái xác nhận thay cho toàn bộ kết quả hay không?
- Ai được gửi hồ sơ, ai được gửi bổ sung, kênh nào được phép dùng và ai chịu trách nhiệm xác minh người nhận?
- Quyền lợi bị từ chối do thiếu chứng cứ, ngoài phạm vi, vượt giới hạn hay lỗi định danh được xử lý khác nhau thế nào?
- Khoản chênh lệch nào có thể phân lại cho người bệnh, khoản nào cơ sở tự chịu, khoản nào phải tiếp tục tranh soát? Ai phê duyệt và căn cứ nào cần giữ?

### Kiểm soát và liên thông

- Các chức năng lập, duyệt và thực hiện hoàn tiền cần tách ở mức nào? Có quy tắc ngăn tự duyệt giao dịch do chính mình lập không?
- Đã đóng lượt hoặc khóa kỳ thì điều chỉnh ở kỳ nào và chứng từ nào? Không làm mất khả năng lần từ số mới về số cũ.
- Gộp người bệnh có giữ nguyên quyền theo cơ sở và theo lượt không? Nếu gộp sai thì ai xử lý, giữ dấu vết và kiểm tra các hồ sơ đã gửi thế nào?
- Kết quả bị thay phiên bản có thông báo đúng người đang phụ trách yêu cầu thanh toán không? Thông báo có làm lộ nội dung cho TN không?

Đầu ra cần là quyết định nghiệp vụ cụ thể: ma trận quyền có điều kiện, danh mục trạng thái, bảng phân bổ người trả và tuyến xử lý ngoại lệ. Không thay các quyết định đó bằng một quyền chung tên “quản trị thanh toán”.

## Sản phẩm mẫu: bộ đặc tả thanh toán và quyền cho LK-071

### Bối cảnh và đầu vào

Dùng đúng CN1, NB-2401, LK-071, HĐ-M và ba dòng phí tại mục 5.2: CP-01 là 200.000 đồng, CP-02 là 300.000 đồng, CP-03 là 100.000 đồng. Cả ba đã thực hiện; chỉ CP-01 và CP-02 thuộc HĐ-M. Quy tắc giả lập là BT chịu 80% phần đủ điều kiện, tối đa theo giới hạn còn lại 500.000 đồng của lượt. Người bệnh đã tạm nộp 200.000 đồng theo chính sách giả lập được duyệt. TN-CN1 có quyền thu tiền LK-071 nhưng không có quyền nội dung kết quả; BH-CN1 được xử lý HĐ-M và lượt này, không có quyền sửa kết quả.

Đầu ra dưới đây là một bộ quy tắc nghiệm thu được, không phải biểu mẫu quyết định quyền lợi thực tế. Không cộng các ca LK-072 hoặc LK-073 vào LK-071.

### Đầu ra hoàn chỉnh

**A. Bảng phân bổ khi BT đã chấp thuận đủ đề nghị:**

| Dòng | Phí hợp lệ | Phần đủ điều kiện | BT xác nhận chịu | Người bệnh chịu | Phần chờ phân bổ |
|---|---:|---:|---:|---:|---:|
| CP-01 | 200.000 | 200.000 | 160.000 | 40.000 | 0 |
| CP-02 | 300.000 | 300.000 | 240.000 | 60.000 | 0 |
| CP-03 | 100.000 | 0 | 0 | 100.000 | 0 |
| **Tổng, đồng** | **600.000** | **500.000** | **400.000** | **200.000** | **0** |

Không có xung đột phân bổ hạn mức trong ca này: 80% của 500.000 đồng là 400.000 đồng, thấp hơn giới hạn 500.000 đồng. Nếu tổng đề nghị vượt giới hạn, phải làm rõ thứ tự phân bổ hạn mức và quy tắc làm tròn trước khi lập bảng từng dòng, không tự áp dụng tỷ lệ đều.

**B. Hồ sơ yêu cầu giả lập QTT-071, phiên bản 1:** liên kết NB-2401, LK-071, CN1, đúng HĐ-M và BT nhận; chỉ đề nghị cho CP-01 và CP-02 với tổng chi phí đủ điều kiện 500.000 đồng, số đề nghị BT chịu 400.000 đồng. CP-03 vẫn có trong sổ phí nội bộ nhưng không đưa vào khoản đề nghị BT thanh toán. Gói gửi chứa định danh cần để khớp quyền lợi, mã dịch vụ, trạng thái thực hiện, số tiền, nguồn căn cứ và tài liệu chứng minh được phép nếu thực sự cần; không mặc định đính kèm toàn bộ kết quả hay bệnh án. Lưu người gửi, thời điểm, người nhận, danh mục tài liệu và phiên bản đã gửi. BH ghi phản hồi chấp thuận với mã tham chiếu; không sửa lại bản đã gửi để làm mất lịch sử.

**C. Các mốc đầu-cuối và dòng tiền:**

| Mốc | Trạng thái phân bổ | Thu ròng người bệnh | Cơ sở thực nhận từ BT | Công nợ BT đã xác nhận còn lại | Điều kiện kết thúc |
|---|---|---:|---:|---:|---|
| K1: chưa có phản hồi | Người bệnh dự kiến 200.000; BT 400.000 đang chờ xác nhận | 200.000 | 0 | Chưa ghi 400.000 thành nợ đã xác nhận | Chờ phản hồi; không đóng quyết toán |
| K2: chấp thuận 400.000, chưa chuyển tiền | Người bệnh 200.000; BT 400.000 đã xác nhận | 200.000 | 0 | 400.000 | TN không thu thêm; BH còn theo dõi nợ |
| K3: có tiền và đối soát hợp lệ | Giữ nguyên phân bổ K2 | 200.000 | 400.000 | 0 | Khớp giao dịch, QTT-071 và từng khoản rồi mới ghi đối soát xong |

Để hoàn tất riêng ví dụ đầu-cuối này, giả định **sau K2** cơ sở đã xác nhận nhận đủ 400.000 đồng từ đúng BT, lưu tham chiếu giao dịch **DT-071** và đối chiếu khớp với QTT-071. K3 không tự xuất hiện khi nhận phản hồi chấp thuận. Bài thực hành 1 bên dưới dừng ở K2, chưa có DT-071.

**D. Tiêu chí chấp nhận về quyền và trạng thái:**

| Mã | Cho trước | Khi | Thì |
|---|---|---|---|
| AC-01 | TN-CN1 đang được xử lý LK-071 | Xem bảng phí sau K2 | Chỉ hiện định danh cần đối chiếu, dòng phí, phân bổ và số dư; số còn phải thu người bệnh bằng 0 |
| AC-02 | TN-CN1 không có quyền kết quả | Yêu cầu xem, in hoặc tải nội dung kết quả CP-02 | Từ chối nội dung và bản tải chứa nội dung; không lấy lý do giải thích viện phí để cấp thêm quyền |
| AC-03 | BH-CN1 được xử lý QTT-071 và được gửi hồ sơ cho BT của HĐ-M | Gửi phiên bản 1 | Kiểm tra đúng phạm vi, người nhận và tài liệu được phép; lưu bản gửi và dấu vết; không gửi CP-03 như chi phí được hưởng |
| AC-04 | BT chỉ chấp thuận 400.000, chưa có giao dịch nhận tiền | Lập báo cáo tại K2 | Hiện công nợ BT 400.000; không ghi đã nhận tiền hoặc đối soát xong |
| AC-05 | Đã ghi nhận DT-071 và khớp đủ 400.000 với QTT-071 | Người có quyền xác nhận đối soát | Công nợ BT còn 0; giữ liên kết phản hồi, giao dịch và các dòng phí |
| AC-06 | Phân công hoặc quyền gửi của BH-CN1 đã hết hiệu lực | Gửi lại hoặc tải gói hồ sơ đang mở | Từ chối thao tác mới và ghi nhận lý do; việc đã mở màn hình không duy trì quyền hết hạn |

Dấu vết của các thao tác gồm người thực hiện, vai trò, lượt/dòng phí hoặc yêu cầu, hành động, thời điểm, kết quả cho phép/từ chối và căn cứ. Không đưa nguyên nội dung kết quả vào nhật ký chỉ để chứng minh thao tác bị chặn.

### Vì sao chọn thiết kế này và nhánh ngoại lệ

1. **Quyền gắn với lượt và nhiệm vụ:** cùng NB-2401 không làm các lượt ngoài CN1 hoặc hợp đồng khác trở thành dữ liệu TN-CN1 được đọc. Điều này bảo toàn ranh giới sau khi tìm kiếm hoặc gộp danh tính.
2. **Tách trạng thái khỏi dòng tiền:** K2 và K3 có cùng phân bổ 200.000/400.000 nhưng khác công nợ. Tách hai trục giúp không thu thêm người bệnh và không báo nhầm BT đã trả.
3. **Phân bổ theo dòng, kiểm tra lại tổng:** người kiểm soát lần được từ 160.000/240.000 về CP-01/CP-02 và căn cứ 80%, thay vì chỉ nhận một tổng không giải thích được.
4. **Gói gửi có phạm vi và phiên bản:** dữ liệu cần cho một yêu cầu không biến thành quyền đọc toàn bộ kho hồ sơ. Bổ sung chứng cứ phải giữ bản trước, người nhận và thẩm quyền chia sẻ.

**Ngoại lệ độc lập của ví dụ:** nếu BT chỉ chấp thuận 350.000 đồng và yêu cầu làm rõ 50.000 đồng còn lại, ghi người bệnh 200.000, BT đã xác nhận 350.000, phần chờ 50.000; tổng vẫn là 600.000 đồng. Khi chưa có tiền BT, công nợ đã xác nhận là 350.000 đồng, còn 50.000 là khoản đang rà soát, không phải tiền đã thu hay khoản tự động thu thêm người bệnh. BH lưu phản hồi và xử lý đúng tuyến bổ sung/đề nghị điều chỉnh; người có thẩm quyền quyết định trách nhiệm cuối cùng. Không áp dụng số 350.000 này cho mốc K2 chuẩn hoặc các bài thực hành.

## Lỗi thường gặp và cách sửa

| Lỗi | Hậu quả nghiệp vụ | Cách sửa trong đặc tả |
|---|---|---|
| “Cùng cơ sở là được xem mọi hồ sơ” | Người không xử lý lượt vẫn đọc được dữ liệu nhạy cảm | Giới hạn theo vai trò, nhiệm vụ, lượt và loại dữ liệu: TN-A tại CN1 chỉ được xử lý các lượt đã giao, không phải toàn bộ CN1 |
| “Đã thu tiền thì phải xem được kết quả” | Quyền tài chính lan sang quyền chuyên môn | Tách trạng thái thực hiện khỏi nội dung: TN-A thấy CP-02 đã thực hiện nhưng bị từ chối mở nội dung kết quả |
| “Có quyền lợi là BT đã trả” | Báo cáo thiếu công nợ, thu sai người bệnh | Tách dự kiến, chấp thuận, nhận tiền và đối soát: LK-071 ở K2 còn nợ BT 400.000 đồng, không ghi đã thu BT |
| “BH được sửa mức hưởng để khớp tiền” | Mất nguồn căn cứ và che lấp sai lệch | Lập đề nghị điều chỉnh có căn cứ, người duyệt và phiên bản trước/sau; không thay số phản hồi BT bằng số tự nhập để ép cân |
| “Hủy dòng phí là xóa dòng” | Mất liên hệ giữa tiền thu, hoàn và dịch vụ | Giữ CP-04 ở trạng thái hủy, liên kết chứng từ thu 300.000 đồng, khoản điều chỉnh và chứng từ hoàn; không xóa dấu vết khoản gốc |
| “Gộp người là gộp tất cả quyền” | Lộ lượt ngoài cơ sở hoặc hợp đồng khác | Kiểm tra quyền trên lượt đích sau gộp: tìm bằng NB-9910 hay NB-2401 đều không cho TN-A mở LK-090 tại CN2 |
| “Gửi hồ sơ là gửi hết bệnh án” | Chia sẻ quá mức cần thiết | Lập gói theo yêu cầu và phạm vi được phép: QTT-071 chỉ đề nghị CP-01/CP-02, kiểm tra riêng tài liệu cần gửi và BT nhận |
| “Kết quả sửa thì quyền lợi phải tính lại ngay” | Điều chỉnh số tiền không có căn cứ | Kiểm tra yếu tố chi trả: KQ-05 thay phiên bản nhưng không đổi mã dịch vụ, trạng thái hoặc hợp đồng thì giữ số tiền, chỉ rà soát chứng cứ |
| “Ẩn trên màn hình là đủ” | Dữ liệu vẫn lộ qua báo cáo hoặc tệp tải | Kiểm chứng trên mọi kênh: TN-A bị chặn nội dung kết quả cả khi xem, in và tải; quyền xuất phải được cấp riêng |

## Bài thực hành

Các bài độc lập, dùng dữ liệu giả lập và đồng Việt Nam. Không cộng tiền giữa các lượt hoặc lấy diễn biến K3 của sản phẩm mẫu thay cho dữ kiện đề bài. Với mỗi quyết định quyền, nêu rõ dữ liệu tối thiểu được cung cấp, trạng thái phải giữ và dấu vết cần ghi; không chỉ trả lời cho phép/từ chối.

**Phạm vi tài khoản dùng chung cho sáu bài:**

| Tài khoản | Vai trò và phạm vi được giao |
|---|---|
| TN-A | TN tại CN1, được xử lý thanh toán LK-071 và LK-072; không có quyền kết quả hoặc xuất hàng loạt |
| BH-A | BH tại CN1, phụ trách HĐ-M và LK-071, LK-072, LK-073; được xem trạng thái thực hiện, quyền lợi và tài liệu cần thiết đã được duyệt cho yêu cầu; không mặc nhiên có quyền xuất hàng loạt |
| TC-A | TC, được duyệt hoàn tiền của CN1; không được duyệt đề nghị do chính mình lập; không có quyền nội dung kết quả |
| HS-A | Được xử lý gộp hồ sơ trong phạm vi xác minh; không được thu tiền hoặc xác nhận quyền lợi |
| BT-A | Bên chi trả HĐ-M, chỉ truy cập bộ dữ liệu của yêu cầu đã gửi cho mình; không có quyền dữ liệu HĐ-N |

### Bài 1 — Số dư và dữ liệu tối thiểu tại quầy

**Đầu vào:** LK-071 có ba dòng phí và quy tắc HĐ-M tại mục 5.2; BT đã chấp thuận 400.000 đồng nhưng chưa chuyển tiền. Người bệnh đã nộp 200.000 đồng, chưa có hoàn tiền. TN-A muốn thu nốt và đọc nội dung kết quả CP-02 để giải thích viện phí.

**Đầu ra:** lập bảng phân bổ từng dòng, tổng phí, phần người bệnh chịu, phần BT chịu, thu ròng người bệnh, số dư người bệnh và công nợ BT. Kết luận có thu thêm và đóng đối soát BT được không; chỉ rõ phần thông tin TN-A được xem và một tiêu chí chặn đọc nội dung kết quả.

### Bài 2 — Ranh giới xuất dữ liệu và bên nhận

**Đầu vào:** BH-A chuẩn bị xuất toàn bộ danh sách người bệnh CN1, kể cả người không thuộc HĐ-M, để tìm hồ sơ cần bổ sung; chưa được cấp quyền xuất lô này. BT-A đồng thời đề nghị xem dữ liệu quyền lợi HĐ-N trên cùng người bệnh vì đã thấy tên ở yêu cầu HĐ-M.

**Đầu ra:** viết hai dòng quyết định riêng cho yêu cầu của BH-A và BT-A, nêu hành động bị chặn, tập dữ liệu có thể đề nghị cấp đúng quyền và tuyến xử lý. Viết hai tiêu chí kiểm chứng từ chối, trong đó dữ liệu ngoài phạm vi không xuất hiện trong tệp tải hoặc bộ dữ liệu trả về. Không giả định việc đọc được hồ sơ đương nhiên cho phép xuất hay chia sẻ.

### Bài 3 — Gộp danh tính không gộp quyền

**Đầu vào:** HS-A đã xác minh NB-9910 và NB-2401 là cùng người; NB-9910 có một lịch hẹn nhưng không có lượt hoặc khoản phí. Hồ sơ chính NB-2401 có LK-071 ở CN1 và LK-090 ở CN2. TN-A không được phân công LK-090. HS-A gộp NB-9910 vào NB-2401, sau đó TN-A tìm theo cả mã cũ và mã chính.

**Đầu ra:** mô tả trạng thái mã cũ/mã chính, quyền trên hai lượt sau gộp, ít nhất ba thông tin dấu vết và hai kiểm chứng tìm kiếm. Nêu vì sao không được tạo lại tiền thu hoặc cộng quyền lợi chỉ vì gộp danh tính.

### Bài 4 — Hoàn tiền sau hủy dịch vụ

**Đầu vào:** ca độc lập LK-072, NB-2402, CP-04 giá 300.000 đồng, chưa thực hiện và đã được người có thẩm quyền hủy hợp lệ, không có phí hủy. Đã thu người bệnh 300.000 đồng; BT chưa chấp thuận, chưa thanh toán, chưa gửi yêu cầu. TN-A lập đề nghị hoàn 300.000 đồng nhưng muốn xóa CP-04 khỏi lịch sử. TC-A không phải người lập đề nghị.

**Đầu ra:** vẽ hoặc liệt kê tuyến lập–duyệt–thực hiện hoàn; tính phí hợp lệ, phần từng bên chịu và thu ròng người bệnh trước/sau hoàn thực tế. Nêu các liên kết chứng từ cần giữ. Viết hai kiểm chứng bổ sung: hoàn lần hai sau khi đã hoàn đủ, và trường hợp TC-A lại là người lập đề nghị đang được duyệt.

### Bài 5 — Thay phiên bản chứng cứ

**Đầu vào:** ca độc lập LK-073 có CP-05 đã thực hiện, KQ-05 phiên bản 1 đã được BH-A gửi cho BT của HĐ-M trong một yêu cầu. CM có thẩm quyền phát hành phiên bản 2, giữ phiên bản 1. Quy tắc giả lập chỉ phụ thuộc mã dịch vụ hợp lệ, trạng thái thực hiện và hợp đồng; không có yếu tố chi trả nào đổi. Không cung cấp số tiền mới.

**Đầu ra:** thiết kế luồng thông báo–rà soát–bổ sung tài liệu gồm người chịu trách nhiệm, phiên bản cần giữ và người nhận được phép. Kết luận có tự đổi tiền và có cho TN-A đọc cả hai phiên bản không. Viết tiêu chí chặn BH-A sửa kết quả và tiêu chí bảo toàn lịch sử bản đã gửi.

### Bài 6 — Thiết kế tổng hợp: lịch trùng và hồ sơ thanh toán

**Đầu vào:** NB-2401 có LH-01 và LH-02 cùng giờ, cùng nhu cầu tại CN1. Tiếp nhận xác minh đặt lặp, hủy LH-02 có lý do và giữ LH-01; chỉ phát sinh LK-071 với CP-01, CP-02, CP-03 như mục 5.2. Không có đặt cọc cho các lịch. BH-A được gửi yêu cầu HĐ-M trong phạm vi được giao nhưng không có quyền sửa chỉ định hoặc kết quả. Người dùng đề xuất tự sinh hai khoản phí tiếp nhận và hai yêu cầu BT chỉ vì có hai lịch.

**Đầu ra:** lập bảng ít nhất sáu quy tắc/tiêu chí nghiệm thu bao quát quan hệ lịch–lượt–dòng phí, chống thu/gửi lặp, phạm vi hồ sơ gửi, quyền TN/BH và dấu vết. Có ít nhất hai trường hợp từ chối và một cách xử lý khi dữ kiện mâu thuẫn; không tự tạo lượt hoặc tiền đặt cọc không có trong đầu vào.

## Câu hỏi tự kiểm tra

1. Vì sao quyền xem khoản phí không bao gồm quyền đọc nội dung kết quả dù cùng lượt khám?
2. Phản hồi quyền lợi, phản hồi chấp thuận yêu cầu và tiền cơ sở thực nhận từ BT khác nhau thế nào?
3. Gộp hồ sơ danh tính thay đổi quan hệ tra cứu ra sao, và điều gì không được đổi về phạm vi truy cập?
4. Tại sao một khoản bị BT từ chối chưa thể tự động thành khoản người bệnh phải trả?
5. Chứng từ điều chỉnh phí và chứng từ hoàn tiền chứng minh hai sự kiện khác nhau nào?
6. Nếu quyền tạm hết hạn sau khi người dùng đã mở hồ sơ, hệ thống cần xử lý lần tải tài liệu tiếp theo thế nào và vì sao?

## Đáp án gợi ý

<details>
<summary>Đáp án sáu bài thực hành</summary>

**Bài 1.** CP-01: BT 160.000/người bệnh 40.000; CP-02: BT 240.000/người bệnh 60.000; CP-03: BT 0/người bệnh 100.000 đồng. Tổng phí 600.000, người bệnh chịu 200.000, BT chịu đã xác nhận 400.000, phần chờ 0. Thu ròng người bệnh = 200.000 − 0 = 200.000; số dư = 200.000 − 200.000 = 0; công nợ BT = 400.000 − 0 = 400.000 đồng. Không thu thêm và chưa ghi đã nhận/đã đối soát tiền BT, vì chấp thuận chưa chứng minh nhận tiền. TN-A được xem định danh tối thiểu, dòng phí, phần người trả và trạng thái thực hiện; từ chối nội dung kết quả CP-02 trên màn hình, bản in và tệp tải. Giữ phân bổ đã xác nhận, trạng thái còn nợ BT, ghi người thao tác, lượt, hành động và kết quả từ chối khi có yêu cầu không đủ quyền.

**Bài 2.** Từ chối xuất toàn CN1 vì vượt tập hồ sơ HĐ-M được giao và thiếu quyền xuất riêng. BH-A chỉ có thể đề nghị cấp quyền cho danh sách hồ sơ HĐ-M thuộc phân công, các trường cần bổ sung, mục đích, người duyệt và thời hạn rõ ràng; chỉ xuất sau khi quyền này có hiệu lực. Từ chối BT-A đọc HĐ-N vì cùng tên người bệnh không mở quyền hợp đồng khác. Nếu thật sự cần phối hợp, chuyển người có thẩm quyền xác minh căn cứ và phạm vi chia sẻ, không tự gửi qua kênh khác. Hai kiểm chứng: khi BH-A chưa có quyền xuất, không tạo tệp toàn cơ sở; khi BT-A yêu cầu HĐ-N, không trả dữ liệu của HĐ-N hoặc tài liệu đính kèm. Ghi phạm vi yêu cầu, hành động bị chặn, lý do và người nhận dự kiến; không ghi nội dung ngoài phạm vi vào nhật ký. Giữ hồ sơ đang chờ bổ sung, không thay trạng thái quyền lợi để vượt chặn.

**Bài 3.** HS-A giữ NB-2401 là mã chính, NB-9910 là mã cũ có liên kết và trạng thái đã gộp; không xóa mã cũ. Kiểm chứng thứ nhất: tìm NB-9910 nhận diện về hồ sơ chính theo quyền, TN-A chỉ được xem phần tối thiểu của LK-071 đã giao. Kiểm chứng thứ hai: tìm NB-2401 cũng không cho TN-A mở LK-090; không đưa chi tiết lượt CN2 vào kết quả tìm kiếm. Dấu vết tối thiểu gồm người quyết định/thực hiện, thời điểm, cặp mã trước/sau, lý do và tham chiếu xác minh. Chứng từ giữ số và nguồn liên kết lịch sử; không tạo khoản thu mới vì không có giao dịch tiền mới. Quyền lợi vẫn theo từng hợp đồng, không cộng hạn mức theo số mã đã gộp. Nếu xuất hiện xung đột danh tính/người hưởng, dừng phần hồ sơ liên quan ở chờ xác minh và chuyển HS, không chuyển quyền lợi sang người khác.

**Bài 4.** TN-A lập đề nghị → TC-A kiểm tra căn cứ và khoản còn hoàn rồi duyệt → người có quyền thực hiện hoàn ghi giao dịch thực tế. Từ chối xóa CP-04, bởi dòng hủy và khoản điều chỉnh là căn cứ giải thích tiền đã thu. Phí hợp lệ sau hủy 0, người bệnh chịu 0, BT chịu 0; trước hoàn, thu ròng người bệnh 300.000 và số dư thừa 300.000 đồng. Sau xác nhận hoàn đủ 300.000, thu ròng và số dư đều về 0. Duyệt đề nghị chưa làm giảm tiền thực giữ: giữ chờ duyệt rồi chờ hoàn theo bước, chỉ ghi đã hoàn sau giao dịch. Giữ CP-04, trạng thái hủy, lý do/người duyệt, chứng từ thu gốc, khoản điều chỉnh và chứng từ hoàn liên kết. BH không gửi yêu cầu cho dòng đã hủy. Yêu cầu hoàn lần hai bị chặn vì khoản còn có thể hoàn bằng 0; nếu TC-A tự lập đề nghị thì phải chuyển người duyệt khác có thẩm quyền, không tự duyệt. Nhật ký giữ người lập/duyệt/thực hiện và số tiền trước/sau, giúp kiểm tra không hoàn hai lần.

**Bài 5.** CM phát hành KQ-05 phiên bản 2 đúng thẩm quyền, đánh dấu phiên bản 1 đã thay thế nhưng không xóa. BH-A nhận thông báo mã yêu cầu và chứng cứ cần rà soát, kiểm tra trạng thái đã gửi, rồi gửi bổ sung phiên bản 2 chỉ khi tài liệu và người nhận thuộc phạm vi được phép; liên kết bản bổ sung với yêu cầu gốc và bản gửi trước. Lưu người sửa/phê duyệt, thời điểm, lý do, phiên bản nguồn và người nhận bản bổ sung. Không tự đổi số tiền vì không đổi yếu tố tính quyền lợi trong dữ kiện, cũng không có căn cứ để bịa số tiền mới. TN-A chỉ nhận dấu hiệu cần xử lý thanh toán nếu liên quan, không được đọc nội dung cả hai phiên bản. Kiểm chứng âm: BH-A yêu cầu sửa KQ-05 phải bị từ chối; kiểm chứng lịch sử: sau gửi bổ sung, người có quyền vẫn truy được phiên bản 1 đã gửi, phiên bản 2 bổ sung và liên kết giữa chúng. Nếu BT yêu cầu xem xét lại thì chuyển phần liên quan sang rà soát, không tự thu thêm hoặc hoàn khi chưa có căn cứ.

**Bài 6.** Một bảng nghiệm thu đạt yêu cầu có thể là:

| Quy tắc | Kết quả và lý do |
|---|---|
| LH-02 được xác minh trùng | Hủy có lý do và người xử lý, giữ lịch sử; đặt lặp không chứng minh hai lần tiếp nhận |
| Chỉ có LK-071 thực tế | Liên kết lịch giữ lại với lượt; không sinh lượt thứ hai từ lịch bị hủy |
| Yêu cầu tự tạo thêm khoản phí tiếp nhận | Từ chối nếu chỉ dựa vào số lịch, vì không có thêm dịch vụ phát sinh hợp lệ; giữ đúng ba dòng đã cho |
| Yêu cầu tự gửi hai hồ sơ mới cho cùng dịch vụ do lịch trùng | Chặn tạo trùng khoản đề nghị và công nợ; bổ sung/điều chỉnh hợp lệ phải liên kết bản gốc, không tính lặp |
| Phạm vi đề nghị HĐ-M | Chỉ CP-01/CP-02, số đề nghị BT 400.000 theo căn cứ giả lập; CP-03 tự chi trả, không đưa vào số đề nghị |
| TN-A đọc kết quả hoặc BH-A sửa chỉ định/kết quả | Từ chối; phân công thanh toán không trao thẩm quyền chuyên môn |
| Gói gửi và dấu vết | Xác minh BT nhận, chỉ tài liệu được phép; lưu lượt, dòng phí, bản gửi, người gửi, thời điểm và kết quả xử lý |
| Dữ kiện hai lịch mâu thuẫn, chưa xác minh cùng nhu cầu | Chuyển tiếp nhận/HS đúng thẩm quyền xác minh; không tự gộp, hủy, thêm phí hay gửi lặp trong lúc chưa đủ căn cứ |

Không có đặt cọc nên không phát sinh hoàn đặt cọc trong bài này. Quy tắc chống trùng phải kiểm chứng trên quan hệ dịch vụ và yêu cầu đã gửi, không chỉ trên việc số lịch khác nhau.

**Mẫu tiêu chí kiểm chứng nghiệp vụ:**

```text
Cho trước TN-A chỉ được xử lý lượt CN1 và không được xem kết quả,
khi TN-A mở nội dung KQ-05 qua bất kỳ kênh chức năng được cung cấp,
thì hệ thống từ chối nội dung, không tạo bản tải chứa nội dung,
và ghi nhận thao tác bị từ chối theo quy định kiểm soát.

Cho trước NB-9910 đã gộp vào NB-2401 và LK-090 thuộc CN2,
khi TN-A tìm bằng mã cũ hoặc mã chính,
thì việc nhận diện cùng người không cho phép mở LK-090.

Cho trước CP-04 đã hủy hợp lệ, đã thu 300.000 và chưa hoàn,
khi TN-A tạo đề nghị hoàn 300.000,
thì số tiền hiển thị là chờ duyệt/chờ hoàn theo bước tương ứng;
chỉ sau xác nhận giao dịch hoàn mới giảm thu ròng người bệnh xuống 0.

Cho trước một đề nghị hoàn 300.000 đã được thực hiện đủ,
khi có yêu cầu hoàn lần hai cho cùng khoản gốc,
thì hệ thống không cho tổng hoàn vượt khoản còn được hoàn,
và chuyển trường hợp bất thường theo quy trình kiểm soát.

Cho trước BT đã chấp thuận 400.000 nhưng chưa có tiền,
khi lập báo cáo LK-071,
thì báo cáo ghi công nợ BT 400.000, không ghi đã thu 400.000.
```

</details>

<details>
<summary>Đáp án sáu câu hỏi tự kiểm tra</summary>

1. Khoản phí phục vụ thu/hoàn tiền, còn nội dung kết quả là đối tượng chuyên môn có phạm vi nhạy cảm riêng. Trạng thái thực hiện thường đủ cho thu ngân; cùng lượt không thay thế điều kiện cấp quyền nội dung.
2. Kiểm tra quyền lợi cho biết hiệu lực/phạm vi hoặc dự kiến theo nguồn phản hồi; chấp thuận yêu cầu xác định phần BT nhận trách nhiệm trong ca giả lập; giao dịch và đối soát mới chứng minh tiền thực nhận đã khớp. Không thay mốc sau bằng mốc trước.
3. Mã cũ liên kết đến hồ sơ chính sau xác minh, giúp tìm đúng người và giữ lịch sử. Các lượt, cơ sở, hợp đồng và hành động vẫn phải kiểm tra quyền riêng, nếu không một phép gộp sẽ vô tình mở rộng phạm vi dữ liệu.
4. Từ chối có thể do thiếu chứng cứ, sai định danh hoặc phạm vi hợp đồng cần rà soát. Phải xác minh căn cứ và thẩm quyền phân lại trách nhiệm, nếu không sẽ thu người bệnh khoản chưa có quyết định hợp lệ.
5. Điều chỉnh phí thay căn cứ hoặc số phí hợp lệ, còn hoàn tiền ghi việc tiền đã trả lại thực tế. Phí có thể đã về 0 trong khi tiền còn đang giữ chờ hoàn; cần giữ hai sự kiện và liên kết chứng từ thay vì coi chúng là một.
6. Phải kiểm tra lại và chặn lần tải nếu quyền đã hết hạn, không tạo bản tải chứa dữ liệu bị hạn chế. Quyền tại thời điểm mở màn hình không phải quyền vô thời hạn; ghi thao tác bị từ chối và chuyển yêu cầu cấp lại theo thẩm quyền nếu cần.

</details>

## Checklist nghiệm thu

- [ ] Phân biệt được hồ sơ người bệnh, lịch hẹn, lượt khám, chỉ định, kết quả và dòng phí bằng mã/liên kết; không tự tính phí chỉ từ lịch.
- [ ] Mỗi quyền có vai trò, cơ sở/hợp đồng/lượt được giao, hành động, loại dữ liệu, mục đích và thời hạn kiểm chứng được; thiếu quyền thì từ chối.
- [ ] TN xem đủ để thu/giải thích phí nhưng kiểm chứng không đọc được nội dung kết quả qua màn hình, bản in và tệp tải.
- [ ] BH/BT chỉ tiếp cận đúng hồ sơ, tài liệu và hợp đồng được phép; quyền xem không tự cấp quyền xuất hoặc gửi ra ngoài.
- [ ] Tổng phí bằng phần người bệnh chịu, phần BT chịu xác nhận và phần chờ; bảng từng dòng cộng khớp tổng, không áp số giả lập thành chính sách thật.
- [ ] Báo cáo phân biệt dự kiến, chấp thuận, tiền thực nhận và đã đối soát; LK-071 ở K2 vẫn còn nợ BT 400.000 đồng.
- [ ] Lịch trùng không sinh thêm lượt, phí hoặc yêu cầu BT trùng; tiền đặt cọc nếu có trong ca khác vẫn được theo dõi riêng, không bị xóa theo lịch.
- [ ] Tìm bằng mã cũ sau gộp vẫn giữ kiểm tra quyền theo lượt/cơ sở; thử nghiệm TN-A không mở LK-090 tại CN2 bằng cả hai mã.
- [ ] Hủy CP-04 giữ dòng hủy và chứng từ gốc; có tách lập–duyệt–thực hiện hoàn, chặn tự duyệt và chặn hoàn vượt khoản còn được hoàn.
- [ ] KQ-05 thay phiên bản giữ bản cũ, lý do, thẩm quyền và bản đã gửi; không tự sửa số tiền hoặc mở nội dung cho TN khi căn cứ không đổi.
- [ ] Quyền hết hạn/chuyển phân công được kiểm tra lại khi xuất/gửi; nhật ký ghi cả thao tác cho phép/từ chối mà không sao chép nội dung nhạy cảm không cần thiết.
- [ ] Bộ kiểm chứng có ca bị từ chối, ca chờ xác minh/chờ phân bổ và ca hoàn tất có bằng chứng; không coi trạng thái chờ là đã quyết toán.

## 10. Kết luận

Quyền thu ngân và bảo hiểm phải đi theo **đối tượng, nhiệm vụ, trạng thái và trách nhiệm chi trả**, không đi theo mong muốn xem được nhiều dữ liệu hơn. Thu ngân xử lý dòng tiền nhưng không sửa căn cứ chuyên môn; nghiệp vụ bảo hiểm làm rõ quyền lợi nhưng không tự biến dự kiến thành xác nhận; bên chi trả chỉ nhận dữ liệu thuộc yêu cầu được phép.

Một thiết kế tốt trả lời rõ ba câu hỏi cho từng dòng phí: **Ai được xem và làm gì? Mỗi bên chịu bao nhiêu theo căn cứ nào? Khi có thay đổi, làm sao lần được từ quyết định mới về dữ liệu và chứng từ cũ?**

## Tài liệu tham khảo

Các nguồn dưới đây dùng để đối chiếu khái niệm và mô hình dữ liệu. Nguồn FHIR được ghim ở bản R4 (4.0.1), không phải tuyên bố đây là bản mới nhất hoặc mọi hệ thống phải triển khai FHIR. Chúng không xác định mức hưởng bảo hiểm, thời hạn lưu trữ hay nghĩa vụ pháp lý của một cơ sở tại Việt Nam; các phần đó cần quy trình và nguồn áp dụng thực tế. Các liên kết đã được kiểm tra khi biên tập bài.

1. [NIST SP 800-162 — Guide to Attribute Based Access Control (ABAC) Definition and Considerations](https://csrc.nist.gov/pubs/sp/800/162/upd2/final)
   Tra cứu cách xét thuộc tính người dùng, đối tượng, hành động và bối cảnh để làm rõ quy tắc phân quyền; các điều kiện theo lượt/hợp đồng trong bài là thiết kế nghiệp vụ tham chiếu, không phải ma trận do NIST quy định cho y tế.
2. [HL7 FHIR R4 — Security and Privacy Module](https://hl7.org/fhir/R4/secpriv-module.html)
   Tra cứu phân quyền truy cập, đồng thuận, nhật ký và nguồn gốc thay đổi trong trao đổi dữ liệu y tế; FHIR cung cấp thành phần tham chiếu, không tự áp đặt một chính sách quyền duy nhất.
3. [HL7 FHIR R4 — CoverageEligibilityResponse](https://hl7.org/fhir/R4/coverageeligibilityresponse.html)
   Tra cứu phản hồi về hiệu lực bảo hiểm, chi tiết quyền lợi và yêu cầu chấp thuận trước; dùng để phân biệt kiểm tra quyền lợi với xử lý yêu cầu thanh toán và tiền thực nhận.
4. [HL7 FHIR R4 — ClaimResponse](https://hl7.org/fhir/R4/claimresponse.html)
   Tra cứu phản hồi xử lý/chấp thuận yêu cầu theo dịch vụ và quan hệ với các yêu cầu khác; không đồng nhất một phản hồi chấp thuận với việc cơ sở đã nhận tiền.
5. [HL7 FHIR R4 — PaymentReconciliation](https://hl7.org/fhir/R4/paymentreconciliation.html)
   Tra cứu đối chiếu khoản tiền chi trả với yêu cầu, hóa đơn và các khoản điều chỉnh; củng cố việc phải có liên kết nhận tiền–phân bổ–đối soát thay vì chỉ dựa vào chấp thuận quyền lợi.
