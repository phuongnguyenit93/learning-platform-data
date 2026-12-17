# Cách ly hàng bất thường và bảo toàn bằng chứng ban đầu

> **Trọng tâm bài học:** Đặc tả cách dừng đúng kiện bất thường, xác nhận vị trí và người nhận giữ, đồng thời bảo toàn quan sát cùng bằng chứng ban đầu trong luồng kho và giao nhận. **Nguyên tắc cốt lõi:** Cách ly vật lý, khóa nghiệp vụ và xác minh hiện trạng là ba việc liên quan nhưng không thay thế nhau; quét trùng, sự kiện đến muộn hoặc đủ ảnh không được tự gỡ lệnh giữ.

## Mục tiêu học tập

- Phân biệt phạm vi giữ ở cấp kiện với ảnh hưởng lên đơn hàng, vận đơn và lần giao để không khóa hoặc xác nhận nhầm đối tượng.
- Đặc tả bộ dữ liệu ghi nhận ban đầu, chuỗi bàn giao giữ hàng và nguồn bằng chứng đủ để truy vết từng thay đổi.
- Thiết kế quy tắc chặn xuất hàng và giải tỏa theo thẩm quyền, kể cả khi có nhiều lý do giữ độc lập.
- Kiểm chứng kết quả xử lý gửi lại, cập nhật sai thứ tự và mất kết nối mà không nhân đôi hồ sơ hoặc làm mất hiệu lực giữ.
- Tính COD phải thu theo phần được giao hợp lệ và viết tiêu chí nghiệm thu liên kết nhật ký quét, ePOD với bảng kê đối soát.

Một thùng hàng móp được phát hiện trên băng chuyền không chỉ đặt ra câu hỏi “hàng có hỏng không?”. Kho phải ngăn kiện đi tiếp, người nhận bàn giao phải biết mình đang giữ gì, bộ phận điều phối phải biết phần nào của đơn vẫn có thể giao, và người xử lý vụ việc cần biết hiện trạng trước khi ai đó mở thùng hoặc đóng gói lại.

Cách ly là biện pháp kiểm soát tạm thời để hạn chế ảnh hưởng và giữ khả năng xác minh. Nó không đồng nghĩa với xác nhận hư hỏng bên trong, kết luận thất lạc, quy trách nhiệm hay chấp nhận bồi thường. Bảo toàn bằng chứng ban đầu là giữ lại những gì đã quan sát được, nguồn ghi nhận và lịch sử tiếp nhận, thay vì vội hoàn thiện một câu chuyện chưa đủ dữ kiện.

Bài học tập trung vào hàng tiêu dùng thông thường, không nguy hiểm, không phải hàng sinh học, trong các luồng kho và giao nhận đã được cho phép. Nếu có dấu hiệu nằm ngoài phạm vi này, nhân viên dừng thao tác thông thường và chuyển đầu mối chuyên trách theo quy trình an toàn của đơn vị; không áp dụng hướng dẫn kiểm tra hàng thông thường để tự xử lý.

## 1. Kết quả nghiệp vụ cần đạt

Sau khi tiếp nhận một bất thường, hệ thống và vận hành cần trả lời được:

- Kiện nào hoặc đơn vị hàng nào đang bị giữ? Đang ở đâu và ai chịu trách nhiệm giữ?
- Vì sao phải giữ, dấu hiệu nào đã được quan sát, điều gì chưa được xác minh?
- Kiện đã được chặn khỏi các thao tác nào: chia chọn, chất xe, bàn giao tuyến, giao người nhận hay nhập lại hàng bán được?
- Những bằng chứng đầu tiên nằm ở đâu, ai tạo, ai tiếp nhận, đã có ai thay đổi cách bao gói hoặc vị trí hàng chưa?
- Phần còn lại của đơn hàng có được tiếp tục không? Nếu có, số lượng giao và tiền COD phải thay đổi theo căn cứ nào?
- Ai có quyền quyết định bước tiếp theo và làm thế nào để biết một quyết định đã thực sự được thực hiện?

Đối với BA logistics, đầu ra không chỉ là một màn hình “báo lỗi kiện”. Cần mô tả đồng thời việc giữ hàng ngoài thực địa, khóa nghiệp vụ trong hệ thống, chứng cứ, bàn giao và các ngoại lệ khiến hai phía lệch nhau.

## 2. Xác định đúng đối tượng trước khi khóa

| Đối tượng | Ý nghĩa trong tình huống bất thường | Điều không được suy diễn |
|---|---|---|
| Đơn hàng | Yêu cầu mua hoặc giao một tập hàng; dùng để xem ảnh hưởng tổng thể và chính sách giao một phần | Một kiện bị giữ không có nghĩa toàn bộ đơn đã hỏng hoặc đã hủy |
| Kiện hàng | Đơn vị vật lý được quét, di chuyển và bàn giao; thường là đối tượng cách ly trực tiếp | Cùng đơn hoặc cùng vận đơn không làm mọi kiện có cùng hiện trạng |
| Vận đơn | Tham chiếu của dịch vụ vận chuyển; quan hệ với kiện phụ thuộc mô hình từng đơn vị | Không mặc định một vận đơn luôn tương ứng đúng một kiện |
| Lần giao | Một lần thực hiện giao nhận cụ thể, có thời điểm, người thực hiện và kết quả | Giữ hàng tại kho trước khi đi tuyến không tự động tạo một lần giao thất bại |
| Dòng hàng hoặc đơn vị tồn | Sản phẩm, số lượng, lô hoặc số sê-ri nếu có, được liên kết với kiện khi đã biết | Nhìn vỏ thùng không đủ để khẳng định số sản phẩm bên trong bị hỏng |
| Vụ việc bất thường | Hồ sơ tập hợp ghi nhận, bằng chứng, quyết định và các đối tượng liên quan | Đóng hồ sơ không tự làm hàng trở lại luồng giao hoặc tồn bán được |

Cần chốt bảng quan hệ này theo mô hình thực tế. Ví dụ, nếu một vận đơn có ba kiện, khóa chỉ theo mã vận đơn có thể vô tình chặn cả ba; ngược lại, chỉ khóa một dòng hàng nhưng không chặn kiện vật lý chứa dòng đó có thể để hàng vẫn bị chất lên xe.

Khi không đọc được nhãn, dùng mã nhận diện tạm có kiểm soát, ghi rõ “chưa xác định mã kiện gốc” và vị trí phát hiện. Không tự chọn đơn hàng gần giống để hoàn tất biểu mẫu. Khi đối chiếu được, việc liên kết mã tạm với mã thật phải giữ lịch sử và không làm mất ảnh ban đầu.

## 3. Phát hiện bất thường: ghi điều thấy được, chưa kết luận nguyên nhân

Các dấu hiệu phù hợp phạm vi bài gồm thùng móp, rách, bung băng dán, niêm phong không khớp, thiếu nhãn, nhãn không khớp bảng kê, hàng rời chưa xác định nguồn, hoặc chênh lệch số kiện tại một điểm bàn giao. Một bất thường có thể liên quan cả bao bì, nhận diện và số lượng; không ép nhân viên chọn duy nhất một nguyên nhân khi chưa đủ thông tin.

Phân biệt ba lớp ghi nhận:

1. **Quan sát:** “Mép dưới bên phải của thùng bị ép lõm; một đoạn băng dán bị bung; chưa mở thùng”.
2. **Giả thuyết cần kiểm tra:** “Có thể bị tác động trong quá trình di chuyển”.
3. **Kết luận được phê duyệt:** Chỉ xuất hiện sau bước xác minh theo thẩm quyền, ngoài phạm vi ghi nhận ban đầu.

Không thay quan sát bằng các nhãn mang tính quy kết như “tài xế làm hỏng” hoặc “người gửi đóng gói sai”. Ảnh thùng móp tại điểm nhận chứng minh hiện trạng được ghi nhận ở điểm đó, không tự chứng minh nơi phát sinh hay bên phải chịu trách nhiệm.

Chênh lệch bảng kê cũng cần cách diễn đạt thận trọng: “Bảng kê dự kiến 12 kiện, đang xác nhận đã nhận 11 kiện, còn một mã chưa đối chiếu được” khác với “đã mất một kiện”. Các nhóm tìm kiếm hoặc đối soát có thể dùng chung hồ sơ, nhưng không tạo ra bằng chứng vật lý cho món hàng chưa tìm thấy.

### Mức xử lý ban đầu

| Tình huống quan sát | Xử lý ban đầu cần quy định | Trạng thái thông tin |
|---|---|---|
| Bao bì có biến dạng nhưng nhận diện được kiện | Dừng chuyển tiếp kiện, ghi nhận, đưa tới vị trí giữ hàng phù hợp | Chưa xác minh hàng bên trong |
| Nhãn rách hoặc hai nhãn mâu thuẫn | Giữ riêng, cấp nhận diện tạm nếu cần, chờ đối chiếu | Chưa xác nhận đúng đơn/vận đơn |
| Hàng rời tại bàn chia chọn | Ghi số lượng thực thấy, vị trí và dấu nhận biết; giữ riêng | Chưa xác định nguồn sở hữu trong luồng |
| Người nhận báo bất thường trong lúc giao | Dừng phần thao tác bị ảnh hưởng, ghi hiện trạng và lựa chọn thực tế theo chính sách | Không tự ghi đã giao thành công toàn bộ |
| Thiếu một kiện theo bảng kê | Mở ghi nhận chênh lệch và đối chiếu các điểm quét; chỉ cách ly vật thể thực sự đang giữ nếu có | Chưa kết luận thất lạc |

