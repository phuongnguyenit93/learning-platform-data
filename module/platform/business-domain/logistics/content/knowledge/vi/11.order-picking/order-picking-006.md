# Xử lý vị trí trống, hàng sai mã và hàng hỏng trong lúc lấy

> **Trọng tâm:** Phân tích riêng vị trí trống, mã không khớp và hàng nghi hỏng để giữ đúng lượng, đúng nơi chịu trách nhiệm và đúng phần nhu cầu còn mở. **Nguyên tắc cốt lõi:** Chỉ cấp lại phần chưa được đáp ứng sau khi kiểm soát quyền lấy cũ; việc lấy đủ đơn không thay thế kiểm đếm, quyết định chất lượng hay bằng chứng giao hàng.

## Mục tiêu học tập

- Phân loại ba nhóm ngoại lệ theo quan sát đã có, tách biệt với nguyên nhân chưa xác minh.
- Tính lượng lấy hợp lệ ròng, phần còn phải lấy và lượng tồn đủ điều kiện theo đúng đơn vị, nguồn và quyền giữ chỗ.
- Thiết kế luồng cấp lại nguồn, giữ chờ hoặc cách ly có người chịu trách nhiệm và điều kiện mở lại cụ thể.
- Viết quy tắc xử lý quét trùng, cập nhật sai thứ tự, bản tin từ phiên cũ và thao tác mất kết nối mà không cấp trùng nhu cầu.
- Kiểm chứng việc đóng từng nhánh ngoại lệ bằng đối chiếu lượng, dấu vết bàn giao và thẩm quyền, không suy diễn sang giao hàng hoặc COD.

## 1. Vấn đề nghiệp vụ cần giải quyết

Nhân viên lấy hàng đến vị trí do hệ thống chỉ dẫn nhưng không thấy hàng, quét ra mã khác với yêu cầu hoặc phát hiện sản phẩm bị móp, vỡ. Nếu chỉ thêm nút “báo lỗi” rồi cho bỏ qua, kho vẫn chưa trả lời được ba câu hỏi: hàng đang ở đâu, phần nhu cầu chưa đáp ứng thuộc trách nhiệm của ai và có căn cứ nào để tiếp tục xuất hàng?

Bài học tập trung vào cách phân tích các ngoại lệ này trong quá trình lấy hàng theo đơn. Phạm vi là hàng thông thường, không nguy hiểm, như sách, văn phòng phẩm và đồ nhựa gia dụng. Những quy tắc, thời hạn và mã trạng thái minh họa dưới đây là đề xuất để luyện phân tích, không phải quy định bắt buộc cho mọi kho.

Nguyên tắc xuyên suốt: **không biến “không lấy được tại đây” thành “không còn hàng trong kho”; không biến “đã lấy” thành “đã giao cho người nhận”.**

## 2. Các đối tượng phải phân biệt trước khi thiết kế luồng

| Đối tượng | Ý nghĩa trong bài | Điều không được suy diễn |
|---|---|---|
| Đơn hàng và dòng đơn | Nhu cầu thương mại: mặt hàng, số lượng, điều kiện giao | Thiếu tại một vị trí không tự hủy nhu cầu của khách |
| Giữ chỗ tồn kho | Phần nguồn hàng được dành cho nhu cầu, theo mức chi tiết kho quản lý | Có giữ chỗ không chứng minh hàng còn nguyên vẹn tại kệ |
| Nhiệm vụ lấy và dòng nhiệm vụ | Chỉ dẫn lấy một lượng hàng tại nguồn xác định, có người thực hiện | Đóng nhiệm vụ cũ không có nghĩa phần thiếu đã được đáp ứng |
| Vị trí kho | Nguồn, vị trí trung gian, vùng kiểm tra hoặc nơi tập kết | Kệ trống không chứng minh hàng mất khỏi toàn kho |
| Khay/xe lấy hàng | Đối tượng chứa hàng trong quá trình di chuyển nội bộ | Khay chưa đương nhiên là kiện giao khách |
| Kiện hàng | Đơn vị đóng gói đã có quan hệ với các dòng hàng thực tế | Một kiện có thể chỉ chứa một phần đơn; đổi nội dung cần kiểm soát nhãn |
| Vận đơn | Chứng từ hoặc hồ sơ vận chuyển gắn với phạm vi hàng được giao vận | Có mã vận đơn chưa chứng minh đã bàn giao cho hãng vận chuyển |
| Lần giao | Một lần thực hiện giao nhận tại đích | Lấy bù trong kho không phải một lần giao mới |
| Hồ sơ ngoại lệ | Ghi nhận vấn đề, bằng chứng, quyết định và người chịu trách nhiệm | Đóng hồ sơ không được xóa dấu vết thiếu hoặc hỏng |

Mã hàng nội bộ, mã thương phẩm, mã kiện và mã vị trí có thể cùng được thể hiện dưới dạng mã vạch. Vì vậy, yêu cầu “quét mã” phải nói rõ đang xác minh đối tượng nào. Quét đúng vị trí chỉ chứng minh người dùng đã nhận diện vị trí đó; chưa xác nhận đúng mặt hàng, chủ hàng, lô hoặc số lượng.

Một kho phục vụ nhiều chủ hàng còn phải kiểm tra quyền sở hữu. Hai sản phẩm có cùng mã thương phẩm nhưng thuộc hai chủ hàng không tự động là nguồn thay thế cho nhau. Tương tự, hàng đúng SKU nhưng sai biến thể, lô, số sê-ri hoặc đơn vị tính vẫn có thể không đủ điều kiện lấy cho dòng đang xử lý.

## 3. Phân loại theo quan sát, không đoán nguyên nhân

### 3.1. Ba nhóm ngoại lệ chính

| Nhóm | Quan sát có thể ghi nhận ngay | Điều cần điều tra thêm | Tác động ban đầu hợp lý |
|---|---|---|---|
| Vị trí trống hoặc thiếu | Vị trí đã xác minh chỉ có 0 hoặc ít hơn lượng được chỉ dẫn | Chuyển hàng chưa ghi nhận, kiểm đếm sai, nhiệm vụ đồng thời, sai đơn vị | Giữ phần chưa lấy; kiểm tra nguồn và lượng còn lại |
| Hàng sai mã | Mã quét không khớp định danh hoặc thuộc tính được yêu cầu | Chọn nhầm hàng, cất nhầm, nhãn sai, ánh xạ mã sai, quét nhầm loại nhãn | Không chấp nhận lượng không khớp; xác minh và tách hàng đã nhấc ra nếu có |
| Hàng có dấu hiệu hỏng | Bao bì rách, sản phẩm nứt, thiếu bộ phận hoặc dấu hiệu bất thường quan sát được | Phạm vi ảnh hưởng, khả năng đáp ứng tiêu chuẩn, quyết định xử lý chất lượng | Ngăn hàng nghi vấn đi vào luồng xuất; ghi nhận và chuyển người có thẩm quyền |

Ví dụ, “không thấy hàng trên mặt kệ” là quan sát. “Nhân viên ca trước làm mất hàng” là kết luận chưa có chứng cứ. Nhật ký ban đầu nên ghi điều thứ nhất, không ép người lấy chọn điều thứ hai.

### 3.2. Không có hàng khác với không có hàng đủ điều kiện

Một vị trí có 20 hộp nhưng toàn bộ đang bị chặn xuất vẫn có tồn vật lý. Một vị trí có 10 chiếc, trong đó 8 chiếc đã dành cho đơn khác, không có nghĩa còn đủ 10 chiếc để lấy bù. Một thùng 12 chiếc không được nhập như 12 thùng chỉ vì nhãn thể hiện số 12.

Do đó, màn hình ngoại lệ nên phân biệt:

1. Số lượng yêu cầu của nhiệm vụ và đơn vị tính.
2. Số lượng nhân viên thực sự đã lấy hợp lệ.
3. Số lượng quan sát được tại nguồn, nếu đã kiểm đếm đúng phạm vi.
4. Số lượng không đáp ứng và lý do quan sát.
5. Nguồn thay thế đủ điều kiện, nếu đã có xác nhận.

Không dùng một ô “số lượng thiếu” để thay thế tất cả các dữ kiện này. Đặc biệt, số lượng chưa lấy của nhiệm vụ không phải luôn bằng chênh lệch tồn kho tại vị trí.

## 4. Phản ứng tại chỗ: dừng đúng phần, giữ đúng bằng chứng

Một luồng đề xuất gồm sáu bước:

1. **Xác minh đích đang thao tác.** Đối chiếu kho, vị trí, dòng nhiệm vụ, mã hàng và đơn vị tính. Nếu vừa nhận chuyển giao nhiệm vụ, phải biết phiên giao việc nào còn hiệu lực.
2. **Ngăn xác nhận sai.** Không ghi đủ số lượng chỉ để đóng màn hình; không lấy hàng tương tự bên cạnh để bù. Nếu có nguy cơ lẫn hàng trong khay, tạm giữ khay liên quan.
3. **Ghi nhận lượng đã biết.** Tách hàng hợp lệ đã nằm trên khay, hàng nghi vấn và phần chưa lấy. Không để một lượng vừa được coi là còn trên kệ vừa được coi là đã lấy.
4. **Tạo ngoại lệ có liên kết.** Gắn với dòng nhiệm vụ, nguồn, người thực hiện, thời điểm, số lượng và bằng chứng phù hợp. Ghi cả thời điểm phát hiện và thời điểm hệ thống nhận bản ghi khi có độ trễ.
5. **Chuyển quyết định cho đúng vai trò.** Tổ trưởng xử lý công việc, kiểm soát tồn xử lý chênh lệch, người phụ trách chất lượng quyết định hàng nghi vấn, bộ phận quản lý đơn xử lý cam kết với khách.
6. **Cho tiếp tục có điều kiện.** Chỉ tiếp tục các dòng độc lập khi hàng đã tách được, khay vẫn truy vết được và quy trình cho phép. Phần bị giữ phải có người chịu trách nhiệm và điều kiện mở lại.

Ảnh không thay được kiểm đếm, nhưng có thể hỗ trợ mô tả nhãn, vị trí và tình trạng nhìn thấy. Chỉ chụp phạm vi cần thiết cho xử lý kho; không yêu cầu thông tin cá nhân khách hàng hoặc hình ảnh không liên quan. Với vị trí cao, hàng nặng hoặc điều kiện thao tác không an toàn, chuyển cho người được đào tạo và quy trình an toàn của kho; không thiết kế yêu cầu buộc người lấy tự tiếp cận để đủ ảnh.

## 5. Xử lý vị trí trống hoặc thiếu hàng

### 5.1. Trình tự xác minh

Không bắt đầu bằng điều chỉnh tồn về 0. Trước hết cần trả lời:

- Người lấy có đứng đúng vị trí và quét đúng nhãn vị trí không?
- Hệ thống đang yêu cầu chiếc, bộ, hộp hay thùng? Quy cách đóng gói nào áp dụng?
- Hàng có nằm trong đơn vị chứa khác tại chính vị trí đó không?
- Có nhiệm vụ lấy, bổ sung hoặc chuyển vị trí đang mở trên cùng lượng hàng không?
- Một người khác đã nhấc hàng ra nhưng chưa gửi xác nhận, đặc biệt khi mất kết nối, hay chưa?
- Có hàng ở nguồn thay thế đủ điều kiện và chưa bị dành cho nhu cầu khác không?

Việc xem vùng lân cận chỉ được thực hiện theo phạm vi cho phép. Tìm thấy đúng mặt hàng ở kệ khác không tự cho phép lấy: nguồn mới phải được xác minh, giữ chỗ và gắn vào nhiệm vụ hợp lệ.

### 5.2. Tách hai nhánh xử lý độc lập

**Nhánh đáp ứng đơn:** tìm nguồn khác, tạo bổ sung, giữ chờ hoặc chuyển xử lý phần thiếu theo cam kết đơn hàng.

**Nhánh tính đúng tồn kho:** kiểm đếm, đối chiếu di chuyển, xác minh chênh lệch, phê duyệt và ghi nhận điều chỉnh nếu cần.

Có thể lấy đủ đơn từ nguồn khác trước khi điều tra xong vị trí trống. Khi đó dòng lấy đã hoàn tất nhưng hồ sơ chênh lệch vẫn mở. Ngược lại, đã xác nhận kệ thực sự trống không có nghĩa đã tìm được hàng để đáp ứng đơn.