Ngưỡng nào được đi tiếp, ai cho phép và bằng chứng nào bắt buộc phải là quy tắc đã thống nhất, không phải lựa chọn tùy ý của người xử lý. Nếu chưa có tiêu chí cho một dấu hiệu có thể ảnh hưởng hàng hóa hoặc nhận diện, hướng xử lý là giữ chờ quyết định, không mặc định “lỗi nhẹ nên bỏ qua”.

## 4. Cách ly vật lý và cách ly nghiệp vụ phải đi cùng nhau

### 4.1. Cách ly vật lý

Cách ly vật lý có nghĩa là tách kiện khỏi luồng hàng có thể tiếp tục được xử lý, tại một vị trí kiểm soát được. Một góc kho không có mã vị trí, không có người nhận giữ và không có bàn giao chưa phải là một điểm cách ly có thể quản lý.

Thông tin trên thẻ giữ hàng nên đủ để nhân viên kho nhận diện nhanh: mã kiện hoặc mã tạm, mã vụ việc, lý do giữ ngắn gọn, thời điểm đưa vào, vị trí và đầu mối giữ hàng. Không phơi bày đầy đủ số điện thoại, địa chỉ người nhận hoặc số tiền thu hộ nếu không cần cho việc giữ kiện.

Các việc cần quy định rõ:

- Chọn vị trí phù hợp với đặc tính hàng đã biết và điều kiện bảo quản sẵn có của đơn vị.
- Giữ riêng từng kiện hoặc nhóm đã được nhận diện, tránh gộp hàng rời của nhiều vụ việc vào một hộp chung.
- Ghi nhận trước và sau khi chuyển vị trí. Mỗi lần chuyển quyền giữ hàng phải có người giao, người nhận, địa điểm và thời gian.
- Bảo quản nhãn, bao bì, vật chèn và dấu niêm phong liên quan. Không vứt bỏ hoặc thay thế trước khi ghi nhận và được phép xử lý.
- Nếu cần đặt thêm lớp bao bì bảo vệ để tránh hư hỏng tiếp diễn đối với hàng thông thường, ghi rõ lý do, người thực hiện và hiện trạng trước/sau; không để lớp mới che mất nguồn gốc nhận diện.

Không trì hoãn việc dừng luồng hàng chỉ vì chưa chụp đủ ảnh. Có thể dừng ngay tại chỗ phù hợp, ghi nhận tối thiểu, chuyển có kiểm soát rồi bổ sung hồ sơ. Nếu phải di chuyển trước khi chụp được ảnh tại điểm phát hiện, ghi rõ điều đó; không dựng lại ảnh để trông như hiện trạng chưa bị tác động.

### 4.2. Cách ly nghiệp vụ

Khóa nghiệp vụ phải chặn đúng các thao tác có thể làm kiện đi tiếp hoặc làm mất dấu vết:

| Thao tác | Khi kiện đang bị giữ |
|---|---|
| Gán vào ô chia chọn xuất hàng hoặc xác nhận chất xe | Chặn, trừ luồng chuyển cách ly đã được định nghĩa riêng |
| Bàn giao cho người giao hàng để đi phát | Chặn |
| Xác nhận giao thành công cho kiện đang ở kho cách ly | Chặn và yêu cầu kiểm tra mâu thuẫn |
| Chuyển giữa hai vị trí cách ly | Cho phép theo bàn giao giữ hàng, không được hiểu là giải tỏa |
| Bổ sung ảnh, ghi nhận hoặc đối chiếu nhãn | Cho phép theo quyền |
| Mở kiện kiểm tra, đóng gói lại | Cần đúng thẩm quyền và quy trình; không phải quyền mặc định của người phát hiện |
| Nhập lại tồn có thể bán hoặc giao | Chỉ sau quyết định giải tỏa hợp lệ và xác nhận thực hiện |

Nếu hàng đã ở trên tuyến, lệnh giữ cần được gửi tới người đang thực sự giữ kiện và có xác nhận tiếp nhận. Màn hình trung tâm hiển thị “đã yêu cầu giữ” chưa đủ để khẳng định kiện đã được cách ly ngoài thực địa.

### 4.3. Đối chiếu hai phía

Cần tách ít nhất các mốc: **đã yêu cầu giữ**, **đã chặn nghiệp vụ**, **đã xác nhận vị trí cách ly**, **đã tiếp nhận quyền giữ hàng**. Chúng có thể diễn ra sát nhau nhưng không phải cùng một sự kiện.

- Hàng đã nằm khu cách ly nhưng chưa khóa hệ thống: điều phối vẫn có thể cấp lệnh lấy hàng. Cần chặn tại chỗ, thông báo người điều phối và hoàn tất khóa theo luồng dự phòng.
- Hệ thống đã khóa nhưng chưa biết hàng đang ở đâu: giữ khóa, truy vết người giữ cuối và tìm vị trí; không ghi “đã cách ly vật lý”.
- Khóa thành công một phần: hồ sơ phải chỉ rõ thành phần nào còn chưa xác nhận; không báo hoàn tất chung nếu cửa xuất hàng vẫn dùng danh sách cũ.

## 5. Luồng xử lý đầu tiên có thể đặc tả

```mermaid
flowchart TD
    A[Phát hiện dấu hiệu bất thường] --> B[Dừng luồng của kiện bị ảnh hưởng]
    B --> C[Nhận diện kiện hoặc cấp mã tạm]
    C --> D[Ghi hiện trạng và bằng chứng ban đầu]
    D --> E[Khóa nghiệp vụ và xác nhận điểm giữ]
    E --> F[Bàn giao người giữ và liên kết hồ sơ]
    F --> G[Chuyển người có thẩm quyền xác minh]
    G --> H{Có quyết định hợp lệ?}
    H -->|Chưa| I[Tiếp tục giữ và theo dõi quá hạn]
    H -->|Có| J[Thực hiện theo nhánh được duyệt và ghi nhận]
```

Sơ đồ biểu diễn các kết quả cần có, không bắt buộc nhân viên phải hoàn thành biểu mẫu dài rồi mới dừng kiện. Việc chặn luồng, nhận diện tối thiểu và giữ hàng có thể tiến hành song song khi cần, nhưng phải đối chiếu để không sót một phía.

Một trình tự tại điểm nhận kho có thể là:

1. Nhân viên nhận thấy bất thường, dừng kiện tại điểm kiểm soát; không bấm nhận bình thường cho đủ số trên bảng kê.
2. Quét mã kiện nếu đọc được, ghi điểm phát hiện, người ghi nhận và mô tả ngắn. Nếu mã chưa rõ, tạo nhận diện tạm theo quy định.
3. Tạo yêu cầu giữ, lấy mã vụ việc, lưu hiện trạng ban đầu trước các can thiệp không cần thiết.
4. Đưa kiện đến vị trí cách ly, quét vị trí và xác nhận người tiếp nhận giữ hàng. Nếu bên giao còn tại chỗ, ghi nhận tình trạng trong bàn giao; việc bên giao xác nhận hay từ chối xác nhận đều được lưu như sự kiện thực tế.
5. Liên kết bảng kê, các lần quét trước đó và bằng chứng liên quan sẵn có; không sửa ngược lịch sử quét để khớp kết quả mong muốn.
6. Thông báo đúng đầu mối kiểm tra và điều phối theo chính sách. Cập nhật ảnh hưởng tới đơn, tuyến và phần tiền liên quan, nhưng chưa tự kết luận trách nhiệm.

## 6. Bộ bằng chứng ban đầu: đủ nhận diện, đủ bối cảnh, đúng nguồn

Ảnh cận cảnh một vết rách có thể rất rõ nhưng không có nhãn hoặc mốc liên hệ thì khó biết thuộc kiện nào. Ngược lại, chỉ có ảnh nhãn không phản ánh hiện trạng bao bì. BA cần mô tả một bộ bằng chứng phù hợp, không chỉ đưa yêu cầu chung “có ảnh”.

### 6.1. Nội dung cần thu thập

| Nhóm | Nội dung cần có | Lưu ý nghiệp vụ |
|---|---|---|
| Nhận diện | Mã kiện/mã tạm, mã vụ việc; vận đơn và đơn hàng nếu đã xác minh | Không điền quan hệ chưa chắc chắn thành dữ kiện đã xác nhận |
| Hiện trạng tổng thể | Ảnh toàn kiện và mặt có dấu hiệu; mô tả hướng hoặc vùng bị ảnh hưởng | Liên kết được ảnh tổng thể với ảnh cận cảnh |
| Dấu hiệu chi tiết | Ảnh vết rách, vị trí bung dán, nhãn hoặc dấu niêm phong liên quan | Không sửa ảnh để làm dấu hiệu rõ hơn trên bản gốc |
| Bối cảnh phát hiện | Điểm kho, vị trí hoặc công đoạn, người đang giữ, lượt bàn giao liên quan | Không chỉ ghi tên kho nếu hàng đã qua nhiều điểm bên trong |
| Thời gian | Thời điểm quan sát, thời điểm tạo bản ghi và thời điểm máy chủ nhận | Ghi độ chắc chắn nếu đồng hồ thiết bị chưa tin cậy |
| Nguồn vận hành | Mã sự kiện quét, dòng bảng kê, phiên nhận hàng, chuyến hoặc tuyến liên quan | Tham chiếu đúng phiên, tránh chỉ lưu tên file có thể bị thay |
| Tác động đã thực hiện | Dừng luồng, chuyển vị trí, thêm bao bì, mở kiểm tra nếu đã được phép | Mỗi tác động có người, thời điểm, lý do và bằng chứng trước/sau phù hợp |
| Xác nhận bàn giao | Người giao, người nhận, điểm giao, tình trạng ghi nhận, ý kiến khác biệt nếu có | Không biến chữ ký nhận giữ thành đồng ý trách nhiệm bồi thường |

Số ảnh tối thiểu, yêu cầu cân hoặc đo và tài liệu bắt buộc cần được thống nhất theo loại hàng, loại dấu hiệu và điều kiện tác nghiệp. Một số ảnh đẹp không thay cho mô tả rõ; một bộ ảnh quá lớn cũng không bù được việc không biết ảnh thuộc kiện nào.

Nếu có cân hàng, lưu đơn vị, thiết bị, thời điểm và điều kiện bao gói. Chênh lệch cân chỉ là một tín hiệu khi chưa xác nhận được trọng lượng đối chiếu và độ tin cậy của phép đo. Không dùng một số cân đơn lẻ để khẳng định thiếu hàng.

### 6.2. Chưa thu được bằng chứng không có nghĩa không có bất thường

Có thể thiếu ảnh do thiết bị hết pin, không có kết nối, người giữ hàng đã chuyển vị trí hoặc camera không bao phủ điểm phát hiện. Hệ thống cần cho phép ghi rõ phần còn thiếu, lý do và người chịu trách nhiệm bổ sung, trong khi vẫn giữ khóa cần thiết.

Phân biệt hai trường hợp:

- **Chưa tải lên:** Bản gốc đã được chụp và lưu an toàn tại thiết bị được phép dùng; hồ sơ đang chờ đồng bộ.
- **Chưa được tạo hoặc không còn thu được:** Không tồn tại bằng chứng ban đầu đó. Ảnh chụp sau phải mang thời điểm thật và nhãn “bổ sung sau”, không được gắn làm ảnh ban đầu.

Không đánh dấu “đủ chứng cứ” chỉ vì trường bắt buộc có một tệp. Cần kiểm tra tệp xem được, đúng kiện, đúng loại tài liệu và gắn nguồn rõ ràng.

## 7. Giữ bản gốc và lịch sử tiếp nhận

Bảo toàn không chỉ là lưu tệp. Cần biết tệp xuất phát từ đâu và các lần tiếp cận, sao chép hoặc bổ sung có làm thay đổi cách hiểu hiện trạng hay không.

### Nguyên tắc hồ sơ

- Lưu bản gốc theo cơ chế bảo vệ của đơn vị. Bản đánh dấu vết rách, che thông tin cá nhân hoặc nén để gửi nhanh là bản dẫn xuất, liên kết về bản gốc.
- Không ghi đè ảnh cũ khi chụp lại. Không đổi thời gian chụp thành thời gian phát hiện để “đồng bộ hồ sơ”.
- Nếu ghi sai mô tả, thêm bản đính chính có lý do và người thực hiện; vẫn giữ nội dung cũ trong lịch sử phù hợp quyền truy cập.
- Tệp được thay thế do hỏng phải giữ dấu vết bản trước và lý do. Không xóa dấu vết tài liệu bất lợi cho một bên.
- Dùng mã bằng chứng ổn định. Nếu hệ thống có dấu kiểm tra toàn vẹn, xem đó là cách phát hiện thay đổi của tệp đã lưu, không phải bằng chứng rằng mô tả hoặc thời điểm ngoài thực tế chắc chắn đúng.
- Quyền xem bản gốc, tải xuống, tạo bản chia sẻ, mở kiểm tra và giải tỏa là các quyền khác nhau. Không cấp quyền rộng chỉ để một người có thể tải ảnh lên.
- Thời hạn lưu và quyền hủy theo chính sách đã được phê duyệt; hồ sơ đang được yêu cầu bảo toàn không bị xóa bởi tác vụ dọn dữ liệu định kỳ.

### Chuỗi giữ hàng và chuỗi bằng chứng là hai chuỗi liên quan

Chuỗi giữ hàng ghi ai giữ **kiện vật lý**, ở đâu, trong khoảng nào. Chuỗi tiếp nhận bằng chứng ghi ai tạo, nộp, truy cập theo yêu cầu kiểm soát, hoặc cung cấp **tài liệu** nào. Một người có thể nộp ảnh mà không còn giữ kiện; người nhận giữ kiện có thể chưa được xem toàn bộ hồ sơ.

Ví dụ nhật ký:

| Mốc | Đối tượng | Hành động | Căn cứ cần lưu |
|---|---|---|---|
| Phát hiện | Kiện K-02 | Nhân viên nhận dừng tại bàn nhận số 3 | Quan sát ban đầu, mã phiên nhận |
| Tạo bằng chứng | Ảnh E-01 đến E-04 | Chụp hiện trạng và nhãn | Người chụp, thời gian, thiết bị hoặc nguồn nếu có |
| Bàn giao giữ | Kiện K-02 | Chuyển từ bàn nhận đến ô CL-07 | Người giao, người nhận, thời gian, tình trạng |
| Tiếp nhận bằng chứng | Các ảnh trên | Đồng bộ vào hồ sơ SC-026 | Mã tệp, thời gian nhận, kết quả kiểm tra tải lên |
| Bổ sung | Ảnh E-05 | Chụp vị trí kiện trong ô CL-07 | Ghi rõ là ảnh sau di chuyển |

Khoảng trống trong chuỗi phải được nêu rõ để xác minh, không lấp bằng người chịu trách nhiệm mặc định theo ca làm việc.

## 8. Mô hình trạng thái tránh việc một lần quét xóa mất lệnh giữ

Một trường trạng thái duy nhất như `HƯ_HỎNG` thường trộn nhiều ý nghĩa. Nên phân biệt các chiều nghiệp vụ, dù giao diện có thể tổng hợp chúng thành một nhãn dễ hiểu.

| Chiều | Ví dụ giá trị | Câu hỏi trả lời |
|---|---|---|
| Tiến trình vận chuyển | Tại kho nhận, đang trung chuyển, trên tuyến, đã giao | Kiện đi đến đâu theo sự kiện đã xác nhận? |
| Tình trạng kiểm soát | Chưa giữ, yêu cầu giữ, đang giữ, đã giải tỏa | Kiện có được tiếp tục thao tác không? |
| Kết quả đánh giá hiện trạng | Chưa kiểm tra, đang xác minh, có kết luận được duyệt | Đã biết gì về hàng và bao bì? |
| Tiến trình hồ sơ | Mới mở, chờ chứng cứ, đang xử lý, đã đóng | Vụ việc đang chờ ai? |

Không để một sự kiện “đã sẵn sàng xuất kho” đến muộn tự chuyển tình trạng kiểm soát từ “đang giữ” về “chưa giữ”. Cũng không để việc đóng hồ sơ trên màn hình chăm sóc khách hàng tự mở khóa kho.

### Quy tắc chuyển trạng thái mẫu

1. Người phát hiện có quyền tạo yêu cầu giữ trong phạm vi được giao. Quyền ngăn kiện đi tiếp không đồng nghĩa quyền kết luận hay giải tỏa.
2. Muốn xác nhận cách ly vật lý phải có nhận diện, vị trí và người giữ; không dùng chỉ một ảnh để thay cho xác nhận vị trí hiện tại.
3. Muốn giải tỏa phải có người có thẩm quyền, quyết định, lý do, phạm vi kiện và đích xử lý. “Đã đủ ảnh” không phải lý do tự động giải tỏa.
4. Nếu một kiện có nhiều lý do giữ độc lập, đóng một vụ việc không được gỡ các lệnh giữ còn hiệu lực.
5. Khi giải tỏa, hệ thống chỉ cho phép luồng đã được duyệt: tiếp tục giao, chuyển kiểm tra tiếp, đóng gói lại hoặc luồng khác trong chính sách. Không phải trường hợp nào cũng quay lại hàng sẵn sàng giao.
6. Quyết định hết hiệu lực hoặc bị thay thế không được tái áp dụng do đồng bộ muộn. Lệnh thay đổi phải kiểm tra tình trạng hiện hành và phạm vi quyền tại thời điểm áp dụng.
7. Nếu có sự kiện mâu thuẫn, chẳng hạn vừa xác nhận kiện ở ô cách ly vừa nhận ePOD giao thành công, giữ dấu vết cả hai và mở xử lý xung đột; không chọn bản đến sau làm sự thật duy nhất.

Các quy tắc này giúp bảo vệ vận hành, không quyết định lỗi thuộc về ai. Hồ sơ có thể đã đủ bằng chứng ban đầu nhưng vẫn cần thời gian đánh giá tiếp.

## 9. Quét trùng, sai thứ tự và mất kết nối

### 9.1. Quét trùng

Cần phân biệt:

- Cùng một sự kiện trên thiết bị được gửi lại do chưa nhận phản hồi: chỉ ghi nhận một tác động nghiệp vụ, liên kết các lần gửi với cùng mã sự kiện.
- Hai người thực sự quét cùng kiện ở hai thời điểm: giữ cả hai lần quan sát nếu có ý nghĩa; không xóa chỉ vì trùng mã kiện.
- Hai hồ sơ đang được mở đồng thời cho cùng bất thường: cảnh báo hồ sơ đang có để liên kết hoặc hợp nhất theo quyền. Không vô tình tạo hai nghĩa vụ giữ hàng rồi chỉ giải tỏa một mà người dùng tưởng đã xong.

Tiêu chí quan trọng là “gửi lại không nhân đôi tác động”, không phải “mỗi mã kiện chỉ được có một bản ghi bất thường mãi mãi”. Nếu phát sinh bất thường mới sau một lần giải tỏa, cần vụ việc mới hoặc cơ chế liên kết được quy định rõ.

### 9.2. Sự kiện đến sai thứ tự

Lưu riêng thời điểm xảy ra được khai báo, thời điểm thiết bị ghi nhận nếu có và thời điểm hệ thống tiếp nhận. Nhật ký nên giúp người xem phân biệt chúng. Không sắp xếp toàn bộ lịch sử chỉ theo thời điểm máy chủ nhận rồi suy ra thứ tự vật lý.

Sự kiện quá khứ đến muộn có thể bổ sung lịch sử tiến trình. Nó không có quyền gỡ lệnh giữ hiện hành nếu không phải một quyết định giải tỏa hợp lệ. Nếu thời gian thiết bị lệch hoặc không rõ, đánh dấu cần xác minh; không tự sửa giờ để làm mượt sơ đồ.

### 9.3. Mất kết nối

Một thiết kế cho phép báo bất thường ngoại tuyến nhưng vẫn để kiện đi qua cửa xuất hàng ngoại tuyến là chưa hoàn chỉnh. BA phải làm rõ:

- Tại chỗ dùng cách nào để nhận diện kiện đang bị giữ và ngăn nhân sự khác chuyển tiếp?
- Ai nhận giữ và ai điều phối khi chưa gửi được thông báo điện tử?
- Thiết bị lưu những trường tối thiểu nào và có bảo vệ tệp bằng chứng trong thời gian chờ đồng bộ không?
- Khi có mạng, bản ghi nào được gửi trước để ngăn thao tác rủi ro, và người dùng biết việc khóa đã được máy chủ xác nhận bằng cách nào?
- Nếu tải ảnh thất bại nhưng bản ghi giữ đã lên thành công, trạng thái hồ sơ có hiển thị đúng “đang giữ, thiếu bằng chứng đồng bộ” không?
- Nếu thiết bị hết pin hoặc mất trước khi tải lên, người giữ hàng phải báo thiếu bằng chứng theo luồng nào?

Cơ chế dự phòng phải được phê duyệt và tập huấn. Ví dụ có thể là thẻ giữ hàng có mã, sổ bàn giao kiểm soát và điểm cách ly có người nhận. Đây không phải cho phép làm ngoài hệ thống không dấu vết: khi nhập bù phải giữ người thực hiện, thời gian thực và nguồn nhập bù, tránh tạo một lần cách ly thứ hai.

## 10. Ảnh hưởng đến chia kiện, giao một phần, ePOD và COD

Cách ly một kiện đòi hỏi tính lại khả năng tiếp tục của phần còn lại, không phải đổi hàng loạt trạng thái theo cấp đơn.

### Tại kho và điểm trung chuyển

- Kiện bị giữ không được tính vào lượng đã chất lên xe hoặc đã bàn giao chỉ vì bảng kê gốc có tên nó.
- Khi một nhóm kiện được đóng trong đơn vị chứa lớn hơn, phải ghi việc tách kiện ra và cập nhật quan hệ chứa. Không để mã túi hoặc lồng được quét như thể vẫn mang đầy đủ kiện ban đầu.
- Không tạo mã kiện mới để né khóa. Nếu đóng gói lại được phép và cần đổi mã, phải liên kết mã cũ/mới, giữ hồ sơ bằng chứng và kế thừa kiểm soát còn hiệu lực.
- Giao nhận giữa hai điểm cần phân biệt số lượng dự kiến, số lượng thực nhận, số lượng nhận có ghi chú bất thường và số lượng đang chênh lệch. Việc nhận giữ hàng bất thường không có nghĩa đã nhận “hàng nguyên vẹn”.

### Tại giao hàng

Nếu chính sách và lựa chọn hợp lệ cho phép giao một phần, ghi kết quả ở đúng kiện hoặc dòng hàng và đúng lần giao. ePOD, tức bằng chứng giao hàng điện tử, phải thể hiện thực nhận bao nhiêu, phần nào chưa giao và lý do. Chữ ký hoặc ảnh tại một lần giao không được dùng để xác nhận cả kiện đang nằm tại khu cách ly.

Nếu không được phép giao một phần, điều phối phải giữ hoặc sắp xếp lại phần còn lại theo quy tắc đã chốt. Không để hệ thống tự cho giao một phần chỉ vì còn ít nhất một kiện không bị khóa.

### Với COD

Tiền thu hộ phải dựa trên phạm vi được thu đã được phê duyệt cho lần giao thực tế, không suy từ số kiện. Hai kiện không nhất thiết có cùng giá trị. Nếu có phí, ưu đãi hoặc phân bổ giá trị đặc biệt, nguồn tính phải rõ; không chia đều tổng tiền để tự tạo tiền thu.

- Kiện bị giữ chưa giao không tự làm khoản COD của nó thành nợ của người giao hàng.
- Nếu bảng kê tuyến còn tổng COD cũ, cần cập nhật hoặc chặn thu theo mức không còn phù hợp trước khi giao phần còn lại.
- Nếu đã thu sai, giữ nguyên giao dịch thực thu và mở chênh lệch để xử lý theo thẩm quyền. Không sửa số thu thực tế cho khớp số đáng lẽ phải thu.
- Hồ sơ hàng bất thường liên kết với chênh lệch COD khi có quan hệ, nhưng không gộp hai vấn đề thành một trạng thái chung “hư hỏng, hoàn tất”.

## 11. Dữ liệu và phân công cần chốt với vận hành

### Bộ dữ liệu tối thiểu cho một ghi nhận

| Trường/nhóm | Vai trò | Kiểm tra cần có |
|---|---|---|
| Mã ghi nhận, mã sự kiện gốc | Theo dõi hồ sơ và chống tác động lặp khi gửi lại | Mã ổn định khi đồng bộ lại |
| Mã kiện hoặc mã tạm | Liên kết vật thể | Không bắt buộc bịa mã kiện gốc khi chưa biết |
| Quan hệ đơn/vận đơn/lần giao | Xác định tác động downstream | Quan hệ phải có căn cứ, lần giao chỉ có nếu thực sự liên quan |
| Loại dấu hiệu và mô tả quan sát | Phân luồng xác minh | Phân biệt quan sát với kết luận |
| Thời gian và nguồn thời gian | Dựng lại trình tự | Không dùng một trường chung cho phát hiện và đồng bộ |
| Điểm phát hiện, vị trí hiện tại | Điều phối giữ hàng | Có lịch sử khi đổi vị trí |
| Người phát hiện, người giữ | Trách nhiệm thao tác | Không tự đồng nhất hai vai trò |
| Danh mục bằng chứng | Kiểm tra mức đầy đủ | Tệp gốc, nguồn, liên kết, tình trạng tải lên |
| Tình trạng khóa và phạm vi khóa | Ngăn thao tác sai | Xác nhận hiệu lực, không chỉ lưu yêu cầu |
| Bàn giao, can thiệp đã làm | Bảo toàn chuỗi kiểm soát | Có người, thời gian, lý do |
| Người xử lý tiếp và hạn phản hồi | Tránh hàng bị bỏ quên | Hạn theo chính sách, có chuyển cấp quá hạn |
| Quyết định và phạm vi thực hiện | Điều khiển bước tiếp theo | Thẩm quyền, phiên bản còn hiệu lực, bằng chứng thực hiện |

Chỉ thu dữ liệu cá nhân cần thiết. Khi chia sẻ ảnh ra ngoài nhóm xử lý theo quy trình được phép, dùng bản phù hợp người nhận, che thông tin không cần thiết và giữ bản gốc trong phạm vi truy cập được kiểm soát.

### Phân công mẫu cần điều chỉnh theo tổ chức

| Vai trò | Trách nhiệm trong giai đoạn đầu | Không mặc nhiên có quyền |
|---|---|---|
| Người phát hiện | Dừng luồng, báo hiện trạng, tạo ghi nhận tối thiểu | Kết luận nguyên nhân hoặc tự giải tỏa |
| Người quản lý khu cách ly | Tiếp nhận, giữ đúng vị trí, ghi các lần di chuyển | Mở kiện hoặc đổi nhãn không có phê duyệt |
| Giám sát vận hành | Kiểm tra tác động tuyến/kho, xác nhận thực hiện các kiểm soát | Xóa chứng cứ để đơn giản hóa hồ sơ |
| Nhóm kiểm tra hoặc xử lý vụ việc | Đánh giá mức đủ thông tin, đề nghị kiểm tra và bước xử lý | Tự thay số lượng giao hay số tiền đã thực thu |
| Người được phân quyền ra quyết định | Phê duyệt nhánh xử lý, phạm vi giải tỏa | Bỏ qua các lệnh giữ độc lập đang có hiệu lực |
| Điều phối và đối soát COD | Điều chỉnh kế hoạch hợp lệ, đối chiếu tiền theo phần thực giao | Quy kết hư hỏng chỉ từ lệch tiền |