Tài liệu Microsoft mô tả thiếu hàng tại vị trí lấy và các lựa chọn cấp lại nguồn hàng, đồng thời cho thấy hành vi kiểm đếm hoặc điều chỉnh tồn phụ thuộc cấu hình ngoại lệ. Đây là ví dụ để BA thấy rằng báo thiếu và tác động lên tồn là những quyết định riêng, không phải một cơ chế mặc định giống nhau ở mọi WMS. [Tham khảo cơ chế short picking và reallocation](https://learn.microsoft.com/en-us/dynamics365/supply-chain/warehousing/tasks/set-up-short-picking-item-reallocation).

### 5.3. Chọn phương án giải quyết phần chưa lấy

| Phương án | Điều kiện nghiệp vụ cần chứng minh | Điều kiện hoàn tất |
|---|---|---|
| Chuyển sang nguồn khác | Đúng hàng, chủ hàng, thuộc tính, điều kiện xuất; lượng còn tự do; quyền lấy phù hợp | Nguồn cũ không còn cấp cùng phần nhu cầu; nguồn mới có chỉ dẫn hợp lệ |
| Chờ bổ sung từ khu dự trữ | Có tồn đủ điều kiện ở khu dự trữ, có người nhận việc và còn đáp ứng hạn xử lý | Bổ sung đã được xác nhận tại nguồn lấy rồi mới lấy tiếp |
| Lấy một phần, giữ phần thiếu | Chính sách đơn và khả năng tách xử lý cho phép; có quyết định về phần còn lại | Lượng đã lấy và phần còn mở được thể hiện riêng |
| Giữ toàn bộ dòng/đơn | Không cho tách hoặc việc tách làm sai bộ hàng, chứng từ hay cam kết | Có quyết định mở lại, đổi cam kết hoặc hủy đúng thẩm quyền |
| Hủy phần chưa đáp ứng | Người có quyền đã phê duyệt theo điều kiện thương mại | Nhu cầu và giữ chỗ được cập nhật có dấu vết, không xóa lịch sử lấy |

Không để hệ thống tự tìm mã hàng gần giống chỉ vì cùng tên hoặc giá. Thay mặt hàng là quyết định khác với đổi vị trí lấy cùng mặt hàng, có thể cần điều chỉnh đơn và sự chấp thuận theo chính sách kinh doanh.

### 5.4. Kiểm đếm có điểm chốt

Giả sử tại thời điểm chốt, sổ vị trí ghi 15 chiếc, số đếm thực tế là 4 chiếc. Chỉ khi đã kiểm soát đầy đủ các di chuyển cùng thời điểm mới kết luận được chênh lệch là `4 - 15 = -11 chiếc`. Nếu trước lúc đếm có 6 chiếc đã được người khác lấy hợp lệ nhưng sổ chưa cập nhật, phải đối chiếu giao dịch đó trước khi duyệt điều chỉnh; không vừa ghi lấy 6 vừa điều chỉnh mất cả 11 một cách mù quáng.

BA cần quy định việc tạm giữ giao dịch tại phạm vi đếm hoặc cơ chế ghi nhận các di chuyển giao cắt với điểm chốt. Cần biết người đếm, phạm vi vị trí/mặt hàng/đơn vị chứa, kết quả đếm lại, người duyệt và giao dịch liên quan. Không lấy ảnh kệ trống làm căn cứ duy nhất để xóa toàn bộ tồn của mặt hàng trong kho.

Kiểm đếm luân phiên trong một WMS có thể có bước xem xét chênh lệch tùy cấu hình và quyền người thực hiện. Không mặc định mọi kết quả người lấy nhập đều tự động trở thành số tồn chính thức. [Tham khảo Microsoft: Cycle counting](https://learn.microsoft.com/en-us/dynamics365/supply-chain/warehousing/cycle-counting).

## 6. Xử lý hàng sai mã: chặn sai hàng nhưng không làm mất dấu hàng

### 6.1. Xác định đang sai ở lớp nào

| Tình huống | Cách phân tích | Hành động không nên tự động thực hiện |
|---|---|---|
| Quét nhãn vị trí vào ô mã hàng | Sai loại định danh đang được quét | Không tạo kết luận cất nhầm hàng |
| Chọn nhầm sản phẩm cạnh bên | Hàng hệ thống và thực tế có thể vẫn đúng; thao tác chọn sai | Không điều chỉnh tồn hai SKU chỉ từ một lần quét bị từ chối |
| Đúng SKU nhưng sai màu/kích cỡ | Sai biến thể so với nhu cầu | Không cho xuất vì tên chung giống nhau |
| Đúng hàng nhưng sai lô/sê-ri được yêu cầu | Định danh chi tiết không đáp ứng điều kiện phân bổ | Không ghi đè lô hoặc sê-ri để qua bước xác nhận |
| Mã ngoài bao và sản phẩm bên trong không khớp | Có nghi vấn nhãn hoặc nội dung đóng gói | Không tự in nhãn “đúng” rồi tiếp tục lấy |
| Một mã quét ánh xạ nhiều quy cách | Dữ liệu chủ hoặc cách nhận diện đơn vị có vấn đề | Không tự chọn quy cách có lượng thuận tiện nhất |
| Hàng của chủ khác cùng hình thức | Sai quyền sử dụng nguồn hàng | Không mượn hàng rồi tính trả sau mà không có nghiệp vụ được duyệt |

Một lần quét bị từ chối là bằng chứng không khớp giữa yêu cầu và mã đọc được, chưa đủ chứng minh nhãn sai hay tồn bị sai. Màn hình nên hiển thị ngắn gọn mã mong đợi, mã vừa quét, đơn vị và thuộc tính cần đối chiếu, nhưng tránh đưa ra kết luận nguyên nhân tự động.

### 6.2. Nếu hàng sai đã được đưa vào khay

Trước tiên xác định lượng, mã và khay đang giữ. Nếu hệ thống chưa chấp nhận lấy nhưng hàng đã di chuyển vật lý, đây là khoảng lệch giữa thực địa và bản ghi cần được xử lý có kiểm soát. Không coi việc quét thất bại là bằng chứng hàng vẫn còn ở kệ.

Luồng xử lý đề xuất:

1. Tạm giữ phần khay có nguy cơ lẫn, không chuyển sang đóng gói.
2. Đếm và nhận diện lượng hàng sai đã nhấc ra, tách khỏi lượng đúng.
3. Nếu được phép trả về đúng nguồn, ghi nhận việc trả vật lý và người xác nhận. Nếu nguồn chưa rõ hoặc hàng bị nghi nhãn sai, chuyển vùng chờ xác minh có định danh.
4. Nếu trước đó đã có xác nhận lấy hợp lệ nhưng sau mới phát hiện sai, tạo nghiệp vụ sửa/đảo có tham chiếu giao dịch gốc. Không xóa bản ghi cũ để mất dấu người đã giữ hàng.
5. Chỉ mở lại nhiệm vụ sau khi lượng còn thiếu được tính lại và hàng sai đã có nơi chịu trách nhiệm.

Phân biệt sửa dữ liệu chủ với xử lý hàng tại hiện trường. Nhóm dữ liệu có thể xác nhận mã hợp lệ hoặc sửa ánh xạ sau khi kiểm chứng, nhưng không vì sửa ánh xạ mà mọi lần quét cũ tự biến thành lần lấy đúng. Các khay và nhiệm vụ chịu ảnh hưởng cần được xác định rõ.

## 7. Xử lý hàng có dấu hiệu hỏng

### 7.1. Ghi nhận tình trạng khác với quyết định chất lượng

Người lấy có thể ghi “góc hộp bị bẹp” hoặc “thân hộp nhựa có vết nứt nhìn thấy”. Việc xác định có đủ điều kiện xuất, cần thay bao bì hay phải loại khỏi luồng bán thuộc vai trò và tiêu chuẩn đã được kho phê duyệt.

Không tự đồng nhất ba trạng thái:

- **Nghi vấn:** có dấu hiệu cần kiểm tra.
- **Không được phân bổ/xuất trong lúc chờ:** biện pháp kiểm soát vận hành.
- **Kết luận xử lý:** được xuất, đóng gói lại, sửa chữa phù hợp, trả nhà cung cấp hoặc xử lý khác theo quyền hạn.

Trong ví dụ hệ thống của Microsoft, tồn bị chặn vẫn là tồn vật lý nhưng không được dùng cho giao dịch xuất tương ứng. BA cần giữ sự phân biệt giữa “hàng còn trong kho” và “hàng có thể cấp cho đơn”. Không sao chép nguyên cấu hình trạng thái sang một WMS khác mà chưa kiểm tra giới hạn của sản phẩm. [Tham khảo Microsoft: Inventory statuses](https://learn.microsoft.com/en-us/dynamics365/supply-chain/inventory/inventory-statuses).

### 7.2. Phạm vi cách ly phải đủ rõ

Một chiếc hỏng có thể được tách riêng nếu quy trình cho phép nhận diện chắc chắn. Nếu chưa phân biệt được các chiếc trong cùng thùng hoặc nghi vấn ảnh hưởng rộng hơn, người có quyền quyết định giữ phạm vi lớn hơn. Không có quy tắc phổ quát rằng cứ một chiếc lỗi là phải khóa toàn bộ SKU, cũng không có quy tắc luôn chỉ khóa đúng chiếc đang nhìn thấy.

Hồ sơ nên nêu:

- Vị trí và đơn vị chứa phát hiện; mặt hàng, chủ hàng, lô/sê-ri nếu có quản lý.
- Số lượng nghi vấn, số lượng đã kiểm tra, số lượng xác nhận đủ điều kiện; đơn vị tính thống nhất.
- Mô tả quan sát, ảnh hoặc tài liệu hỗ trợ, người kiểm tra và tiêu chí được áp dụng.
- Đối tượng đang giữ hàng, vị trí chờ kiểm tra và bản ghi bàn giao nếu có di chuyển.
- Quyết định, người phê duyệt, thời điểm, phạm vi được mở chặn và công việc tiếp theo.

Đưa hàng sang một góc có biển “hàng lỗi” chưa đủ nếu trên hệ thống hàng vẫn có thể được cấp cho đơn khác. Ngược lại, chặn trên hệ thống mà không nhận diện được hàng ngoài thực địa có thể khiến người khác lấy nhầm. Cần phối hợp nhận diện vật lý và kiểm soát phân bổ theo khả năng của kho.

### 7.3. Hàng hỏng sau khi đã lấy

Nếu phát hiện ở khay lấy hoặc bàn kiểm, phải biết hàng đến từ lần lấy nào và đã được cộng vào lượng lấy đúng hay chưa. Khi bỏ 2 chiếc khỏi khay vì không đạt, phần nhu cầu 2 chiếc phải được mở lại hoặc chuyển xử lý khác có căn cứ. Không chỉ chuyển trạng thái hay vị trí của 2 chiếc mà để dòng lấy vẫn ghi đủ.

Nếu kiện đã đóng, giữ kiện và đối chiếu nội dung, nhãn cùng quan hệ dòng hàng trước khi mở lại. Nếu đã bàn giao vận chuyển, đây còn là ngoại lệ bàn giao/vận chuyển; không xử lý như thể hàng chưa rời kệ. Nơi cuối cùng có bằng chứng nhận hàng là điểm xuất phát điều tra trách nhiệm, không đương nhiên là bên gây hỏng.

## 8. Thiết kế trạng thái theo ba trục

Tên trạng thái dưới đây dùng minh họa. Không nên ép tất cả ý nghĩa vào một trạng thái “Lỗi”.

| Trục theo dõi | Trạng thái minh họa | Câu hỏi được trả lời |
|---|---|---|
| Công việc lấy | Được giao → Đang lấy → Giữ phần thiếu → Chờ nguồn mới → Hoàn tất/Đóng phần còn lại có quyết định | Còn phải lấy bao nhiêu, ai đang được phép lấy? |
| Hồ sơ ngoại lệ | Mới ghi nhận → Đã phân loại → Đang xác minh → Có phương án → Đã đối chiếu và đóng | Vấn đề đã được giải thích và xử lý đến đâu? |
| Lượng tồn liên quan | Đủ điều kiện / Được dành / Nghi vấn đang giữ / Không đủ điều kiện / Đã chuyển vị trí | Hàng còn ở đâu, có thể dùng cho nhu cầu nào? |

Ví dụ: đã cấp lại nguồn để lấy đủ đơn nhưng vị trí trống vẫn chờ kiểm đếm. Khi đó công việc lấy có thể hoàn tất, ngoại lệ tồn vẫn đang xác minh. Hoặc đã xác nhận 3 chiếc hỏng và cách ly xong nhưng đơn còn thiếu 1 chiếc: phần chất lượng đã có quyết định, nhu cầu vẫn mở.

```mermaid
flowchart TD
    A["Phát hiện bất thường khi lấy"] --> B["Xác minh vị trí, dòng việc và lượng đã lấy"]
    B --> C["Ghi ngoại lệ và giữ đúng phạm vi"]
    C --> D{"Nhóm quan sát"}
    D -->|Trống hoặc thiếu| E["Đối chiếu nguồn và mở kiểm đếm khi cần"]
    D -->|Sai mã| F["Xác minh định danh và tách hàng không khớp"]
    D -->|Nghi hỏng| G["Giữ hàng nghi vấn và chuyển kiểm tra"]
    E --> H["Quyết định nguồn đáp ứng phần còn lại"]
    F --> H
    G --> H
    H --> I{"Có nguồn hợp lệ và được phép tiếp tục?"}
    I -->|Có| J["Cấp lại đúng phần nhu cầu rồi lấy xác nhận"]
    I -->|Chưa| K["Giữ chờ hoặc chuyển quyết định về đơn"]
    J --> L["Đối chiếu lượng và dấu vết bàn giao"]
    K --> L
    L --> M["Đóng từng việc khi đạt điều kiện riêng"]
```

Một thao tác mở chặn cần kiểm tra đúng phạm vi, thẩm quyền và phiên bản hiện tại. Kết luận được xuất cho 5 chiếc không được mở chặn cả thùng 30 chiếc. Ngoại lệ đã đóng chỉ được bổ sung hoặc mở lại có lịch sử khi có bằng chứng mới, không sửa âm thầm nguyên nhân để làm đẹp báo cáo.

## 9. Các bất biến số lượng cần đưa vào yêu cầu

### 9.1. Bảo toàn nhu cầu theo dòng

Tại một điểm chốt và cùng đơn vị tính, đề xuất đối chiếu:

```text
Nhu cầu được duyệt ban đầu
= Lượng lấy hợp lệ ròng đang đáp ứng nhu cầu
+ Lượng còn phải lấy
+ Lượng đã được quyết định không thực hiện trong phạm vi đối chiếu
```

Nếu phần hủy đã được loại khỏi “nhu cầu hiện hành”, không cộng lại phần hủy ở vế phải. BA phải chọn một định nghĩa nhất quán. Trong bài này, “nhu cầu được duyệt ban đầu” giữ nguyên để đối chiếu; phần được phép hủy được thể hiện riêng. “Lấy hợp lệ ròng” đã trừ các lần đảo hoặc loại khỏi khay có tham chiếu.

Ví dụ nhu cầu ban đầu 10 chiếc, đã lấy hợp lệ ròng 6, còn phải lấy 3, đã được duyệt hủy 1: `10 = 6 + 3 + 1`. Không cộng 1 chiếc nghi hỏng vào lượng lấy hợp lệ chỉ vì nó từng được đưa lên xe.

### 9.2. Bảo toàn hàng khi di chuyển trong kho

```text
Tồn vật lý cuối phạm vi
= Tồn vật lý đầu phạm vi
+ Hàng vào thực tế
- Hàng ra thực tế
```

Ở phạm vi vị trí, hàng rời kệ lên khay là hàng ra khỏi vị trí. Ở phạm vi toàn kho, cùng lượng đó vẫn trong kho nếu khay chưa bàn giao ra ngoài. Chuyển từ đủ điều kiện sang bị giữ do nghi hỏng làm thay đổi phân loại khả dụng, không tự làm hàng biến mất về mặt vật lý.

Điều chỉnh do chênh lệch sổ phải có căn cứ riêng; không dùng nó như cách thay thế một giao dịch chuyển vị trí bị thiếu mà có thể phục hồi đúng sự thật.

### 9.3. Không phân công trùng phần còn lại

Nếu nhiệm vụ cũ còn 4 chiếc và chuyển sang người khác, chỉ có một quyền thực hiện có hiệu lực đối với cùng phần 4 chiếc đó. Hủy quyền ở nguồn cũ và cấp quyền ở nguồn mới cần được thể hiện như một quyết định nghiệp vụ liên kết. Không để hai người đều nhìn thấy “còn 4” rồi đều lấy.

Nếu hệ thống không thể thu hồi chắc chắn chỉ dẫn đang nằm trên máy mất mạng, kho phải có cách giữ nguồn/khay và xác minh với người cũ trước khi cấp lại. Mất kết nối không phải lý do để bỏ kiểm soát quyền giữ hàng thực tế.

## 10. Phân quyền và điều kiện ra quyết định

| Quyết định | Người/nhóm chịu trách nhiệm theo thiết kế mẫu | Bằng chứng tối thiểu | Ranh giới |
|---|---|---|---|
| Báo thiếu, sai mã, nghi hỏng | Người lấy | Dòng việc, nguồn, lượng, quan sát | Không tự kết luận mất hàng hoặc trách nhiệm tài chính |
| Cho tiếp tục dòng khác | Tổ trưởng kho theo chính sách | Khay đã tách, phần ảnh hưởng có người giữ | Không được làm mất khả năng đối chiếu từng đơn |
| Cấp lại nguồn cùng mặt hàng | Điều phối kho hoặc quy tắc tự động đã duyệt | Nguồn đủ điều kiện, lượng chưa bị cấp trùng | Không được tự thay SKU/chủ hàng |
| Duyệt chênh lệch và điều chỉnh tồn | Vai trò kiểm soát tồn có thẩm quyền | Điểm chốt, đếm/đếm lại, giao dịch liên quan | Tách việc báo thiếu khỏi quyền điều chỉnh nếu chính sách yêu cầu |
| Mở chặn hàng nghi vấn | Vai trò chất lượng được chỉ định | Kết quả kiểm tra và phạm vi được duyệt | Không mặc định người lấy có quyền |
| Hủy hoặc đổi cam kết phần thiếu | Vai trò quản lý đơn theo chính sách | Phạm vi dòng, tác động chứng từ, phê duyệt cần thiết | Không phải chỉ là đổi trạng thái công việc kho |

Kho cần xác định thời hạn nhận xử lý và cấp chuyển tiếp. Ví dụ một ngoại lệ sắp làm lỡ đợt bàn giao phải được đưa tới người có quyền quyết định giữ chuyến hoặc tách hàng, không chỉ tăng mức cảnh báo trên màn hình của người lấy. Các mốc thời gian cụ thể phải dựa trên vận hành thực tế, không lấy số minh họa làm SLA chung.

## 11. Nhật ký quét mã và ngoại lệ khi dữ liệu không đến đúng thứ tự

### 11.1. Dữ liệu cần đủ để trả lời điều gì đã xảy ra

| Nhóm dữ liệu | Nội dung cần lưu theo phạm vi nghiệp vụ |
|---|---|
| Nhận diện sự kiện | Mã sự kiện ổn định, loại sự kiện, liên kết sự kiện gốc nếu sửa/đảo |
| Ngữ cảnh công việc | Kho, nhiệm vụ, dòng nhiệm vụ, phiên giao việc, người thực hiện |
| Nhận diện hàng | Mã mong đợi, mã quét thực tế, thuộc tính cần quản lý, đơn vị và số lượng |
| Dấu vết vật lý | Nguồn, khay đích hoặc vị trí chờ, người nhận bàn giao nếu có |
| Thời gian | Thời điểm thao tác và thời điểm nhận; trạng thái đồng bộ |
| Kết quả | Được chấp nhận, bị từ chối, chờ đối chiếu; lý do và liên kết hồ sơ ngoại lệ |

Không lưu chỉ tổng số cuối cùng. Khi tổng thiếu 2 chiếc, cần phân biệt người dùng chưa lấy 2, đã lấy rồi đảo 2, hay gửi lặp bản tin 2 lần.

### 11.2. Các quy tắc nghiệp vụ mẫu

**Quét trùng:** gửi lại cùng sự kiện không làm tăng lượng lấy hoặc tạo thêm một hồ sơ thiệt hại. Hai lần quét cùng SKU có thể là hai lần lấy thật, vì vậy không loại trùng chỉ dựa trên mã hàng và khoảng thời gian gần nhau. Phải có căn cứ nhận diện cùng thao tác hoặc đối chiếu quyền thực hiện và lượng còn lại.

**Cập nhật muộn:** thông báo “đã lấy 4” từ phiên giao việc đã bị thu hồi không tự cộng vào nhiệm vụ mới. Giữ bản ghi chờ đối chiếu và xác định 4 chiếc đang nằm ở đâu. Không xóa bản tin chỉ vì đến muộn; bỏ dấu vết sẽ che mất khả năng hai người đang giữ cùng phần nhu cầu.

**Sai thứ tự:** thông báo hoàn tất đến trước các xác nhận chi tiết không được tự chứng minh đã đủ hàng. Chờ đủ căn cứ hoặc chuyển kiểm tra. Tương tự, quyết định cách ly đến sau một bản tin lấy cũ cần đánh giá trên đúng lượng và thời điểm hiệu lực; không cho bản tin cũ âm thầm mở chặn.

**Mất mạng:** giao diện phải cho người lấy biết thao tác đang chờ xác nhận, thay vì hiển thị hoàn tất cuối cùng. Chính sách có thể cho ghi cục bộ trong phạm vi đã được giao trước hoặc yêu cầu dừng; phương án nào cũng phải chỉ rõ giới hạn lượng, cách giữ khay và điều kiện bàn giao. Không cho bàn giao ra ngoài chỉ vì máy đã hiện dấu thành công cục bộ.

**Hai người cùng xử lý:** nếu người kiểm tồn đang chốt đếm còn người lấy đang cầm hàng, phải đưa giao dịch giao cắt vào đối chiếu. Quyền trên hệ thống và trách nhiệm giữ hàng ngoài thực địa cần được thống nhất trước khi giải phóng phần nhu cầu cho người mới.

Nhật ký ngoại lệ trong một WMS thương mại được dùng để theo dõi và chẩn đoán vấn đề thao tác kho, bao gồm thiếu hàng tại vị trí. Đây là một nguồn đối chiếu hữu ích, nhưng BA vẫn phải thiết kế quan hệ với dữ kiện quét và bàn giao của kho cụ thể. [Tham khảo Microsoft: Work exceptions log](https://learn.microsoft.com/en-us/dynamics365/supply-chain/warehousing/work-exceptions-log).

## 12. Sản phẩm mẫu: một đơn, ba loại bất thường

### 12.1. Dữ kiện giả định

Kho K1 xử lý đơn DH-208 gồm hàng thông thường. Mọi số lượng dưới đây tính bằng **chiếc**, không có giao dịch khác trong khoảng đối chiếu. Hàng cùng chủ; không có ràng buộc lô đặc biệt. Chính sách cho lấy từ nguồn khác sau khi cấp lại hợp lệ; người lấy không có quyền tự điều chỉnh tồn hoặc mở chặn hàng nghi vấn.

| Dòng | Mặt hàng | Nhu cầu ban đầu | Nguồn chỉ dẫn | Dữ kiện kiểm chứng tại nguồn khác |
|---|---|---:|---|---|
| A | Hộp nhựa nhỏ A | 12 | A-01, sổ ghi 12 | A-02 có 12 chiếc thực tế, đủ điều kiện và chưa dành cho đơn khác |
| B | Bìa hồ sơ xanh B | 8 | B-01, sổ ghi 8 chiếc B và 6 chiếc X | X là bìa đỏ khác SKU, được phép lưu chung vị trí, không phải hàng thay thế |
| C | Khay nhựa C | 10 | C-01, sổ ghi 12 | C-02 có 5 chiếc đủ điều kiện, chưa dành cho đơn khác |

Thực tế được xác minh:

- A-01 trống. Kiểm đếm độc lập và đối chiếu điểm chốt xác nhận thiếu 12 chiếc so với sổ; không có di chuyển treo giải thích chênh lệch.
- B-01 có đúng 8 chiếc B và 6 chiếc X như sổ. Người lấy đưa máy quét vào nhãn X; hệ thống từ chối trước khi hàng bị nhấc ra khỏi vị trí.
- C-01 có 12 chiếc thực tế, trong đó 3 chiếc có vết nứt được bộ phận có thẩm quyền xác nhận không được xuất; 9 chiếc còn lại được kiểm tra và cho phép xuất.

### 12.2. Diễn biến và quyết định

**Đối với A:** người lấy báo 0 đã lấy, còn thiếu 12. Tổ trưởng giữ dòng A và chuyển phần nhu cầu sang A-02 sau khi xác nhận nguồn hợp lệ, đồng thời thu hồi quyền lấy 12 tại A-01. Người lấy xác nhận lấy 12 từ A-02 vào khay T-208. Kiểm soát tồn duyệt điều chỉnh riêng `-12` tại A-01 dựa trên kết quả xác minh. Việc lấy bù không phải chứng cứ tự đủ để duyệt điều chỉnh.

**Đối với B:** bản quét X bị từ chối, lượng lấy B vẫn là 0. Vì hàng X chưa di chuyển, không có nghiệp vụ trả hàng hoặc điều chỉnh tồn. Người lấy xác minh lại B rồi lấy đúng 8 chiếc vào T-208. Không mở hồ sơ chênh lệch tồn chỉ để giải thích một thao tác chọn nhầm đã được chặn.

**Đối với C:** 3 chiếc không đủ điều kiện được gắn nhận diện và bàn giao sang vùng Q-01 với bản ghi chặn xuất. Người lấy xác nhận 9 chiếc hợp lệ từ C-01. Phần còn 1 chiếc được cấp lại sang C-02, sau đó lấy đủ 1. Hồ sơ ghi rõ người nhận 3 chiếc tại Q-01; không ghi chúng là hàng đã giao khách.

Nếu một xác nhận lấy C từ C-01 bị gửi lại do mất mạng, chỉ chấp nhận tác động số lượng của thao tác đó một lần. Tại thời điểm chưa biết xác nhận đầu tiên có được nhận hay không, không cấp lại thêm 9 chiếc cho người khác.

### 12.3. Đối chiếu cuối luồng lấy

| Dòng | Nhu cầu ban đầu | Lấy hợp lệ ròng | Còn phải lấy | Hủy được duyệt | Hàng bị giữ không tính vào lượng lấy |
|---|---:|---:|---:|---:|---:|
| A | 12 | 12 | 0 | 0 | 0 |
| B | 8 | 8 | 0 | 0 | 0 |
| C | 10 | 10 | 0 | 0 | 3 |
| Tổng nhu cầu đơn | 30 | 30 | 0 | 0 | 3 |

Cột 3 chiếc bị giữ là thông tin tồn liên quan, không phải thành phần để cộng vào nhu cầu 30. Nó đến từ nguồn C-01 có 12 chiếc phục vụ dòng cần 10 chiếc.

| Mặt hàng | Sổ đầu tại toàn bộ nguồn được nêu | Điều chỉnh chênh lệch | Trên khay T-208 | Còn đủ điều kiện tại kệ | Bị giữ tại Q-01 | Sổ cuối toàn phạm vi kho minh họa |
|---|---:|---:|---:|---:|---:|---:|
| A | 24 | -12 | 12 | 0 | 0 | 12 |
| B | 8 | 0 | 8 | 0 | 0 | 8 |
| X | 6 | 0 | 0 | 6 | 0 | 6 |
| C | 17 | 0 | 10 | 4 | 3 | 17 |
| Tổng kiểm soát | 55 | -12 | 30 | 10 | 3 | 43 |

Hai phép kiểm tra phải cùng đúng:

```text
Sổ đầu 55 + điều chỉnh (-12) = sổ cuối 43
Khay 30 + kệ đủ điều kiện 10 + vùng giữ 3 = 43
```

Tổng 43 ở đây là tổng kiểm soát số chiếc của các SKU được nêu, không có nghĩa các SKU thay thế được cho nhau. Lượng 30 trên khay vẫn ở trong kho, chưa phải giảm toàn kho do xuất vận chuyển. Chỉ nhìn kệ còn 10 rồi kết luận kho còn 10 sẽ bỏ quên cả khay và vùng giữ.

### 12.4. Điều gì được đóng, điều gì chưa được kết luận?

Có thể đóng công việc lấy sau khi đối chiếu đủ 30 chiếc đúng trên khay và không còn quyền lấy trùng. Ngoại lệ A chỉ đóng khi điều chỉnh được duyệt và cập nhật có chứng cứ; nhánh đáp ứng A có thể đã xong sớm hơn. Ngoại lệ chất lượng C có thể hoàn tất bước cách ly nhưng vẫn cần công việc xử lý cuối cùng đối với 3 chiếc ở Q-01, tùy quy trình của kho.

Chưa được ghi đơn “giao thành công”, chưa có bằng chứng giao hàng và chưa có căn cứ xác nhận tiền COD đã thu. Giai đoạn tiếp theo còn phải kiểm, đóng kiện, xác nhận nội dung kiện, bàn giao vận chuyển rồi ghi nhận từng lần giao.

**Biến thể độc lập:** nếu C-02 không có hàng và người có quyền cho xuất một phần, lượng lấy là A12 + B8 + C9 = 29 chiếc; 1 chiếc C còn mở hoặc được hủy theo quyết định riêng. Không sửa nhu cầu ban đầu thành 29 chỉ để báo tỷ lệ hoàn thành 100%.

Giả sử riêng biến thể này được duyệt tách, giá A là 20.000 đồng, B là 15.000 đồng, C là 10.000 đồng mỗi chiếc; không có phí, giảm giá hoặc khoản thu khác. Giá trị phần 29 chiếc là `240.000 + 120.000 + 90.000 = 450.000 đồng`. Số COD cho chuyến chỉ được cập nhật theo quyết định thương mại và chứng từ hợp lệ, không tự suy từ lần quét lấy thiếu. Nếu lần giao thực tế người nhận chỉ nhận A12, B8, C8 và quy trình đã cho phép giao một phần, bằng chứng giao phải ghi đúng 28 chiếc; khoản phải thu được duyệt tương ứng trong giả định này là 440.000 đồng. Nếu bảng kê thu hộ vẫn ghi 450.000 đồng, phải mở đối chiếu lệch 10.000 đồng, không ghi đủ C9 hoặc sửa bằng chứng giao để khớp tiền. Một chiếc C bị từ chối cần được theo dõi luồng hoàn và bàn giao riêng, không tự coi đã trở về tồn khả dụng tại kho.

### 12.5. Ba quyết định thiết kế và lý do

1. **Tách đóng công việc lấy khỏi đóng chênh lệch tồn.** A-02 đáp ứng nhu cầu nhưng không giải thích được 12 chiếc thiếu ở A-01; buộc hai nhánh có chứng cứ riêng tránh để tồn ảo tái cấp cho đơn sau. Đầu ra cần lưu là quan hệ giữa ngoại lệ A-01, quyết định cấp lại A-02 và điều chỉnh đã duyệt, không chỉ một trạng thái cuối của đơn.
2. **Từ chối X nhưng không tự tạo nghiệp vụ di chuyển.** Trong dữ kiện gốc, X chưa rời B-01 nên sổ và thực tế đều còn 6 X. Nếu hàng đã nằm trên khay thì phải mở nhánh giữ/hoàn trả có bàn giao như mục 6.2; chính vị trí vật lý đã xác minh, không phải riêng kết quả quét, quyết định cần ghi di chuyển hay không.
3. **Giữ lượng nghi hỏng ngoài lượng đáp ứng và chặn đúng phạm vi.** Ba C ở Q-01 vẫn là tồn vật lý, còn 10 C trên khay mới đáp ứng dòng đơn. Cách tách này vừa cho phép kiểm chứng tổng 17 C, vừa không mở chặn 3 chiếc chỉ vì dòng C đã lấy đủ; biến thể nguồn C-02 hết hàng phải giữ riêng 1 còn mở và quyết định xuất một phần.

Bộ sản phẩm phân tích đầu-cuối của ca này gồm dữ kiện và điều kiện nguồn ở mục 12.1, quyết định theo từng nhóm ở 12.2, hai bảng đối chiếu ở 12.3, điều kiện đóng và nhánh biên ở 12.4, cùng các ca nghiệm thu ở mục 13. Các phần này phải nhất quán với nhau khi thay đổi quy tắc vận hành.

## 13. Tiêu chí nghiệm thu nghiệp vụ

Các ca dưới đây dùng cấu trúc điều kiện, hành động và kết quả để kiểm tra vận hành, không chỉ kiểm tra có nút bấm.

| Mã | Điều kiện và hành động | Kết quả cần quan sát |
|---|---|---|
| NT-01 | Nhiệm vụ cần 6 chiếc; vị trí đã xác minh trống; người lấy báo 0 | Lấy hợp lệ vẫn 0; 6 còn mở; có ngoại lệ và người nhận xử lý; không tự báo cả kho hết hàng |
| NT-02 | Cần 6; đã lấy đúng 2; xác nhận nguồn chỉ còn 0 | Giữ bằng chứng 2 trên khay và 4 còn thiếu; không đảo mất 2 đúng hoặc ghi đủ 6 |
| NT-03 | Có nguồn thay thế 4 nhưng 3 đã dành cho đơn khác | Không cấp cả 4; chỉ lượng đủ điều kiện thực sự được xem xét theo chính sách |
| NT-04 | Quét SKU X vào dòng yêu cầu B, hàng chưa nhấc ra | Từ chối xác nhận lấy B; ghi mã thực tế; không tạo tồn âm hoặc tự đổi B thành X |
| NT-05 | Đúng SKU nhưng sai chủ hàng hoặc sai lô bắt buộc | Chặn xác nhận theo chiều quản lý áp dụng, dù tên sản phẩm giống nhau |
| NT-06 | 2 chiếc nghi hỏng được chuyển vùng chờ kiểm tra | Có định danh, lượng, vị trí và người nhận; 2 chiếc không được cấp cho đơn mới trong lúc giữ |
| NT-07 | Người không có quyền yêu cầu mở chặn | Không thay đổi hiệu lực chặn; ghi kết quả từ chối; không chỉ ẩn nút trên một màn hình |
| NT-08 | Cùng một xác nhận lấy 3 chiếc được gửi lại | Lượng lấy chỉ tăng 3 một lần; lần gửi lại liên kết kết quả đã xử lý |
| NT-09 | Sự kiện cũ đến sau khi 4 chiếc đã được cấp sang phiên mới | Không tự tăng thêm 4; giữ chờ đối chiếu và cảnh báo xác định hàng thực tế |
| NT-10 | Mất mạng sau khi hàng đã lên khay, chưa rõ hệ thống nhận hay chưa | Thể hiện chờ xác nhận; không cấp trùng phần nhu cầu; hàng và người giữ còn truy vết |
| NT-11 | Đã lấy đủ từ nguồn mới nhưng vị trí cũ chưa kiểm đếm | Công việc lấy và hồ sơ chênh lệch có thể ở hai trạng thái khác nhau; không đóng gộp |
| NT-12 | Có quyết định xuất một phần, sau đó bằng chứng giao và COD không khớp | Giữ riêng lượng xuất, lượng giao thực tế, lượng hoàn và số tiền; không dùng trạng thái lấy để xác nhận thu đủ |

Bổ sung kiểm tra thao tác hủy và sửa: khi đảo một lần lấy đã được chấp nhận, phải biết hàng đã trở lại đâu, phần nhu cầu nào được mở lại và bản ghi mới liên hệ bản ghi gốc ra sao. “Sửa số lượng thành công” không đủ làm tiêu chí nghiệm thu.

## 14. Chỉ số giúp phát hiện vấn đề nhưng không che ngoại lệ

| Chỉ số | Cách hiểu đề xuất | Lưu ý khi sử dụng |
|---|---|---|
| Tỷ lệ dòng có ngoại lệ khi lấy | Dòng nhiệm vụ có ngoại lệ / dòng nhiệm vụ bắt đầu trong cùng tập theo dõi | Một dòng nhiều lần gửi lại không được tính nhiều dòng |
| Tỷ lệ thiếu theo nguồn | Lượng thiếu đã xác minh / lượng được chỉ dẫn tại nguồn, theo cùng đơn vị và SKU | Tách thiếu thật với thao tác sai vị trí hoặc đơn vị |
| Thời gian nhận xử lý | Từ lúc phát hiện đến lúc có người chịu trách nhiệm nhận việc | Phân biệt độ trễ đồng bộ với thời gian chờ ngoài thực địa |
| Thời gian khôi phục đáp ứng | Từ lúc phần nhu cầu bị giữ đến khi có nguồn/phương án hợp lệ | Không đồng nhất với thời gian điều tra nguyên nhân |
| Tỷ lệ tái phát tại vị trí | Ngoại lệ mới sau khi vị trí đã được xác nhận xử lý xong | Dùng để tìm lỗi cất hàng, nhãn hoặc bổ sung; chưa tự quy trách nhiệm |
| Lượng hàng nghi vấn quá hạn | Lượng còn bị giữ quá mốc xử lý theo chính sách | Tách khỏi hàng đã có quyết định nhưng đang chờ di chuyển |

Không thưởng cho việc đóng ngoại lệ nhanh nếu người dùng có thể đổi thành “không có vấn đề” mà không đối chiếu hàng. Nên xem đồng thời tốc độ phục hồi đơn, tính đúng tồn và tỷ lệ ngoại lệ mở lại.

## Lỗi thường gặp và cách sửa

| Lỗi | Hậu quả | Cách sửa yêu cầu |
|---|---|---|
| Cứ báo vị trí trống là điều chỉnh toàn SKU về 0 | Xóa cả tồn ở nguồn khác hoặc hàng đang trên khay | Chỉ rõ phạm vi kiểm đếm, điểm chốt và quyền điều chỉnh |
| Dùng “thiếu hàng” cho cả sai mã và hỏng | Mất nguyên nhân quan sát, không biết cần kiểm tồn hay kiểm chất lượng | Tách mã quan sát, kết luận xác minh và phương án xử lý |
| Cho nhập lại mã mong đợi khi quét sai | Biến hàng sai thành hàng đúng trên dữ liệu | Chặn xác nhận; có luồng xác minh nhãn và dữ liệu chủ riêng |
| Chuyển vùng chờ nhưng vẫn cho phân bổ | Đơn sau tiếp tục lấy phải hàng nghi vấn | Kết hợp nhận diện vật lý và hiệu lực chặn đúng phạm vi |
| Đóng nhiệm vụ cũ rồi tạo mới toàn lượng ban đầu | Lấy trùng phần đã hoàn tất | Tính lượng hợp lệ ròng và chỉ cấp phần còn lại |
| Dùng thời điểm nhận bản tin để áp dụng mọi trạng thái | Bản tin muộn ghi đè quyết định hiện hành | Kiểm tra phiên giao việc, quan hệ sự kiện và đối chiếu xung đột |
| Lấy đủ từ nguồn khác là đóng luôn chênh lệch | Tồn ảo tại nguồn cũ tiếp tục gây lỗi | Quản lý nhánh đáp ứng và nhánh kiểm soát tồn riêng |
| Đổi nhãn kiện, vận đơn hoặc COD chỉ từ lượng đã lấy | Chứng từ và khoản thu có thể sai với hàng thực giao | Yêu cầu quyết định và bằng chứng ở đúng giai đoạn đóng gói, bàn giao, giao nhận |

## Bài thực hành

### Bài 1: Có đủ hàng nhưng có được lấy bù không?

Dòng nhiệm vụ yêu cầu 9 chiếc bìa hồ sơ. Người lấy đã xác nhận 4 chiếc đúng trên khay; nguồn ban đầu không còn chiếc nào. Vị trí khác có 8 chiếc cùng SKU và cùng chủ, trong đó 5 chiếc đã dành cho đơn khác. Không được chuyển giữ chỗ giữa các đơn nếu chưa có phê duyệt; không có nguồn nào khác.

Yêu cầu:

1. Tính phần còn phải lấy và phần có thể cân nhắc lấy bù ngay từ nguồn mới.
2. Mô tả các bản ghi và trạng thái cần giữ.
3. Nêu quyết định còn phải chờ; không tự đặt thêm giả định về quyền thay đổi cam kết.

### Bài 2: Quét sai và hàng đã rời vị trí

Dòng lấy cần 6 chiếc B. Người lấy đã nhấc 2 chiếc X lên khay T1 rồi mới quét; mã X bị từ chối. Chưa có lần lấy B nào được chấp nhận. Tại vị trí có hàng B đủ điều kiện, nhưng nhân viên chưa kiểm lại khay. Sau đó một người đề nghị bấm xác nhận 6 B để kịp bàn giao.

Yêu cầu:

1. Phân biệt lượng lấy B trên hệ thống với tình trạng vật lý của 2 X.
2. Nêu luồng xử lý khay và điều kiện tiếp tục lấy B.
3. Viết một tiêu chí nghiệm thu để ngăn “quét thất bại nên coi như chưa có di chuyển”.

### Bài 3: Hỏng, lấy bù và bản tin muộn

Dòng C cần 10 chiếc. Lần lấy đầu 7 chiếc đã được chấp nhận, hàng nằm trên khay T2; còn 3 chiếc. Phát hiện 2 trong 7 chiếc bị nứt và đã được phê duyệt loại khỏi lượng đáp ứng, chuyển vào vùng giữ. Bản ghi đảo 2 chiếc đã được chấp nhận. Có nguồn mới đủ 5 chiếc và điều phối cấp nhiệm vụ lấy bù đúng phần thiếu. Sau đó thiết bị gửi lại nguyên sự kiện lấy đầu tiên 7 chiếc với cùng mã sự kiện.

Yêu cầu:

1. Tính lượng hợp lệ ròng và phần cần lấy bù trước khi thực hiện nhiệm vụ mới.
2. Nêu tác động đúng của bản tin gửi lại.
3. Cho biết điều kiện để kết luận dòng lấy đã đủ và điều gì vẫn chưa được phép kết luận về giao hàng/COD.

### Bài 4: Cấp lại khi máy cũ chưa đồng bộ

Dòng D cần 8 chiếc hộp bút, cùng SKU, chủ hàng và đơn vị chiếc. Sự kiện E41 của phiên S1 đã được chấp nhận: 2 chiếc đúng trên khay T4. S1 vẫn giữ chỉ dẫn lấy tiếp 6 chiếc; trong lúc mất kết nối, nhân viên lấy thêm 3 chiếc đúng vào T4 và ghi E42, chưa được hệ thống nhận. Điều phối tạo nháp phiên S2 với lượng 6 nhưng S2 chưa có quyền thực hiện và chưa nhấc hàng. Chưa xác nhận thu hồi chỉ dẫn S1. Nguồn D-02 có 3 chiếc đủ điều kiện, chưa dành cho nhu cầu khác; không có nguồn khác.

Khi nối mạng lại, thông báo hoàn tất của S1 đến trước E42. Sau đó kiểm tra thực địa xác nhận T4 có đúng 5 chiếc D và E42 là thao tác hợp lệ thuộc quyền S1 trước khi thu hồi. Quy trình mẫu cho phép tiếp nhận một lần E42 sau đối chiếu, rồi mới thu hồi S1 và cấp phần còn lại cho S2. Không có hủy nhu cầu, hàng hỏng hay giao dịch khác.

Yêu cầu:

1. Lập bảng quyết định cho ba mốc: chưa nhận E42, nhận thông báo hoàn tất trước E42, đã đối chiếu và chấp nhận E42; ghi lượng hệ thống chấp nhận, lượng đang biết ở thực địa và hành động đối với S2.
2. Tính lượng phải cấp cho S2 sau đối chiếu; nêu điều kiện về nguồn và quyền cũ trước khi lấy.
3. Viết hai tiêu chí điều kiện–hành động–kết quả cho thông báo sai thứ tự và E42 gửi lại, cùng bằng chứng cần có để đóng dòng D sau khi S2 hoàn thành.

<details>
<summary>Đáp án gợi ý Bài 1–4</summary>

### Đáp án 1

Còn phải lấy `9 - 4 = 5 chiếc`. Nguồn mới chỉ có `8 - 5 = 3 chiếc` chưa dành cho nhu cầu khác, còn phải kiểm điều kiện và cấp lại hợp lệ. Nếu lấy được 3 thì hợp lệ ròng là 7, còn 2. Giữ dấu vết 4 trên khay, ngoại lệ nguồn cũ, quyết định cấp lại 3 và phần 2 đang chờ người chịu trách nhiệm. Không tự lấy 5 đã dành, không tự hủy 2 hoặc ghi giao một phần khi chưa có quyết định. Tồn nguồn cũ chỉ điều chỉnh sau quy trình xác minh tương ứng.

### Đáp án 2

B đã được chấp nhận là 0; 6 B vẫn chưa được đáp ứng. Hai X đã di chuyển vật lý dù xác nhận bị từ chối. Giữ T1, nhận diện và tách 2 X, trả đúng nguồn hoặc bàn giao vùng xác minh theo quy trình có bằng chứng; sau đó kiểm khay sạch sai hàng trước khi lấy B. Tiêu chí mẫu: khi quét X bị từ chối nhưng người dùng xác nhận đã nhấc 2 X, hệ thống không ghi lấy B, đồng thời buộc ghi nhận nơi giữ và cách xử lý 2 X trước khi mở bước chuyển khay sang đóng gói. Không chấp nhận xác nhận giả 6 B.

### Đáp án 3

Lượng hợp lệ ròng là `7 - 2 = 5`; còn `10 - 5 = 5`. Nhiệm vụ mới chỉ lấy bù 5. Gửi lại sự kiện cũ không cộng thêm 7 và không hủy tác dụng của bản ghi đảo; kết quả cũ được nhận diện, lịch sử vẫn thể hiện cả lần lấy và lần đảo. Khi 5 mới đã được xác nhận đúng, khay có đủ 10 chiếc đạt điều kiện, không còn quyền lấy trùng và 2 chiếc bị giữ đã có nơi chịu trách nhiệm thì có thể hoàn tất dòng lấy. Chưa được kết luận đã bàn giao vận chuyển, người nhận đã nhận đủ hoặc COD đã thu khớp.

### Đáp án 4

1. Bảng quyết định phải giữ khác biệt giữa đã ghi nhận chính thức và thao tác còn chờ:

   | Mốc | Lượng đã chấp nhận | Dấu vết vật lý cần đối chiếu | Quyết định đối với S2 |
   |---|---:|---|---|
   | E42 còn ở máy cũ | 2; còn mở 6 trên hệ thống | 2 đã xác nhận và 3 được báo đang ở T4 nhưng chưa đồng bộ | Giữ bản nháp, không cho lấy 6 hoặc dùng số còn mở làm căn cứ duy nhất |
   | Hoàn tất đến trước E42 | Vẫn 2 | Chưa có đủ căn cứ từ bản tin hoàn tất để chốt 5 hoặc 8 | Chờ E42 và đối chiếu T4; không giải phóng quyền lấy mới |
   | E42 đã đối chiếu, được chấp nhận một lần | 5; còn phải lấy 3 | T4 có 5 đúng; liên kết E41, E42 và người giữ | Thu hồi hiệu lực S1 rồi cấp đúng 3 cho S2 tại D-02 |

   Bản tin hoàn tất chỉ là yêu cầu chuyển trạng thái; nó không thay thế xác nhận lượng chi tiết. Trước khi kiểm tra thực địa, 3 chiếc mới là lượng được báo chờ đối chiếu, không phải tồn đã được chứng minh bằng lời báo đơn lẻ.
2. Phần cấp mới là `8 - (2 + 3) = 3 chiếc`, không phải 6. Điều phối phải xác nhận S1 không còn quyền lấy tiếp, giải quyết chỉ dẫn lưu trên máy cũ và đối chiếu khay trước khi cấp hiệu lực S2. Sau đó giữ chỗ đúng 3 tại D-02 và phát chỉ dẫn mới; bản nháp 6 không được tự trở thành quyền lấy thật. Đây là cách tránh cả hai người cùng hoàn tất một phần nhu cầu.
3. Tiêu chí thứ nhất: **khi** S1 gửi hoàn tất trước E42, **với điều kiện** hệ thống mới chấp nhận 2/8, **thì** dòng chưa được đóng, còn chờ xác nhận chi tiết và S2 chưa được lấy. Tiêu chí thứ hai: **khi** E42 đã được chấp nhận 3 rồi được gửi lại cùng mã, **thì** tổng vẫn là 5, phần cấp S2 vẫn là 3 và lần gửi lại liên kết kết quả trước; không cộng thêm 3. Sau khi S2 lấy đúng 3, cần chứng cứ T4 hoặc khay nhận bàn giao có tổng 8 đạt điều kiện, liên kết hai phiên và việc thu hồi S1, không còn quyền lấy trùng; đối chiếu `8 = 8 + 0 + 0` mới cho đóng dòng. Kết quả này chưa chứng minh đã đóng kiện, giao nhận hoặc thu COD.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao báo vị trí trống chưa đủ để kết luận cả kho hết hàng hoặc người ca trước làm mất hàng?
2. Khi nào “còn phải lấy của nhiệm vụ” khác với “chênh lệch tồn tại vị trí”?
3. Vì sao quét sai bị từ chối vẫn có thể cần xử lý một lần di chuyển vật lý?
4. Hai lần quét cùng SKU liên tiếp có luôn là quét trùng cần loại bỏ không? Căn cứ phân biệt là gì?
5. Công việc lấy đã đủ nhưng hồ sơ chênh lệch hoặc chất lượng vẫn mở có mâu thuẫn không?
6. Khi cho xuất một phần, vì sao không được dùng lượng đã lấy để tự xác nhận lượng khách nhận hoặc tiền COD đã thu?

<details>
<summary>Đáp án gợi ý Câu hỏi 1–6</summary>

1. Vị trí trống chỉ là quan sát trong một phạm vi; hàng có thể ở nguồn khác, trên khay hoặc trong giao dịch chưa cập nhật. Cần xác minh vị trí, đơn vị và các di chuyển trước khi kết luận tồn hoặc nguyên nhân, tránh vừa xóa tồn hợp lệ vừa quy trách nhiệm không có căn cứ.
2. Phần còn phải lấy phụ thuộc nhu cầu và lượng lấy hợp lệ ròng, còn chênh lệch tồn so sánh sổ với số đếm tại cùng phạm vi và điểm chốt. Một dòng cần 6 nhưng vị trí sổ 15 và đếm 4 có phần chưa đáp ứng không nhất thiết là 11; phải đối chiếu nhiệm vụ và tồn bằng hai phép tính riêng.
3. Người lấy có thể đã nhấc hàng vào khay trước khi quét. Từ chối chỉ ngăn ghi lấy hợp lệ cho dòng đang yêu cầu; vẫn phải xác định nơi giữ, tách hàng sai và ghi trả/bàn giao nếu có để không mất dấu hàng ngoài thực địa.
4. Không. Hai lần có thể là hai thao tác lấy thật; cùng SKU và gần thời gian chưa đủ để loại. Dùng mã sự kiện ổn định, liên kết phiên, thao tác gốc và lượng còn được phép lấy để nhận diện gửi lại; xung đột cần đối chiếu thay vì tự cộng hoặc tự xóa.
5. Không. Lấy đủ từ nguồn thay thế giải quyết nhu cầu nhưng chưa giải thích chênh lệch nguồn cũ hoặc quyết định cuối cho hàng cách ly. Mỗi trục phải có người chịu trách nhiệm, chứng cứ và điều kiện đóng riêng để không che tồn ảo hoặc hàng nghi vấn.
6. Lượng lấy mới là hàng chuẩn bị trong kho; khách có thể nhận ít hơn, từ chối một phần hoặc phát sinh hoàn. Phải căn cứ nội dung kiện, bàn giao, bằng chứng của lần giao và bảng kê thu hộ theo quyết định được duyệt; nếu lệch tiền phải đối chiếu, không sửa số hàng để khớp COD.

</details>

## Checklist nghiệm thu

- [ ] Tách rõ quan sát trống/thiếu, sai mã và nghi hỏng với kết luận nguyên nhân sau xác minh.
- [ ] Mỗi ngoại lệ liên kết đúng dòng nhiệm vụ, nguồn, đơn vị tính, số lượng và người đang giữ hàng.
- [ ] Đối chiếu được nhu cầu ban đầu bằng lượng lấy hợp lệ ròng, còn phải lấy và phần không thực hiện đã duyệt.
- [ ] Chỉ cấp lại lượng còn thiếu từ nguồn đúng SKU, chủ hàng, thuộc tính và lượng chưa dành cho nhu cầu khác.
- [ ] Chứng minh đã kiểm soát quyền lấy cũ, kể cả chỉ dẫn trên thiết bị mất mạng, trước khi cấp quyền mới.
- [ ] Hàng sai đã nhấc ra có vị trí giữ và bằng chứng trả/bàn giao; quét bị từ chối không xóa dấu vết vật lý.
- [ ] Hàng nghi hỏng được nhận diện và chặn đúng phạm vi; mở chặn có người phê duyệt và kết quả kiểm tra tương ứng.
- [ ] Kiểm đếm ghi rõ điểm chốt, di chuyển giao cắt và căn cứ duyệt điều chỉnh; không tự chỉnh toàn SKU về 0 từ báo thiếu.
- [ ] Ca quét gửi lại, bản tin sai thứ tự và phiên cũ đều giữ đúng lượng, lịch sử sự kiện và trạng thái chờ đối chiếu khi cần.
- [ ] Điều kiện đóng tách công việc lấy, ngoại lệ tồn và chất lượng; không dùng lấy đủ để xác nhận giao hàng, hoàn hàng hoặc COD.

## 15. Tóm tắt

Ngoại lệ khi lấy hàng phải được xử lý theo đúng đối tượng và đúng lượng: xác minh vị trí trống, chặn hàng không khớp, giữ hàng nghi vấn, bảo toàn phần đã lấy đúng và cấp lại chỉ phần nhu cầu còn thiếu. Mỗi nhánh cần bằng chứng, người chịu trách nhiệm và điều kiện đóng riêng. Kết quả tốt không chỉ là người lấy đi tiếp được, mà là kho vẫn biết từng lượng hàng đang ở đâu, nguồn nào còn được phép dùng và đơn hàng thực sự còn thiếu gì.

## Tài liệu tham khảo

Các nguồn dưới đây là tài liệu chính thức được dùng để đối chiếu khái niệm và ví dụ cơ chế WMS. Chúng không biến các mã trạng thái, thẩm quyền và tình huống giả định trong bài thành yêu cầu bắt buộc của sản phẩm hay tiêu chuẩn ngành.

1. [Microsoft Learn: Set up short picking item reallocation](https://learn.microsoft.com/en-us/dynamics365/supply-chain/warehousing/tasks/set-up-short-picking-item-reallocation). Ví dụ tách lựa chọn cấp lại nguồn, xử lý kiểm đếm và các tác động được cấu hình khi báo thiếu.
2. [Microsoft Learn: View and manage the work exceptions log](https://learn.microsoft.com/en-us/dynamics365/supply-chain/warehousing/work-exceptions-log). Tham khảo vai trò của nhật ký ngoại lệ trong theo dõi vấn đề lấy/đóng hàng.
3. [Microsoft Learn: Inventory statuses](https://learn.microsoft.com/en-us/dynamics365/supply-chain/inventory/inventory-statuses). Tham khảo phân biệt tồn vật lý và khả năng sử dụng tồn theo trạng thái; cần đọc cả giới hạn khi có công việc kho đang mở.
4. [Microsoft Learn: Cycle counting](https://learn.microsoft.com/en-us/dynamics365/supply-chain/warehousing/cycle-counting). Tham khảo kiểm đếm luân phiên và xem xét kết quả chênh lệch theo cấu hình.