Một người có thể kiêm nhiệm ở đơn vị nhỏ, nhưng hành động phê duyệt và hành động thực hiện vẫn cần phân biệt trong nhật ký; mức kiểm tra chéo theo chính sách nội bộ.

## 12. Sản phẩm mẫu: một kiện bị giữ, một kiện được giao

Các dữ kiện dưới đây là ví dụ học tập độc lập, không phải quy định chung của một nhà vận chuyển.

Đơn DH-726 có hai kiện thuộc vận đơn VD-726:

| Kiện | COD đã được phân bổ và phê duyệt | Kế hoạch |
|---|---:|---|
| K-01 | 180.000 đồng | Đi tuyến T-15 |
| K-02 | 320.000 đồng | Đi tuyến T-15 |
| Tổng | 500.000 đồng | Chỉ thu theo phần thực giao hợp lệ |

Chính sách của ca này cho phép giao một phần sau khi điều phối xác nhận; phần K-01 đã được xác nhận đủ điều kiện. Không có phí phát sinh hay ưu đãi cần phân bổ lại.

### Diễn biến

| Thời điểm | Thực tế hoặc dữ liệu nhận được |
|---|---|
| 08:10 | Thiết bị chia chọn tạo sự kiện “sẵn sàng xuất kho” cho K-02, nhưng chưa đồng bộ |
| 08:12 | Nhân viên tại bàn nhận phát hiện K-02 bị móp góc và bung một đoạn băng dán; chưa mở thùng |
| 08:13 | Mất kết nối. Nhân viên gắn thẻ giữ, chuyển có bàn giao vào CL-07, ghi nhận ngoại tuyến và chụp bốn ảnh |
| 08:40 | Kết nối khôi phục. Máy chủ nhận ghi nhận giữ và xác nhận khóa K-02; ba ảnh đã lên, một ảnh đang chờ |
| 08:43 | Sự kiện “sẵn sàng xuất kho” lúc 08:10 tới máy chủ |
| 08:44 | Thiết bị gửi lại đúng ghi nhận giữ cũ do trước đó chưa nhận phản hồi |
| 09:05 | Điều phối xác nhận K-01 đi tuyến với COD 180.000 đồng; K-02 vẫn ở CL-07 |
| 11:20 | Lần giao LG-01 nhận ePOD cho K-01, người nhận nhận K-01 và trả 180.000 đồng |

### Cách đọc đúng

- Ghi nhận lúc 08:12 mô tả **bao bì bất thường**; chưa đủ để ghi “hàng bên trong hỏng”.
- Lúc 08:13 đã có cách ly vật lý theo quy trình dự phòng. Khóa trung tâm chỉ được xác nhận lúc 08:40. Hai thời điểm cần được lưu riêng.
- Hồ sơ lúc 08:40 là “đang giữ, còn một ảnh chờ đồng bộ”, không phải “không có bằng chứng” và cũng chưa phải “đủ toàn bộ bằng chứng”.
- Sự kiện tới lúc 08:43 bổ sung lịch sử trước đó, không cho phép K-02 đi tuyến. Tín hiệu sẵn sàng cũ không phải quyết định giải tỏa.
- Lần gửi lại 08:44 không tạo hồ sơ mới, không nhân đôi số kiện cách ly và không nhân đôi thông báo nghiệp vụ.
- LG-01 chỉ xác nhận đã giao K-01. Đơn được thể hiện giao một phần; K-02 chưa có kết quả giao thành công, vẫn bị giữ.
- Tổng COD thực thu là 180.000 đồng. Phần 320.000 đồng chưa thu gắn với K-02 chưa giao, không phải chênh lệch thiếu nộp của người giao hàng.

Nếu ePOD lại xác nhận cả hai kiện, hoặc bảng kê COD vẫn yêu cầu thu 500.000 đồng, đây là xung đột cần chặn hoặc đưa vào xử lý. Không tự sửa bằng chứng hay biến tiền chưa phải thu thành tiền đã thiếu.

### Sản phẩm đầu ra: bộ quy tắc và ảnh chụp trạng thái nghiệp vụ

Bộ quy tắc dưới đây cùng bảng kết quả là sản phẩm bàn giao cho kho, điều phối và đối soát của riêng ca DH-726. Hồ sơ SC-026 và các ảnh E-01 đến E-04 tiếp nối nhật ký ở mục 7; tên vai trò người giữ phải được thay bằng định danh nhân sự thực tế khi triển khai, không để tài khoản chung đại diện cho mọi lần bàn giao.

| Quy tắc | Điều kiện | Quyết định và dấu vết phải lưu |
|---|---|---|
| R-01 | Phát hiện bất thường K-02 lúc 08:12 | Mở SC-026, ghi quan sát bao bì; chưa kết luận hàng bên trong hỏng hoặc bên gây ra |
| R-02 | Ngoại tuyến lúc chuyển giữ 08:13 | Gắn nhận diện giữ, bàn giao K-02 vào CL-07; ghi người giao/nhận và giờ thực, đánh dấu khóa trung tâm chưa xác nhận |
| R-03 | Máy chủ xác nhận giữ lúc 08:40 | Chặn K-02 khỏi chất xe/giao hàng; ghi ba ảnh đã tiếp nhận, một ảnh chờ, chưa đánh dấu đủ bộ |
| R-04 | Nhận tín hiệu sẵn sàng cũ lúc 08:43 hoặc nhận lại sự kiện giữ lúc 08:44 | Bổ sung lịch sử cho tín hiệu cũ; gửi lại chỉ có một tác động giữ. Không đổi CL-07, không tạo thêm kiện hoặc hồ sơ |
| R-05 | Điều phối duyệt K-01 và LG-01 có ePOD tương ứng | K-01 giao thành công trong LG-01; chỉ thu 180.000 đồng, không áp kết quả đó cho K-02 |
| R-06 | Có yêu cầu giải tỏa, hoặc ePOD mâu thuẫn vị trí K-02 | Chỉ giải tỏa theo quyết định hợp lệ và các lệnh giữ còn hiệu lực; ePOD mâu thuẫn vào luồng kiểm tra, không tự gỡ khóa |

| Đối tượng tại 11:20 | Kết quả hoàn chỉnh của ca | Căn cứ đối chiếu |
|---|---|---|
| K-02 / SC-026 | Đang giữ tại CL-07 theo xác nhận gần nhất, chưa kiểm tra bên trong, ba ảnh đã lên/một ảnh chờ; chưa được đi tuyến | Nhật ký giữ 08:13, xác nhận khóa 08:40, bàn giao người giữ và danh mục E-01–E-04 |
| K-01 / LG-01 | Đã giao K-01, COD phải thu 180.000 đồng, thực thu 180.000 đồng, chênh lệch của lần giao bằng 0 đồng | Phê duyệt 09:05, ePOD 11:20, giao dịch thu tiền và bảng kê cùng LG-01 |
| DH-726 / VD-726 | Giao một phần; K-02 chưa giao. 320.000 đồng gắn phần chưa giao, không phải thiếu nộp của người giao hàng | Quan hệ hai kiện, phạm vi phê duyệt giao một phần và phân bổ COD đã chốt |

Ba lựa chọn thiết kế cần bảo vệ khi nghiệm thu:

1. **Khóa theo kiện và theo lý do giữ:** K-01 không bị chặn chỉ vì chung vận đơn, nhưng K-02 không được đi theo bảng kê cũ. Điều này giữ được phần giao hợp lệ mà không che bất thường.
2. **Tách thời gian xảy ra, tiếp nhận và hiệu lực:** Kho chứng minh được việc giữ tại chỗ khi chưa có mạng; sự kiện sẵn sàng cũ chỉ bổ sung lịch sử, không cạnh tranh quyền giải tỏa.
3. **Tách chứng cứ khỏi kết quả tài chính:** Thiếu một ảnh không làm vô hiệu việc giữ; ePOD và số thực thu của LG-01 mới là căn cứ đối chiếu 180.000 đồng, không lấy tổng COD của vận đơn để quy nợ.

Nhánh biên cần triển khai cùng sản phẩm: nếu ảnh còn lại không tải lên được, hồ sơ giữ cờ thiếu bằng chứng cùng người phụ trách bổ sung; nếu ảnh không còn tồn tại thì ghi rõ không thu lại được, không dựng lại ảnh ban đầu. Dù nhánh nào xảy ra, K-02 vẫn giữ cho tới quyết định đúng thẩm quyền, không vì “đã đủ ba ảnh” mà tự quay lại luồng giao.

## 13. Các tiêu chí nghiệm thu có thể kiểm tra tại kho và tuyến

| Mã | Điều kiện và thao tác | Kết quả phải quan sát được |
|---|---|---|
| AC-01 | Nhân viên tạo ghi nhận cho kiện nhận diện được, yêu cầu giữ và quét vào vị trí cách ly | Có mã hồ sơ, người giữ, vị trí, lịch sử; các thao tác xuất hàng trong phạm vi khóa bị chặn |
| AC-02 | Nhân viên gặp kiện mất nhãn, chưa xác minh được đơn | Có thể dùng mã tạm, không bắt buộc liên kết giả; khi liên kết mã thật vẫn truy được chứng cứ cũ |
| AC-03 | Cùng một sự kiện giữ được gửi lại ba lần | Chỉ một tác động giữ và một hồ sơ tương ứng; có thể tra các lần gửi, không nhân số lượng |
| AC-04 | Một sự kiện sẵn sàng xuất kho có thời điểm trước khi giữ đến sau | Lịch sử thể hiện hai mốc thời gian; kiện vẫn bị giữ, không được chất xe |
| AC-05 | Thiết bị ngoại tuyến, chỉ ba trong bốn ảnh lên sau khi có mạng | Khóa đã xác nhận vẫn có hiệu lực; ảnh thiếu có trạng thái rõ, bản gửi lại không mất ảnh đã lên |
| AC-06 | Kiện đã nằm ô cách ly nhưng chưa khóa được trung tâm | Hiển thị ngoại lệ chưa hoàn tất; cơ chế dự phòng ngăn chuyển tiếp, có đầu mối xử lý |
| AC-07 | Một người không có quyền giải tỏa thử đưa kiện về hàng sẵn sàng giao | Bị từ chối; không có thay đổi ngầm tại kho hoặc điều phối |
| AC-08 | Kiện có hai lý do giữ, một lý do được xử lý xong | Kiện vẫn bị chặn bởi lý do còn hiệu lực; giao diện cho thấy vì sao chưa được đi tiếp |
| AC-09 | Chuyển kiện giữa hai ô cách ly | Cập nhật vị trí và người giữ theo bàn giao; không đổi thành đã giải tỏa |
| AC-10 | Giao một phần theo đúng dữ kiện DH-726 | ePOD chỉ gắn K-01, COD phải thu và thực thu 180.000 đồng, K-02 vẫn bị giữ |
| AC-11 | Nhập ePOD giao thành công cho K-02 đang xác nhận ở CL-07 | Bị chặn hoặc vào luồng xung đột được kiểm soát; không tự kết thúc lệnh giữ |
| AC-12 | Người được phép đính chính mô tả hoặc tạo ảnh đã che thông tin | Giữ được bản gốc/lịch sử, biết người sửa và lý do; bản chia sẻ không thay bản gốc |
| AC-13 | Có quyết định giải tỏa nhưng kho chưa thực hiện bàn giao ra khỏi khu giữ | Phân biệt đã phê duyệt với đã thực hiện; không báo hàng đã trở lại luồng thành công |
| AC-14 | Hồ sơ nhận đủ tệp nhưng một ảnh không mở được | Không tính ảnh lỗi là bằng chứng hợp lệ; giữ trạng thái cần bổ sung và không mất khóa |

Cần nghiệm thu cùng nhân viên nhận hàng, người quản lý khu cách ly, điều phối, người giao hàng và đối soát COD. Chỉ kiểm tra màn hình trung tâm sẽ bỏ sót chuyện thẻ giữ hàng có được nhìn thấy, danh sách chất xe có được cập nhật và người tiếp nhận có thực sự ký nhận giữ kiện hay không.

## 14. Theo dõi chất lượng vận hành và bàn giao sang xác minh

Các chỉ số phù hợp giai đoạn này gồm thời gian từ phát hiện đến dừng luồng, từ yêu cầu giữ đến xác nhận khóa, tỷ lệ có vị trí/người giữ được xác nhận, số hồ sơ thiếu bằng chứng theo loại, số kiện còn lệch giữa vị trí thực và hệ thống, thời gian chờ đồng bộ và số hồ sơ quá hạn chưa có người xử lý tiếp.

Mỗi chỉ số cần định nghĩa điểm bắt đầu, điểm kết thúc và cách xử lý dữ liệu ngoại tuyến. Nếu đồng hồ thiết bị không tin cậy, phải báo hạn chế khi tính thời gian phản ứng. Không dùng riêng thời gian máy chủ nhận để khẳng định nhân viên đã chậm giữ hàng. Tỷ lệ hồ sơ đủ ảnh cao cũng không chứng minh ảnh đúng hoặc việc cách ly đã có hiệu quả.

Không đặt mục tiêu “đóng nhanh mọi vụ việc” khiến nhân viên giải tỏa trước khi đủ căn cứ. Hàng giữ lâu cần được theo dõi điều kiện bảo quản, thời hạn xử lý theo chính sách và khả năng ảnh hưởng đến hẹn giao; quá hạn là lý do chuyển cấp, không phải lý do tự động giải tỏa.

Trước khi bàn giao sang xác minh chuyên sâu, người tiếp nhận cần biết được:

- Đối tượng và phần nhận diện còn chưa chắc chắn.
- Quan sát ban đầu, các thời điểm, vị trí và chuỗi giữ hàng đã xác nhận.
- Danh mục bằng chứng gốc, phần bổ sung và phần còn thiếu hoặc không thể thu lại.
- Những can thiệp đã thực hiện đối với hàng và bao bì.
- Các lệnh giữ còn hiệu lực, người giữ hiện tại và thao tác đang bị chặn.
- Ảnh hưởng tới các kiện khác, kế hoạch giao và COD, nếu có.
- Những mâu thuẫn chưa giải quyết và đầu mối chịu trách nhiệm bước tiếp theo.

Một hồ sơ ban đầu tốt không cần đưa ra kết luận sớm. Nó phải giúp người đến sau phân biệt rõ sự thật đã quan sát, hành động đã thực hiện và điều còn cần kiểm tra, trong khi hàng hóa không bị chuyển tiếp ngoài kiểm soát.

## Lỗi thường gặp và cách sửa

1. **Dùng trạng thái “hư hỏng” thay cho mọi kiểm soát.** Người dùng không biết đã giữ thật hay chỉ mới báo. Cách sửa là tách tiến trình kiểm soát khỏi kết quả đánh giá hiện trạng.

2. **Chờ trưởng ca mới cho phép dừng kiện.** Trong thời gian chờ, kiện có thể tiếp tục trung chuyển. Cần phân quyền cho hành động ngăn luồng ban đầu trong phạm vi cho phép, còn giải tỏa và kết luận theo thẩm quyền khác.

3. **Chỉ ghi người phát hiện, không ghi người nhận giữ.** Hồ sơ đầy ảnh nhưng không ai biết hàng đang nằm ở đâu. Bắt buộc hóa mốc bàn giao quyền giữ và vị trí hiện tại.

4. **Mở thùng để “xem cho rõ” trước khi chụp hiện trạng.** Làm mất khả năng phân biệt hiện trạng ban đầu với thay đổi do kiểm tra. Tách bước bảo toàn ban đầu khỏi bước mở kiểm tra được cho phép.

5. **Gán trạng thái mới nhất theo thứ tự đồng bộ.** Một lần quét cũ có thể vô hiệu hóa lệnh giữ. Kiểm tra loại sự kiện, thẩm quyền, thời điểm và hiệu lực của lệnh thay vì chỉ lấy bản đến sau.

6. **Đồng bộ lại tạo nhiều hồ sơ hoặc nhiều kiện đang giữ.** Điều này làm sai công suất khu cách ly và khó giải tỏa. Dùng nhận diện sự kiện ổn định, phân biệt gửi lại với một quan sát mới.

7. **Chia đều COD theo số kiện.** Dẫn đến thu sai ở giao một phần. Dùng giá trị phân bổ được phê duyệt và phạm vi thực giao, có xử lý phí/ưu đãi nếu phát sinh.

8. **Đóng vụ việc là tự động mở khóa.** Một kiện có thể còn lệnh giữ khác hoặc chưa được chuyển ra đúng vị trí. Tách quyết định, hiệu lực các lệnh giữ và xác nhận thực hiện.

9. **Ghi “đã bảo toàn bằng chứng” khi mới có đường dẫn tệp.** Tệp có thể lỗi, thuộc kiện khác hoặc bản gốc đã bị ghi đè. Tiêu chí phải bao gồm khả năng xem, nguồn, liên kết và kiểm soát phiên bản phù hợp.

## Bài thực hành

Bốn bài dưới đây là các ca độc lập, xếp từ nhận diện đến thiết kế tổng hợp. Dữ liệu chỉ phục vụ học tập, áp dụng cho hàng thông thường trong phạm vi đã được phép xử lý; không cộng dồn tiền hoặc số kiện giữa các bài.

### Bài 1. Nhận diện chưa đầy đủ và số lượng lệch bảng kê

**Đầu vào:** Bảng kê BK-31 dự kiến sáu kiện K-31 đến K-36. Tại bàn nhận, nhân viên xác nhận năm kiện K-31 đến K-35; đồng thời thấy một thùng rời bị rách nhãn, chưa đọc được mã và chưa biết có thuộc BK-31 không. Thùng rời đã được dừng tại bàn nhận B-2; chưa có người nhận giữ tại khu cách ly. Chưa mở thùng và chưa có quyết định kiểm tra bên trong.

**Yêu cầu đầu ra:**

1. Viết một ghi nhận hiện trạng gồm nhận diện tạm, quan sát, vị trí và phần chưa xác minh, không tự gán thùng rời cho K-36.
2. Ghi kết quả đối chiếu bảng kê hiện tại và trạng thái cách ly nào chưa được phép xác nhận hoàn tất.
3. Liệt kê dữ liệu bàn giao tối thiểu để chuyển thùng rời vào vị trí CL-02 có kiểm soát.

### Bài 2. Gửi lại và tín hiệu xuất hàng đến muộn

**Đầu vào:** K-41 có sự kiện sẵn sàng xuất kho SX-41 xảy ra 09:00. Bất thường bao bì phát hiện 09:05; yêu cầu giữ GH-41 được máy chủ xác nhận lúc 09:06. Cũng lúc 09:06, kho đã xác nhận người giữ và vị trí CL-04. SX-41 đến máy chủ lúc 09:10. GH-41 được thiết bị gửi lại lúc 09:11 và 09:12 với đúng mã sự kiện ban đầu. Không có quyết định giải tỏa, không có quan sát bất thường mới.

**Yêu cầu đầu ra:**

1. Lập bảng kết quả áp dụng cho ba lần tiếp nhận sau 09:06, gồm tác động lên hồ sơ và quyền xuất hàng.
2. Nêu số hồ sơ giữ, số tác động giữ và vị trí hiện tại sau cùng; phân biệt số đó với số lần gửi GH-41.
3. Viết một tiêu chí nghiệm thu kiểm tra đồng thời gửi lại và cập nhật sai thứ tự.

### Bài 3. Bản gốc, ảnh bổ sung và bàn giao quyền giữ

**Đầu vào:** K-51 đang giữ tại CL-05 trong hồ sơ SC-051. Ảnh E-51 chụp lúc 10:00 ở bàn phát hiện, còn bản gốc trên thiết bị được phép dùng; mạng gián đoạn nên chưa tải lên. Lúc 10:20, người nhận giữ Mai xác nhận kiện tại CL-05 và tạo E-52. Đến 10:40, cả hai ảnh lên máy chủ, xem được và đúng kiện. Nhật ký chuyển từ người phát hiện An sang Mai thiếu thời điểm giao thực tế. Mai đề nghị thay E-51 bằng E-52 vì E-52 rõ hơn; chưa ai có quyết định mở kiện hoặc giải tỏa.

**Yêu cầu đầu ra:**

1. Lập danh mục hai ảnh với vai trò, thời điểm tạo/tiếp nhận và quan hệ bản gốc/bổ sung.
2. Quyết định đề nghị thay ảnh; nêu cách xử lý khoảng trống bàn giao mà không tự điền giờ 10:20 làm giờ giao thực tế.
3. Xác định trạng thái giữ và bước xử lý tiếp theo, phân biệt đủ tệp đã tải với đủ chuỗi bằng chứng.

### Bài 4. Tổng hợp giao một phần, COD và chuyển kiểm tra

**Đầu vào:** Ca DH-726 ở sản phẩm mẫu có VD-726 gồm K-01 phân bổ COD 180.000 đồng và K-02 phân bổ 320.000 đồng. Chính sách cho phép giao một phần đã được điều phối duyệt; không có phí hoặc ưu đãi phân bổ lại. K-01 đã giao trong LG-01, ePOD chỉ xác nhận K-01, thực thu 180.000 đồng. K-02 vẫn giữ tại CL-07, chưa mở thùng, hồ sơ có bốn ảnh chụp 08:13 trong đó một ảnh đang chờ đồng bộ. Cuối ca có thêm dữ kiện:

1. Ảnh thứ tư đã tải lên lúc 12:00, đúng là ảnh đã chụp tại 08:13.
2. Một nhân viên chụp thêm ảnh tại CL-07 lúc 12:10 và muốn thay ảnh mờ ban đầu bằng ảnh mới cho hồ sơ “gọn hơn”.
3. Bảng kê đối soát vẫn ghi tổng dự kiến 500.000 đồng và thực thu 180.000 đồng, rồi tự gắn “thiếu thu 320.000 đồng” cho người giao hàng.
4. Người phụ trách đã duyệt cho K-02 đi kiểm tra có mở thùng tại bàn kiểm tra chuyên trách; chưa có quyết định tiếp tục giao.

**Yêu cầu đầu ra:**

1. Xác định trạng thái bằng chứng, trạng thái giữ hàng và kết quả giao của từng kiện sau các thông tin mới.
2. Nêu thay đổi được phép và thay đổi phải từ chối hoặc chuyển xử lý, bao gồm cách đối soát COD đúng phạm vi.
3. Liệt kê các bản ghi bàn giao cần có trước khi K-02 rời CL-07.
4. Viết hai tiêu chí nghiệm thu bổ sung cho việc đối soát và chuyển đến bàn kiểm tra.

<details>
<summary>Đáp án gợi ý cho Bài 1–4</summary>

### Đáp án Bài 1

1. Có thể cấp mã tạm TMP-31, ghi “thùng rời rách nhãn, chưa xác định mã gốc và quan hệ BK-31; chưa mở”, vị trí B-2, định danh người phát hiện, thời điểm quan sát và nguồn ghi nhận. TMP-31 là mã của vật thể đang giữ, không phải bằng chứng rằng nó là K-36.
2. BK-31 có năm mã đã xác nhận nhận và K-36 chưa đối chiếu được. Thùng TMP-31 theo dõi riêng; chưa kết luận thiếu mất K-36, cũng chưa tính TMP-31 như kiện thứ sáu của bảng kê. Hiện chỉ xác nhận dừng tại B-2; chưa được ghi đã bàn giao người giữ tại CL-02 hoặc đã khóa trung tâm nếu chưa có xác nhận tương ứng.
3. Cần mã tạm/vụ việc, tình trạng và ảnh nguồn phù hợp trước/sau chuyển, vị trí đi B-2/đến CL-02, người giao/nhận, giờ thực và xác nhận tiếp nhận. Liên kết yêu cầu khóa và kết quả khóa; nếu chưa có mạng, dùng cơ chế dự phòng được duyệt rồi đối chiếu khi đồng bộ. Như vậy vật thể không rời bàn nhận mà mất người chịu trách nhiệm giữ.

### Đáp án Bài 2

1. Kết quả xử lý:

| Lúc nhận | Bản ghi | Tác động hồ sơ | Quyền xuất hàng |
|---|---|---|---|
| 09:10 | SX-41 xảy ra 09:00 | Bổ sung lịch sử sẵn sàng trước bất thường, giữ riêng giờ nhận | Vẫn chặn vì GH-41 chưa được giải tỏa |
| 09:11 | GH-41 gửi lại lần hai | Ghi dấu vết nhận lại, tham chiếu hồ sơ hiện hữu | Không đổi, không tạo thêm lệnh giữ |
| 09:12 | GH-41 gửi lại lần ba | Tiếp tục nhận diện cùng sự kiện, không nhân thông báo tác nghiệp | Vẫn chặn |

2. Một hồ sơ tương ứng GH-41, một tác động giữ, ba lần gửi GH-41 tính cả lần được nhận lúc 09:06; vị trí gần nhất đã xác nhận là CL-04 với người giữ. Số lần gửi không phải số kiện hoặc số bất thường mới, vì mã sự kiện và nội dung vẫn là cùng lần ghi nhận.
3. **Cho trước** GH-41 còn hiệu lực và K-41 ở CL-04, **khi** nhận SX-41 cũ rồi nhận lại GH-41 hai lần, **thì** lịch sử tra được giờ xảy ra/giờ nhận, chỉ có một hồ sơ và một tác động giữ, thử chất xe bị chặn. Tiêu chí kiểm cả dữ liệu lẫn tác động thực lên cửa xuất, không chỉ kiểm nhãn trạng thái.

### Đáp án Bài 3

1. Danh mục phù hợp:

| Ảnh | Vai trò | Giờ tạo | Giờ máy chủ nhận | Cách lưu |
|---|---|---|---|---|
| E-51 | Hiện trạng tại bàn phát hiện | 10:00 | 10:40 | Giữ bản gốc, nguồn thiết bị/người tạo; không đổi thành ảnh CL-05 |
| E-52 | Bổ sung sau khi chuyển, xác nhận hiện trạng CL-05 | 10:20 | 10:40 | Giữ bản gốc riêng, liên kết cùng K-51/SC-051; không thay bằng chứng ban đầu |

2. Từ chối ghi đè/xóa E-51. Có thể dùng E-52 làm ảnh hiển thị bổ sung với nhãn thời điểm rõ ràng và vẫn truy được E-51. Khoảng trống giờ giao phải được đánh dấu chưa xác minh, giao đầu mối đối chiếu với An/Mai và nhật ký được phép truy cập; nếu đính chính thì lưu nguồn, người bổ sung, thời điểm bổ sung và mức chắc chắn. Giờ Mai xác nhận vị trí 10:20 không tự chứng minh đúng giờ An giao kiện.
3. K-51 vẫn đang giữ tại CL-05 theo xác nhận gần nhất, chưa được mở hoặc giải tỏa. Hai tệp đã tải đủ và xem được nhưng chuỗi bàn giao còn thiếu thông tin; chuyển người xử lý xác minh khoảng trống và theo dõi phản hồi. Sự thiếu này phải hiển thị, không được lấp bằng số giờ giả để báo hồ sơ hoàn chỉnh.

### Đáp án Bài 4

1. **Trạng thái sau cập nhật:** Ảnh thứ tư được ghi thời điểm tạo ban đầu 08:13 và thời điểm tiếp nhận 12:00, không đổi cả hai thành 12:00 hoặc 08:13. Có thể đánh dấu hoàn tất phần tải lên sau khi xác nhận xem được và đúng kiện; điều này không tự giải tỏa K-02. K-01 vẫn là đã giao trong LG-01 với 180.000 đồng thực thu. K-02 chưa giao, vẫn thuộc kiểm soát giữ hàng và chỉ được cho phép chuyển đến bàn kiểm tra, không phải được trở lại tuyến.
2. **Thay đổi được phép và bị từ chối:** Ảnh 12:10 là bổ sung sau, có thể hỗ trợ mô tả vị trí hoặc hiện trạng lúc đó. Nó không thay thế bằng cách xóa bản gốc mờ. Nếu ảnh mờ không đủ mục đích, hồ sơ ghi nhận hạn chế và bổ sung có nguồn rõ ràng. Khoản 320.000 đồng chưa đến hạn thu theo phạm vi giao này không nên được phân loại là thiếu thu của người giao hàng. Cần đối chiếu lại phạm vi COD phải thu đã được phê duyệt, giữ nguyên sự kiện thực thu và sửa cách phân loại có lịch sử; chênh lệch LG-01 là 180.000 − 180.000 = 0 đồng, không phải 500.000 − 180.000 đồng.
3. **Bàn giao trước khi chuyển kiểm tra:** Việc chuyển K-02 cần quyết định đúng phạm vi, người giao, người nhận tại bàn kiểm tra, vị trí đi/đến, thời gian và hiện trạng khi bàn giao. Nếu cần ghi nhận mở thùng, ghi theo quy trình được phê duyệt, giữ liên kết bao bì và bằng chứng trước/sau. Chuyển vị trí không làm mất lệnh giữ; sau kiểm tra phải có bước quyết định riêng cho hướng đi tiếp. Cần phân biệt lệnh cho phép chuyển với xác nhận người nhận đã thực sự tiếp nhận kiện.
4. **Hai tiêu chí nghiệm thu bổ sung:**
   - **Cho trước** đơn được giao một phần hợp lệ, **khi** đối soát LG-01, **thì** hệ thống so thực thu với COD phải thu 180.000 đồng của lần giao đó; phần 320.000 đồng của kiện chưa giao hiển thị tách biệt, không tự ghi nợ cho nhân viên. Tiêu chí này ngăn tổng dự kiến cấp đơn bị hiểu nhầm thành nghĩa vụ thu của lần giao.
   - **Cho trước** có phê duyệt chuyển kiểm tra nhưng chưa có phê duyệt tiếp tục giao, **khi** bàn giao K-02, **thì** hệ thống cho phép chuyển vào vị trí kiểm tra được chỉ định, vẫn chặn chất xe và vẫn truy được người đang giữ kiện. Tiêu chí này chứng minh việc đổi vị trí không bị dùng như một lần giải tỏa.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao việc ký nhận giữ một thùng móp không đồng nghĩa đồng ý chịu trách nhiệm bồi thường?
2. Phân biệt một kiện đã vào khu cách ly với một kiện đã bị khóa nghiệp vụ. Chỉ có một trong hai thì rủi ro gì?
3. Nếu cùng một kiện có hai lần quan sát độc lập nhưng mã kiện giống nhau, có nên xóa một lần như quét trùng không? Vì sao?
4. Vì sao lưu được dấu kiểm tra toàn vẹn của ảnh vẫn chưa chứng minh mô tả hiện trạng và giờ phát hiện ngoài thực tế là đúng?
5. Điều gì xảy ra nếu đóng hồ sơ SC-A khi kiện vẫn có lệnh giữ hiệu lực từ SC-B?
6. Một bảng kê dự kiến 12 kiện nhưng mới xác nhận 11 mã cho phép kết luận điều gì, và chưa cho phép kết luận điều gì?

<details>
<summary>Đáp án gợi ý cho Câu hỏi 1–6</summary>

1. Chữ ký nhận giữ xác nhận việc tiếp nhận vật thể và ghi chú hiện trạng trong phạm vi bàn giao. Nguyên nhân, nơi phát sinh và trách nhiệm bồi thường cần xác minh cùng quyết định đúng thẩm quyền; chỉ nhìn vỏ thùng ở điểm nhận chưa đủ căn cứ quy kết.
2. Cách ly vật lý xác nhận kiện ở điểm giữ có người chịu trách nhiệm; khóa nghiệp vụ chặn những lệnh có thể cho kiện đi tiếp. Nếu chỉ có hàng nằm riêng, danh sách lấy hàng vẫn có thể gọi kiện; nếu chỉ khóa hệ thống, chưa biết hàng đang đâu thì chưa bảo đảm ngoài thực địa đã dừng.
3. Không. Hai quan sát thực sự có thể phản ánh hai mốc hoặc hai góc nhìn cần giữ; chỉ cùng một mã sự kiện gửi lại mới được triệt tác động lặp. Mã kiện giống nhau không đủ để kết luận bản ghi thừa.
4. Dấu kiểm tra hỗ trợ phát hiện thay đổi của tệp so với bản đã ghi nhận, không xác nhận ảnh chụp đúng vật thể hoặc người tạo ghi đúng thời gian. Vẫn cần nguồn, liên kết kiện, bối cảnh và nhật ký tiếp nhận.
5. Kiện vẫn bị chặn bởi SC-B. Đóng một hồ sơ không vô hiệu các lý do giữ độc lập; hệ thống phải chỉ ra lệnh còn hiệu lực thay vì hiển thị đã giải tỏa toàn bộ.
6. Chỉ được ghi chênh lệch đối chiếu: một mã dự kiến chưa xác nhận nhận. Chưa được kết luận đã thất lạc hoặc người giữ trước làm mất, vì còn khả năng sai bảng kê, nhận diện chưa đủ hoặc sự kiện chưa đồng bộ cần kiểm tra.

</details>

## Checklist nghiệm thu

- [ ] Nhận diện đúng kiện/mã tạm; quan hệ đơn, vận đơn và lần giao được liên kết bằng căn cứ, không tự điền mã gần giống.
- [ ] Ghi nhận phân biệt quan sát, giả thuyết và kết luận; không dùng ảnh bao bì để tự khẳng định hư hỏng bên trong hoặc trách nhiệm.
- [ ] Từng kiện đang giữ có vị trí hiện tại, người nhận giữ và lịch sử bàn giao; khoảng trống được đánh dấu và giao đầu mối xử lý.
- [ ] Thử xuất hàng và giao thành công đối với kiện đang giữ cho kết quả bị chặn hoặc vào luồng xung đột được kiểm soát, không tự gỡ khóa.
- [ ] Gửi lại cùng mã sự kiện không tăng số hồ sơ, số kiện, tác động giữ hoặc thông báo tác nghiệp; vẫn giữ dấu vết tiếp nhận.
- [ ] Sự kiện sẵn sàng cũ đến muộn chỉ bổ sung lịch sử, không thắng lệnh giữ còn hiệu lực; giờ xảy ra và giờ tiếp nhận hiển thị riêng.
- [ ] Khi mất mạng, cơ chế dừng tại chỗ và bàn giao dự phòng có hiệu lực; sau nối mạng đối chiếu được khóa trung tâm với vị trí/người giữ thực tế.
- [ ] Bằng chứng có nguồn, liên kết đúng kiện, tệp mở được; ảnh bổ sung/bản che thông tin không ghi đè bản gốc và thiếu ảnh có trạng thái rõ.
- [ ] Chuyển kiểm tra, mở kiện hoặc giải tỏa kiểm tra đúng quyền, quyết định và phạm vi; một lệnh hết hiệu lực không gỡ lệnh giữ độc lập còn hiệu lực.
- [ ] Với giao một phần, ePOD chỉ xác nhận phần thực nhận; COD phải thu theo phân bổ được duyệt, đối chiếu với thực thu của đúng lần giao và giữ nguyên giao dịch gốc khi có lệch.
- [ ] Hồ sơ có người xử lý tiếp, hạn theo chính sách, đường chuyển cấp và kiểm soát truy cập/lưu giữ; quá hạn không tự giải tỏa hoặc xóa bằng chứng cần bảo toàn.

## Tài liệu tham khảo

1. [GS1 EPCIS Standard](https://ref.gs1.org/standards/epcis/). Tra cứu mô hình sự kiện truy xuất hàng hóa, đối tượng, vị trí và bối cảnh; đặc biệt phân biệt thời điểm sự kiện với thời điểm kho dữ liệu tiếp nhận khi đồng bộ muộn.
2. [GS1 Global Traceability Standard](https://ref.gs1.org/standards/global-traceability/). Tra cứu cách xác định sự kiện truy vết và dữ liệu cần gắn với các điểm nhận, đóng gói, giao và chuyển giữ để không đứt liên kết vật thể qua bàn giao.
3. [NIST SP 800-86 — Guide to Integrating Forensic Techniques into Incident Response](https://csrc.nist.gov/pubs/sp/800/86/final). Tra cứu phần thu thập và bảo toàn dữ liệu số để tham khảo việc giữ nguồn tệp, bản gốc và lịch sử tiếp nhận ảnh/nhật ký. Chỉ vận dụng nguyên tắc quản lý dữ liệu vào hồ sơ logistics được phép truy cập; đây không phải quy trình xử lý kiện vật lý hoặc kết luận trách nhiệm pháp lý.

Các nguồn cung cấp khung tham chiếu, không thay thế chính sách cách ly, quyền mở kiện, thời hạn lưu giữ và quy tắc COD của đơn vị. Bộ quy tắc cùng số liệu trong bài là ví dụ thiết kế cho hàng thông thường, không phải yêu cầu bắt buộc do các tiêu chuẩn trên đặt ra cho mọi doanh nghiệp.
