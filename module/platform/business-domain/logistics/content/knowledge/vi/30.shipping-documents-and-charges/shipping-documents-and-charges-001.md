# Bộ chứng từ đi cùng hàng ở từng chặng vận hành

> **Trọng tâm bài học:** Nối nhãn kiện, bảng kê bàn giao, bằng chứng giao hàng và chứng từ COD để truy được hàng, bên giữ và tiền qua từng chặng. **Nguyên tắc cốt lõi:** Chỉ chuyển trạng thái theo phạm vi đã được xác nhận bằng chứng từ hợp lệ; danh sách dự kiến, một lần quét hoặc một khoản nộp tiền không thay thế bằng chứng thực nhận tương ứng.

## Mục tiêu học tập

- Phân biệt phạm vi chứng từ của đơn hàng, kiện hàng, vận đơn và lần giao trong một luồng nhiều kiện.
- Lập ma trận chứng từ đầu vào, xác nhận đầu ra và điều kiện chuyển trách nhiệm ở từng chặng.
- Đặc tả quy tắc giao một phần và tính riêng COD chưa thu với tiền nhân viên đã thu nhưng chưa nộp.
- Kiểm chứng nhật ký quét, POD và bảng kê COD khi quét trùng, nhận dữ liệu sai thứ tự hoặc đồng bộ sau mất kết nối.
- Viết tiêu chí nghiệm thu bảo toàn phiên bản, bằng chứng gốc và phạm vi chia sẻ khi sửa chứng từ hoặc xử lý chênh lệch.

## 1. Chứng từ phải trả lời được câu hỏi nào?

Một kiện hàng đi từ người gửi đến người nhận thường qua nhiều người giữ hàng, nhiều kho và nhiều lần cập nhật hệ thống. Nếu chỉ có mã vận đơn và trạng thái “đang giao”, doanh nghiệp chưa trả lời được: kiện nào đã được nhận, ai đang giữ, đã bàn giao theo bảng kê nào, khách thực nhận phần nào và bao nhiêu tiền phải được nộp lại.

Trong phân tích nghiệp vụ logistics, bộ chứng từ cần nối được ba dòng vận hành:

- **Dòng hàng:** nhận hàng, đóng kiện, xuất kho, trung chuyển, giao hoặc hoàn.
- **Dòng trách nhiệm:** bên nào giao, bên nào nhận, xác nhận phạm vi nào và còn ngoại lệ nào chưa xử lý.
- **Dòng tiền:** khoản nào dự kiến thu, thực tế đã thu, đã nộp và đã đối soát.

“Đi cùng hàng” không có nghĩa là phải in mọi chứng từ và bỏ vào kiện. Chứng từ có thể đi cùng dưới dạng giấy, nhãn mã vạch hoặc bản điện tử truy xuất được từ mã kiện. Điều quan trọng là người xử lý tại chặng tiếp theo nhận đúng thông tin cần thiết và truy được căn cứ của lần bàn giao trước.

Bài học sử dụng luồng hàng hóa thông thường, không nguy hiểm, với các bản ghi được phép sử dụng và minh bạch giữa các bên có trách nhiệm. Tên chứng từ là tên nghiệp vụ tham chiếu; mỗi doanh nghiệp có thể dùng biểu mẫu khác. Những lựa chọn như cho phép giao một phần, thời hạn cập nhật bằng chứng hay cách phân bổ COD phải được xác nhận theo dịch vụ và thỏa thuận thực tế, không được mặc định thành quy định chung. Các ví dụ không xác định nghĩa vụ pháp lý, thuế hay bộ hồ sơ cho hàng đặc thù hoặc xuất nhập khẩu.

## 2. Phân biệt đối tượng trước khi lập bộ chứng từ

### 2.1. Đơn hàng, kiện hàng, vận đơn và lần giao

| Đối tượng | Ý nghĩa trong vận hành | Câu hỏi chứng từ phải trả lời |
|---|---|---|
| Đơn hàng | Yêu cầu mua bán hoặc yêu cầu thực hiện đơn của chủ hàng | Khách đặt gì, số lượng bao nhiêu, bên nào được quyền thay đổi? |
| Kiện hàng | Đơn vị vật lý được đóng gói, gắn định danh và bàn giao | Kiện nào đang ở đâu, ai giữ, tình trạng bao bì thế nào? |
| Vận đơn | Hồ sơ yêu cầu vận chuyển theo phạm vi dịch vụ đã chọn | Chở từ đâu đến đâu, gồm những kiện nào, bên nào trả cước, cần thu hộ gì? |
| Lần giao | Một lần nhân viên thực hiện việc giao đến người nhận | Lần này đã mang đi kiện nào, giao được kiện nào, có bằng chứng và thu tiền gì? |

Một đơn hàng có thể được tách thành nhiều vận đơn; một vận đơn có thể có nhiều kiện nếu dịch vụ hỗ trợ. Một vận đơn cũng có thể cần nhiều lần giao. Vì vậy:

- Không lấy mã đơn hàng làm khóa duy nhất cho mọi biên bản giao nhận.
- Không suy ra “đã giao toàn bộ” chỉ vì có một bằng chứng giao hàng của một kiện.
- Không coi lần giao mới là một đơn hàng mới hoặc là một khoản COD mới.
- Không coi đổi nhãn là đã tạo ra một kiện vật lý khác. Nếu thực sự tách hoặc gộp kiện, phải lưu quan hệ kiện trước và sau cùng biên bản xử lý.

Trong mô hình minh họa của bài, một mã kiện chỉ thuộc một vận đơn đang có hiệu lực tại một thời điểm. Nếu hệ thống thực tế cho phép chuyển kiện giữa các yêu cầu vận chuyển, BA phải xác định thao tác chuyển, người phê duyệt và dấu vết liên kết, thay vì âm thầm sửa mã vận đơn trên lịch sử cũ.

### 2.2. Chứng từ không thay thế lẫn nhau

| Chứng từ hoặc bản ghi | Chứng minh được điều gì? | Không tự chứng minh được điều gì? |
|---|---|---|
| Nhãn kiện | Định danh và thông tin định tuyến của kiện theo phiên bản nhãn | Bên nhận đã nhận kiện hoặc đã kiểm đủ hàng bên trong |
| Phiếu đóng gói | Nội dung dự kiến hoặc đã xác nhận đóng trong từng kiện | Người mua đã nhận, hoặc tiền đã được thu |
| Bảng kê bàn giao | Danh sách dự kiến được chuyển giữa các bên | Tất cả các kiện trên danh sách đã được nhận thực tế |
| Xác nhận nhận bàn giao | Phạm vi bên nhận đã chấp nhận và ngoại lệ ghi kèm | Nội dung bên trong kiện nguyên niêm phong đã được kiểm đếm |
| Nhật ký quét mã | Mã nào được thiết bị ghi nhận tại một sự kiện | Một ảnh quét đơn lẻ không mặc nhiên là bằng chứng giao hàng hay bàn giao hợp lệ |
| Bằng chứng giao hàng, thường gọi POD | Người nhận đã chấp nhận phần hàng nào theo hình thức bằng chứng được quy định | COD đã được nộp cho đơn vị vận chuyển hoặc chuyển cho chủ hàng |
| Biên nhận thu hộ | Khoản đã thu gắn với nghĩa vụ thu hộ xác định | Hàng đã nhập hoàn hoặc tiền đã đối soát xong |
| Hóa đơn bán hàng hoặc hóa đơn cước | Giao dịch mua bán hoặc khoản dịch vụ được lập hóa đơn | Quyền giữ hàng đã chuyển tại một lần bàn giao cụ thể |

Một chứng từ có thể chứa nhiều xác nhận, nhưng từng xác nhận vẫn cần phạm vi rõ ràng. Ví dụ, phiếu bàn giao vừa ghi “nhận 12 kiện”, vừa ghi “bao bì ngoài nguyên vẹn”; đó không phải là xác nhận đã mở và kiểm đủ từng sản phẩm.

## 3. Bộ chứng từ nhìn theo từng chặng

Sơ đồ dưới đây thể hiện các điểm cần nối bằng chứng từ, không quy định mọi đơn vị phải có đúng số lượng biểu mẫu như nhau.

```mermaid
flowchart TD
    A["Chủ hàng: yêu cầu vận chuyển và danh sách kiện"] --> B["Đóng gói: phiếu đóng gói và nhãn kiện"]
    B --> C["Điểm nhận: xác nhận kiện thực nhận"]
    C --> D["Trung chuyển: bảng kê và xác nhận bàn giao"]
    D --> E["Kho phát: bảng kê tuyến và người nhận giữ"]
    E --> F["Lần giao: POD theo kiện và biên nhận COD"]
    F -->|Phần đã giao| G["Đối soát: ghép khoản thu với khoản nộp"]
    F -->|Phần chưa giao| H["Kho phát: xác nhận nhận lại"]
    H -->|Duyệt giao tiếp| E
    H -->|Có quyết định hoàn| I["Luồng hoàn: bảng kê và bàn giao chiều về"]
    I --> J["Người gửi: xác nhận nhận hoàn"]
    G --> K["Xác nhận đối soát hoặc mở hồ sơ chênh lệch"]
```

Hai nhánh sau lần giao được theo dõi riêng: nhận lại hàng chưa giao không đóng khoản tiền chưa nộp; nộp đủ tiền cũng không chứng minh đã hoàn phần hàng còn lại.

### 3.1. Ma trận tối thiểu để phân tích

| Chặng | Bộ hồ sơ đầu vào | Bằng chứng cần sinh hoặc bổ sung | Điều kiện trước khi chặng sau nhận |
|---|---|---|---|
| Tiếp nhận yêu cầu | Đơn/yêu cầu vận chuyển, dữ liệu người gửi và người nhận, nội dung khai báo cần thiết | Mã vận đơn, danh sách kiện dự kiến, chỉ dẫn dịch vụ đã chấp nhận | Biết rõ phạm vi vận chuyển, số kiện dự kiến và nghĩa vụ COD |
| Soạn hàng, đóng kiện | Lệnh soạn, danh sách hàng, chỉ dẫn đóng gói | Kết quả đóng gói theo kiện, nhãn kiện, khối lượng/kích thước nếu dùng để vận hành hoặc tính cước | Kiện vật lý khớp nhãn và hồ sơ đóng gói |
| Nhận từ người gửi / xuất kho | Danh sách kiện sẵn sàng, bảng kê giao | Xác nhận giao và nhận thực tế; biên bản thiếu, thừa, hư hỏng khi có | Chốt phạm vi nhận, bên giữ tiếp theo và các ngoại lệ |
| Trung chuyển | Bảng kê chuyến, thông tin bao/túi/lồng nếu có | Bản ghi nhập, xuất, đổi đơn vị chứa và xác nhận bàn giao | Truy được từng kiện hoặc quan hệ chứa hợp lệ; chưa che mất kiện lệch |
| Giao cho nhân viên giao | Bảng kê tuyến, thông tin liên hệ cần dùng, chỉ dẫn COD hiện hành | Xác nhận nhận tuyến và số kiện thực nhận | Nhân viên biết mình nhận gì, phải giao và thu gì |
| Giao cho người nhận | Kiện thực mang theo, thông tin lần giao, chỉ dẫn giao một phần | POD, kết quả từng kiện, lý do chưa giao, biên nhận thu hộ | Không kết thúc giao khi thiếu bằng chứng bắt buộc hoặc chưa rõ phần còn lại |
| Kết ca, đối soát | Kết quả giao, bản ghi thu, bàn giao hàng tồn tuyến | Bảng kê COD, chứng từ nộp tiền, biên bản chênh lệch, xác nhận hàng nhận lại | Tách rõ hàng chưa giao, tiền chưa nộp và khoản đang tranh chấp |
| Hoàn người gửi | Quyết định hoàn, danh sách kiện hoàn, lý do và chỉ dẫn | Bảng kê hoàn, bàn giao trên đường về, xác nhận nhận hoàn/kiểm tra | Đóng hoàn theo bằng chứng thực nhận, không chỉ theo lệnh hoàn |

Không phải chặng nào cũng tạo mới vận đơn. Phần lớn chặng trung chuyển sử dụng cùng định danh kiện và bổ sung chứng từ bàn giao. Tạo vận đơn khác chỉ để vượt qua lỗi thiếu hồ sơ có thể làm đứt lịch sử và tạo trùng nghĩa vụ thu hộ.

## 4. Phân tích bộ chứng từ chi tiết theo công việc

### 4.1. Tiếp nhận: chốt yêu cầu trước khi chốt thực nhận

Ở thời điểm chủ hàng đăng ký vận chuyển, số kiện có thể mới là dự kiến. BA cần tách các mốc: đã nhận yêu cầu, đã tạo nhãn và đã nhận hàng vật lý. In nhãn thành công không được tự chuyển vận đơn thành “đã lấy hàng”.

Thông tin cần xác định gồm:

- Mã tham chiếu của chủ hàng, mã đơn và mã vận đơn.
- Điểm lấy, điểm giao, đầu mối liên hệ cần thiết và bên trả cước.
- Danh sách kiện dự kiến; cách bổ sung kiện phát sinh và cách hủy kiện chưa bàn giao.
- Khoản COD, đơn vị tiền tệ, nguồn chỉ dẫn thu hộ và người có quyền thay đổi.
- Điều kiện giao: được giao từng kiện hay phải giao đủ bộ, ai có quyền xác nhận thay, cần loại bằng chứng nào.
- Tài liệu bổ sung nào thực sự cần cho loại dịch vụ. Không tự yêu cầu sao chụp thông tin cá nhân không phục vụ vận hành.

Nếu người gửi khai ba kiện nhưng chỉ giao hai, hồ sơ nhận hàng phải ghi thực nhận hai và thiếu một. Việc xử lý vận đơn thiếu kiện có thể là chờ đủ, cho đi trước hoặc từ chối tiếp nhận theo chính sách; đó là quyết định nghiệp vụ riêng, không được giải quyết bằng việc sửa lùi số dự kiến để xóa chênh lệch.

### 4.2. Kho soạn và đóng gói: biết hàng nào nằm trong kiện nào

Lệnh soạn hướng dẫn lấy hàng; phiếu đóng gói xác nhận cách hàng được chia vào kiện. Hai tài liệu phục vụ hai thời điểm khác nhau. Nếu kho đóng khác phương án dự kiến, quan hệ hàng–kiện phải được cập nhật có kiểm soát trước khi bàn giao.

Các điểm BA cần làm rõ:

1. Phiếu đóng gói ghi theo mặt hàng, số lượng, đơn vị đếm và mã kiện; không chỉ ghi tổng số món của cả đơn.
2. Nhãn kiện gắn đúng kiện vật lý; nếu nhãn rách, việc in lại giữ liên kết với nhãn cũ và tránh để hai kiện khác nhau dùng cùng một mã.
3. Số đo do bên gửi khai và số đo kho xác nhận phải có nguồn, thời điểm và đơn vị. Nếu liên quan tính cước, cần biết phiên bản nào được dùng và cách xử lý bất đồng.
4. Nếu mở kiện hoặc đóng lại, lưu lý do, người thực hiện, kết quả và nhãn/niêm phong mới khi có. Không giữ nguyên trạng thái “nguyên niêm phong từ đầu” sau khi đã mở.

Với kiện niêm phong không được phép mở, kho vận chuyển chỉ xác nhận những gì mình có thể kiểm tra: số kiện, định danh, khối lượng nếu đo và tình trạng bao bì ngoài. Nội dung bên trong vẫn là thông tin chủ hàng khai hoặc được xác nhận ở công đoạn đóng gói có thẩm quyền.

### 4.3. Bàn giao: phân biệt danh sách dự kiến và danh sách đã chấp nhận

Bảng kê cần có mã, phiên bản, bên giao, bên nhận, điểm giao nhận, thời điểm và danh sách kiện. Với mỗi kiện nên xác định được kết quả nhận, không chỉ có một chữ ký cuối trang.

Một quy trình bàn giao thường có ba bước:

- **Chuẩn bị:** bên giao lập bảng kê dự kiến.
- **Kiểm nhận:** bên nhận quét/đếm, ghi thiếu, thừa, hư hỏng hoặc nhãn không đọc được.
- **Chốt:** xác nhận tập kiện đã nhận và các dòng chưa nhận; hệ thống ghi chuyển trách nhiệm theo quy tắc đã thống nhất.

Nếu bảng kê có 50 kiện nhưng chỉ xác nhận được 49, không được mặc định nhận đủ 50. Đồng thời cũng không nhất thiết khóa 49 kiện hợp lệ nếu quy trình cho phép nhận có ngoại lệ. Yêu cầu cần nói rõ có cho phép nhận một phần bảng kê hay không, ai xử lý dòng còn thiếu và bảng kê được đóng trong tình trạng nào.

Chữ ký, xác nhận điện tử hay quét theo lô phải có nghĩa nghiệp vụ rõ: xác nhận toàn bộ danh sách nào, ở phiên bản nào và có loại trừ ngoại lệ không. Một nút “nhận tất cả” không được biến thành cách bỏ qua kiểm nhận mà không có căn cứ.

### 4.4. Trung chuyển: giữ quan hệ kiện và đơn vị chứa

Kho có thể gom nhiều kiện vào bao, túi hoặc lồng. Bảng kê chuyến có thể hiển thị số đơn vị chứa, nhưng vẫn cần truy được tập kiện thuộc từng đơn vị chứa tại lần đóng đó.

Ví dụ, “nhận hai bao” không đồng nghĩa “nhận hai kiện”. Nếu mở bao và chia lại tuyến, cần ghi sự kiện mở, tập kiện thực nhận và tập kiện đưa vào đơn vị chứa tiếp theo. Trường hợp cho phép nhận bao nguyên niêm phong mà chưa quét từng kiện phải được ghi là nhận theo bao, nêu căn cứ liên kết và điểm sẽ kiểm nhận chi tiết. Không trình bày như đã kiểm từng kiện nếu chưa làm việc đó.

Khi thiếu kiện bên trong bao, hồ sơ cần hỗ trợ khoanh vùng lần đóng, niêm phong, mở và bàn giao; không chỉ hiện trạng thái cuối “thiếu tại kho phát”. Các kho giữ cùng một lịch sử liên kết, không tạo bộ mã riêng làm mất dấu kiện gốc.

### 4.5. Giao chặng cuối: chứng từ theo lần giao và theo phần thực nhận

Bảng kê tuyến là chỉ dẫn và căn cứ bàn giao cho nhân viên giao. POD là bằng chứng về kết quả với người nhận. Hai hồ sơ này không được gộp nghĩa.

Thông tin POD tối thiểu theo quy trình đã chọn cần trả lời:

- Thuộc vận đơn, lần giao và những kiện nào?
- Người nhận đã chấp nhận toàn bộ hay một phần phạm vi mang đi?
- Thời điểm thực hiện và người thực hiện là ai?
- Hình thức xác nhận nào đã hoàn tất: chữ ký, mã xác nhận hoặc hình thức khác được chấp thuận?
- Những kiện chưa giao có lý do gì và sẽ được ai nhận giữ tiếp?
- Có thu COD trong lần này không, khoản thu được ghi nhận ở bản ghi nào?

Ảnh có thể là bằng chứng bổ sung, không tự động thay thế mọi hình thức xác nhận. Không yêu cầu lộ nội dung riêng tư hoặc giấy tờ nhận dạng nếu không cần thiết. Vị trí thiết bị là tín hiệu hỗ trợ theo chính sách, không tự chứng minh người nhận đã chấp nhận hàng.

Nếu giao một phần được phép, POD phải ghi rõ phần nhận và phần chưa nhận. Nếu chỉ cho giao đủ bộ, hệ thống không được hỗ trợ một lựa chọn “giao một phần” như kết quả hợp lệ chỉ vì ứng dụng có thể chọn từng kiện.

### 4.6. Thu hộ và cước: liên kết với hàng nhưng không trộn nghiệp vụ

Cần tách ít nhất các khoản sau khi chúng tồn tại:

| Khoản | Ý nghĩa | Chứng từ/bản ghi đối chiếu |
|---|---|---|
| COD phải thu | Nghĩa vụ thu hộ theo chỉ dẫn hiện hành | Chỉ dẫn COD có phiên bản và phân bổ được duyệt |
| COD đã thu | Khoản thực tế người nhận đã trả | Biên nhận thu, phương thức và tham chiếu thanh toán nếu có |
| COD đã nộp | Khoản nhân viên đã bàn giao về đơn vị quản lý | Phiếu nộp, xác nhận bên nhận tiền |
| COD đã chuyển chủ hàng | Khoản đơn vị vận chuyển đã thanh toán cho chủ hàng | Bảng đối soát và chứng từ thanh toán |
| Cước và phụ phí | Chi phí dịch vụ vận chuyển và dịch vụ bổ sung | Căn cứ tính cước, thỏa thuận, bảng kê/hóa đơn theo quy trình |

Khối lượng thực nhận, dịch vụ phát sinh hoặc luồng hoàn có thể tạo căn cứ xem xét cước. Tuy nhiên, nhật ký quét không tự tạo ra quyền thu thêm tiền. BA phải truy được từ chứng từ phát sinh đến quy tắc giá và thẩm quyền duyệt; bài này tập trung vào đường liên kết chứng từ đó, không thiết kế công thức biểu cước.

Không mặc định COD bằng tổng giá trị đơn hàng, cũng không mặc định COD bao gồm cước. Nếu người nhận trả cả COD và cước, chứng từ thu phải tách các thành phần hoặc có phân loại đủ để đối soát riêng. Tránh thu lại COD ở lần giao sau chỉ vì lần giao trước chưa nộp tiền về quỹ.

### 4.7. Nhận lại hàng chưa giao và hoàn người gửi là hai việc khác nhau

Nhân viên giao mang kiện chưa giao về kho phát là một lần bàn giao vật lý. Việc này chưa đồng nghĩa đã quyết định hoàn cho người gửi. Có thể còn lịch giao tiếp theo, đổi địa chỉ được duyệt hoặc chờ hướng dẫn.

Khi được phép chuyển sang hoàn người gửi, cần có:

1. Căn cứ quyết định hoàn: lý do, người/hệ thống có thẩm quyền, thời điểm và các lần giao liên quan.
2. Danh sách đúng những kiện cần hoàn, kèm tình trạng và bằng chứng ngoại lệ cần thiết.
3. Định danh luồng hoàn hoặc chứng từ hoàn liên kết với vận đơn đi, không xóa POD của phần đã giao.
4. Các bảng kê và xác nhận bàn giao trên đường về.
5. Xác nhận người gửi thực nhận hoàn; nếu có kiểm hàng sau nhận, phân biệt xác nhận số kiện với kết quả kiểm nội dung.

Một lệnh hoàn chỉ cho biết yêu cầu xử lý. Nó chưa chứng minh hàng đã về kho người gửi. Hàng hoàn cũng không tự xóa tiền đã thu của phần giao thành công. Hoàn tiền cho người nhận, hủy nghĩa vụ COD chưa thu và điều chỉnh cước là những xử lý liên quan nhưng cần căn cứ, phê duyệt và bản ghi riêng.

## 5. Sản phẩm mẫu: ba kiện, hai lần giao

### 5.1. Dữ kiện và quy ước của tình huống

Đây là ví dụ giả định độc lập, sử dụng đồng Việt Nam. Chủ hàng cho phép giao một phần **theo nguyên kiện**, không mở kiện tại điểm giao. Cước do chủ hàng trả riêng; COD trong bảng chỉ là tiền hàng. Chỉ dẫn thu hộ đã được duyệt trước khi xuất tuyến:

| Đơn hàng | Vận đơn | Kiện | Nội dung theo phiếu đóng gói | COD phân bổ |
|---|---|---|---|---:|
| DH-482 | VD-482 | K-01 | 2 sản phẩm A, mỗi sản phẩm 100.000 đồng | 200.000 |
| DH-482 | VD-482 | K-02 | 1 sản phẩm B, 150.000 đồng | 150.000 |
| DH-482 | VD-482 | K-03 | 1 sản phẩm C, 250.000 đồng | 250.000 |
| | | **3 kiện** | **4 sản phẩm** | **600.000** |

Tổng ba kiện khác tổng bốn sản phẩm. Bảng kê bàn giao theo kiện không được ghi bốn kiện chỉ vì cộng số lượng sản phẩm. Tình huống không có giảm giá, trả lại phần đã nhận hoặc thay đổi COD sau xuất tuyến.

### 5.2. Chứng từ ở từng mốc

| Mốc | Hồ sơ và nội dung chính | Kết quả có thể kết luận |
|---|---|---|
| Đóng gói | PG-482 liên kết 4 sản phẩm với K-01, K-02, K-03; ba nhãn kiện | Đã chuẩn bị ba kiện, chưa chứng minh đã bàn giao |
| Bàn giao đi | BG-01 phiên bản 1 liệt kê ba kiện; bên nhận xác nhận đủ ba, không có ngoại lệ bao bì | Chuyển trách nhiệm ba kiện cho bên nhận theo quy trình |
| Xuất tuyến lần 1 | TG-01 xác nhận nhân viên NV-01 nhận ba kiện; lần giao LG-01 được tạo | NV-01 đang chịu trách nhiệm với ba kiện trên tuyến |
| Giao lần 1 | POD-01 chỉ xác nhận K-01, K-02; K-03 được hẹn giao lại; TH-01 thu 350.000 đồng | Hai kiện đã giao; K-03 chưa giao; VD-482 mới giao một phần |
| Kết tuyến lần 1 | NL-01 ghi kho phát nhận lại đúng K-03; PN-01 xác nhận nhận 350.000 đồng từ NV-01 | Hàng chưa giao và tiền đã thu đều được bàn giao, theo hai xác nhận riêng |
| Xuất tuyến lần 2 | TG-02 xác nhận NV-02 nhận K-03; LG-02 tham chiếu phần còn lại của VD-482 | Chỉ giao tiếp một kiện và chỉ còn phải thu 250.000 đồng |
| Giao lần 2 | POD-02 xác nhận K-03; TH-02 thu 250.000 đồng | Cả ba kiện có bằng chứng giao hợp lệ; tổng thu là 600.000 đồng |
| Đối soát | PN-02 xác nhận NV-02 nộp 250.000 đồng; bảng kê ĐS-482 liên kết TH-01, TH-02, PN-01, PN-02 | Đủ căn cứ đối chiếu tổng thu và tổng nộp; chuyển chủ hàng được theo dõi ở bước riêng |

K-03 được hẹn giao lại, không phải bị từ chối vĩnh viễn. NL-01 là chứng từ nhận lại tại kho phát, không phải xác nhận hoàn người gửi. Sau POD-01, không được ghi DH-482 hoặc VD-482 đã giao toàn bộ. Ngược lại, sau POD-02, trạng thái hàng có thể hoàn tất theo chính sách dù thanh toán cho chủ hàng còn chờ kỳ đối soát.

### 5.3. Đọc ba số dư khác nhau

Ngay sau khi giao lần 1 và trước khi nộp tiền:

```text
COD ban đầu theo chỉ dẫn:                  600.000 đồng
COD đã thu có chứng từ TH-01:              350.000 đồng
COD chưa thu gắn với K-03:                 250.000 đồng
COD NV-01 đã thu nhưng chưa nộp:           350.000 đồng
```

Hai dòng cuối không phải cùng một khoản nợ. 250.000 đồng còn gắn với phần hàng chưa giao; 350.000 đồng là tiền đã thu mà nhân viên phải bàn giao. Nếu hệ thống gộp cả hai thành “COD còn lại”, người điều phối có thể yêu cầu người nhận trả lần hai cho phần đã thanh toán.

Trong trường hợp tiền mặt đơn giản của ví dụ, không có điều chỉnh hoặc tồn đầu kỳ:

```text
Tiền mặt còn phải nộp của nhân viên = Tiền mặt đã thu - Tiền mặt đã nộp được xác nhận
COD còn phải thu của vận đơn       = COD phải thu hiện hành - COD đã thu hợp lệ
```

Đây không phải công thức dùng nguyên trạng cho mọi mô hình. Nếu có chuyển khoản trực tiếp, hoàn tiền, giảm COD được duyệt hoặc bù trừ, phải định nghĩa rõ từng loại giao dịch và chủ thể giữ tiền. Không đưa khoản chuyển khoản thẳng vào quỹ tiền mặt của nhân viên.

**Biến thể chênh lệch độc lập:** nếu TH-01 vẫn xác nhận đã thu 350.000 đồng nhưng PN-01 chỉ xác nhận nhận 340.000 đồng, chênh lệch 10.000 đồng phải ở hồ sơ đối soát. Không sửa TH-01 thành 340.000 đồng để khớp và không cộng 10.000 đồng vào khoản phải thu của K-03. Cần xác minh khoản chênh theo thẩm quyền và lập chứng từ bổ sung/điều chỉnh có liên kết nếu có căn cứ.

### 5.4. Lý do chọn thiết kế và đầu ra nghiệm thu

Bảng mốc ở mục 5.2 là **bộ liên kết chứng từ đầu-cuối** của ví dụ; các số dư ở mục 5.3 là đầu ra đối chiếu. Ba quyết định thiết kế giữ bộ hồ sơ này nhất quán:

1. **Xác nhận theo tập kiện, không theo tổng số dòng quét:** POD-01 chỉ bao phủ K-01 và K-02 nên phần hàng đã giao không thể lan sang K-03. Đây là căn cứ tổng hợp trạng thái VD-482, kể cả khi có nhiều lần gửi lại cùng sự kiện.
2. **Tách lần giao khỏi nghĩa vụ COD:** LG-02 tham chiếu phần 250.000 đồng chưa thu, không tạo nghĩa vụ mới 600.000 đồng. TH-01 gắn phạm vi K-01, K-02 và bản phân bổ đã duyệt; PN-01 gắn khoản tiền thực nộp nên có thể tìm lệch mà không thu lại từ người nhận.
3. **Tách nhận lại tại kho khỏi hoàn người gửi:** NL-01 chỉ chuyển quyền giữ K-03 về kho phát. Điều phối vẫn có thể tổ chức LG-02 mà không hủy một kết quả hoàn giả hoặc xóa dấu vết LG-01.

Sản phẩm bàn giao cho đội vận hành và kiểm thử gồm các tiêu chí cụ thể sau:

| Mã | Cho trước | Khi | Thì |
|---|---|---|---|
| AC-482-01 | VD-482 cho phép giao nguyên kiện; POD-01 hợp lệ cho K-01, K-02; TH-01 là 350.000 đồng | Chốt LG-01 | Ghi giao một phần, K-03 chưa giao; COD chưa thu là 250.000 đồng; không đánh dấu cả vận đơn đã giao |
| AC-482-02 | Kho phát đã xác nhận NL-01 chỉ nhận K-03; chưa có quyết định hoàn | Chuẩn bị LG-02 | Chỉ đưa K-03 và nghĩa vụ 250.000 đồng vào lần giao; vẫn truy được POD-01 và TH-01 |
| AC-482-03 | POD-01 hợp lệ đã được chấp nhận; bản quét xuất tuyến tương ứng phát sinh trước POD nhưng đến muộn | Bổ sung bản quét có chuỗi bàn giao phù hợp | Lưu đủ hai thời điểm và lịch sử; không lùi K-01, K-02 về đang giao |
| AC-482-04 | Trong biến thể độc lập, TH-01 là 350.000 đồng và PN-01 chỉ xác nhận 340.000 đồng | Đối chiếu tiền | Mở hồ sơ lệch 10.000 đồng cho bộ phận đối soát; giữ nguyên TH-01 và COD K-03; chưa kết luận nguyên nhân khi chưa xác minh |

Nhánh thiếu bằng chứng được chặn rõ: nếu POD-02 chưa có xác nhận bắt buộc của dịch vụ thì chưa được kết luận K-03 đã giao, dù thiết bị có quét mã hoặc tiền đã được ghi nhận. Điều phối nhận việc bổ sung/xác minh; hồ sơ tiền vẫn được lưu độc lập thay vì xóa cho khớp hàng.

## 6. Vòng đời chứng từ và thay đổi có kiểm soát

### 6.1. Bản dự kiến không được ghi đè bản đã xác nhận

Một bảng kê có thể đi qua các trạng thái nghiệp vụ như sau:

```text
Nháp -> Phát hành -> Đang kiểm nhận -> Đã chốt
                  \-> Hủy trước thực hiện, nếu được phép

Sau khi đã chốt:
Sai sót -> Yêu cầu điều chỉnh -> Phê duyệt -> Chứng từ bổ sung/đảo phù hợp
                                          + liên kết đến bản gốc
```

Tên trạng thái tùy hệ thống; nguyên tắc là tách chuẩn bị khỏi xác nhận thực tế. Người nhận phải biết mình đang xác nhận phiên bản nào. Nếu bên giao thêm một kiện vào bảng kê sau khi bên nhận đã ký, chữ ký cũ không được tự mở rộng sang kiện mới.

Cần lưu tối thiểu:

- Mã chứng từ, loại chứng từ, phiên bản và trạng thái.
- Người lập, bên phát hành, thời điểm lập và thời điểm có hiệu lực nếu khác nhau.
- Danh sách đối tượng liên quan và các dòng được xác nhận.
- Người/bên xác nhận, thời điểm, hình thức xác nhận và ngoại lệ.
- Liên kết chứng từ gốc, bản thay thế, bản bổ sung hoặc bản hủy; lý do và thẩm quyền thay đổi.

Một bản in cũ chưa bị thu hồi có thể vẫn lưu hành. Việc quản lý phiên bản phải giúp nhân viên nhận ra nhãn hoặc chỉ dẫn nào còn hiệu lực, đồng thời vẫn tra được tài liệu đã dùng ở lần bàn giao trước.

### 6.2. Quyền xem không đồng nghĩa quyền sửa

| Vai trò | Nhu cầu nghiệp vụ chính | Giới hạn cần kiểm soát |
|---|---|---|
| Chủ hàng | Lập chỉ dẫn, theo dõi kết quả, nhận đối soát | Không sửa xác nhận của kho hoặc người nhận như thể chưa từng phát sinh |
| Nhân viên kho | Kiểm kiện, xác nhận bàn giao, ghi ngoại lệ | Không tùy ý giảm COD để đóng bảng kê |
| Nhân viên giao | Xem tuyến, liên hệ, ghi nhận giao và thu tiền | Không xóa bằng chứng cũ hoặc sửa khoản đã nộp được bên nhận xác nhận |
| Điều phối | Xử lý tuyến và ngoại lệ, yêu cầu giao lại/hoàn theo quyền | Không đổi kết quả giao chỉ để làm đẹp tiến độ |
| Bộ phận đối soát | Ghép khoản thu, nộp, thanh toán; xử lý lệch | Không biến chênh lệch tiền thành sự kiện mất hoặc nhận hàng nếu không có căn cứ |
| Người nhận | Nhận bằng chứng phần mình nhận và khoản mình trả | Không được thấy danh sách khách khác trong cả bảng kê tuyến |

Bản giao cho khách không nên chứa toàn bộ tuyến, số điện thoại của khách khác hay ghi chú nội bộ không liên quan. Chia sẻ đúng phần chứng từ phục vụ vai trò, không gửi nguyên bộ hồ sơ chỉ vì cùng vận đơn.

## 7. Dữ liệu BA cần đặc tả để nối chứng từ

Không cần bắt đầu bằng thiết kế cơ sở dữ liệu chi tiết. Trước hết hãy xác định các thực thể nghiệp vụ và mối liên hệ phải truy được.

| Nhóm dữ liệu | Trường/liên kết cần làm rõ | Tác dụng trong vận hành |
|---|---|---|
| Định danh | Mã đơn, vận đơn, kiện, lần giao, mã chứng từ và phiên bản | Không gộp sai hàng hoặc ghi kết quả của lần giao này sang lần khác |
| Dòng chứng từ | Kiện, số lượng theo đơn vị nào, kết quả nhận, ngoại lệ | So được dự kiến với thực tế ở mức chi tiết đúng |
| Bàn giao | Bên giao, bên nhận, điểm giao, thời điểm, phạm vi nhận | Xác định ai đang giữ và mốc trách nhiệm thay đổi |
| Sự kiện | Mã sự kiện, loại quét, người/thiết bị, điểm phát sinh, thời điểm phát sinh và thời điểm hệ thống nhận | Xử lý đồng bộ chậm, quét lại và truy nguyên sai lệch |
| Bằng chứng | Mã POD, phạm vi kiện, lần giao, loại xác nhận, liên kết tệp được phép truy cập | Không dùng một ảnh hoặc chữ ký cho phần hàng ngoài phạm vi |
| Thu hộ | Chỉ dẫn COD và phiên bản, khoản phân bổ, bản ghi thu/nộp, tiền tệ, phương thức, tham chiếu | Tránh thu trùng và phân biệt tiền đang ở đâu |
| Điều chỉnh | Chứng từ gốc, lý do, người yêu cầu và phê duyệt, giá trị trước/sau | Sửa sai minh bạch mà không mất lịch sử |

Thời điểm phát sinh và thời điểm nhận dữ liệu không giống nhau. Một nhân viên có thể giao lúc 10:15 nhưng chỉ đồng bộ lúc 10:40. Hiển thị duy nhất 10:40 khiến người điều phối hiểu sai diễn tiến; tin hoàn tất nhận sau cũng không nhất thiết là sự kiện xảy ra sau.

Các bản ghi thu hộ cũng cần định danh giao dịch riêng. Mã vận đơn không đủ để phát hiện gửi lại cùng một khoản thu khi vận đơn có hai lần giao và hai khoản thu hợp lệ.

## 8. Quy tắc chuyển trạng thái dựa trên bằng chứng

### 8.1. Trạng thái hàng và trạng thái tiền nên tách riêng

Các trục trạng thái có thể liên quan nhưng không thay nhau:

- **Kiện:** đang do bên nào giữ, có thể giao, đã giao hoặc đang hoàn.
- **Lần giao:** đã chuẩn bị, đang thực hiện, giao đủ, giao một phần hoặc chưa giao được.
- **Vận đơn:** tổng hợp kết quả của tập kiện hiện hành, theo quy tắc dịch vụ.
- **Thu hộ:** chưa thu, đã thu một phần/toàn bộ, đã nộp một phần/toàn bộ, đang lệch hoặc đã đối soát.

“Đã giao hàng” không được kéo theo “đã nộp COD”. “Đã nộp đủ COD” cũng không tự kéo theo “đã giao đủ kiện”. Trên giao diện, cần phân biệt hai kết luận này thay vì một nhãn “hoàn tất” mơ hồ.

### 8.2. Bảng quy tắc minh họa

| Sự kiện yêu cầu | Căn cứ/điều kiện nghiệp vụ | Kết quả được phép | Không được làm |
|---|---|---|---|
| Xác nhận tiếp nhận kiện | Kiện có định danh hợp lệ; thuộc phạm vi bàn giao; bên nhận xác nhận | Cập nhật thực nhận và bên giữ cho đúng kiện | Chuyển toàn bộ danh sách dự kiến thành đã nhận |
| Xuất chặng tiếp | Có bên giữ hiện tại phù hợp và chứng từ xuất/nhận theo quy trình | Ghi chuyển chặng cùng ngoại lệ còn mở | Xóa thiếu kiện của chặng trước |
| Xác nhận giao một phần | Dịch vụ cho phép; POD chỉ rõ kiện nhận; phần còn lại có kết quả/lý do | Cập nhật các kiện giao thành công và trạng thái vận đơn tương ứng | Nhân bản POD sang các kiện chưa nhận |
| Ghi nhận khoản thu | Có nghĩa vụ COD hiện hành, phạm vi thu và chứng từ thu hợp lệ | Giảm khoản còn phải thu đúng một lần | Tạo lại nghĩa vụ chỉ vì nhân viên chưa nộp |
| Xác nhận nộp tiền | Bên nhận tiền xác nhận số thực nhận và phạm vi khoản nộp | Cập nhật số đã nộp; ghi chênh lệch nếu có | Tự đánh dấu đã thu bằng số nộp khi thiếu biên nhận thu |
| Nhận lại sau tuyến | Kho xác nhận kiện chưa giao nhận từ nhân viên | Chuyển bên giữ về kho; giữ kết quả lần giao | Đánh dấu đã hoàn người gửi |
| Kết thúc hoàn | Có bằng chứng người gửi nhận đúng phần hoàn | Đóng phần hoàn theo phạm vi được nhận | Hủy lịch sử phần hàng đã giao hoặc tiền đã thu |

Các quy tắc trên phải được cụ thể hóa theo hệ thống thực tế. Ví dụ, “bên giữ phù hợp” cần chỉ rõ khi nào kho được nhận kiện từ một người không nằm trong tuyến dự kiến và ai xử lý ngoại lệ đó.

## 9. Quét trùng, cập nhật sai thứ tự và mất kết nối

### 9.1. Gửi lại cùng sự kiện không được tạo thêm hàng hoặc tiền

Thiết bị gửi lại cùng mã sự kiện do chưa nhận được phản hồi là tình huống thường gặp. Nếu nội dung không đổi, hệ thống nên nhận diện là cùng một sự kiện và trả lại kết quả đã xử lý, không cộng thêm một kiện thực nhận hay một khoản thu.

Hai sự kiện có mã khác nhau nhưng cùng kiện, cùng loại quét và gần thời điểm chưa chắc là bản sao. Có thể là quét lặp, cũng có thể là lần giao khác. Cần dùng mã lần giao, chặng, chứng từ và ngữ cảnh trách nhiệm để phân loại. Nếu chưa đủ căn cứ, đưa vào ngoại lệ thay vì tự xóa dấu vết hoặc tự cộng dồn.

Với BG-01, quét K-01 hai lần không làm bảng kê đủ ba kiện khi mới có K-01 và K-02. Số kiện nhận phải dựa trên tập định danh hợp lệ, không dựa trên số dòng quét thô.

### 9.2. Đến sau không có nghĩa xảy ra sau

Giả sử các sự kiện hợp lệ của K-01 xảy ra theo trình tự: nhận tại kho phát, xuất tuyến, giao thành công. Do mất kết nối, bản ghi nhận tại kho phát đến máy chủ sau bản ghi giao thành công.

Yêu cầu đúng không phải là luôn lấy trạng thái của thông điệp đến cuối. Hệ thống phải giữ cả thời điểm phát sinh và nhận dữ liệu, kiểm tra chuỗi chứng từ, rồi bổ sung sự kiện đến muộn mà không tự lùi kiện từ “đã giao” thành “đã nhập kho”. Nếu chuỗi có mâu thuẫn, như có một xác nhận nhập kho thật sự sau giao mà không có luồng nhận lại hợp lệ, phải xử lý xung đột chứ không giả định mọi thông điệp cũ đều vô hại.

Thời gian thiết bị có thể sai. Vì vậy, chỉ sắp xếp bằng đồng hồ thiết bị cũng chưa đủ; cần đối chiếu quan hệ bàn giao, lần giao và bằng chứng liên quan.

### 9.3. Mất kết nối: phân biệt đã lưu tại máy và đã được chấp nhận

Một quy trình ngoại tuyến được phép cần trả lời:

- Những chứng từ nào đã được tải đúng phiên bản trước khi xuất tuyến?
- Thiết bị được ghi nhận loại xác nhận nào khi ngoại tuyến?
- Hình thức bằng chứng có hoạt động được khi không có mạng không? Nếu không, quy trình dự phòng được duyệt là gì?
- Bản ghi đang chờ đồng bộ được hiển thị thế nào cho nhân viên và điều phối?
- Khi đồng bộ lại mà COD đã có chỉ dẫn mới hoặc lần giao đã bị hủy, ai giải quyết xung đột?
- Nếu thiết bị không lưu được bằng chứng, quy trình thay thế và báo cáo là gì?

Không hiển thị “máy chủ đã xác nhận” khi chỉ mới lưu tại thiết bị. Ngược lại, không yêu cầu người nhận trả tiền lại chỉ vì bản thu ngoại tuyến chưa xuất hiện trên màn hình điều phối. Phải kiểm tra chứng từ và bản ghi chờ đồng bộ trước khi quyết định thu bổ sung.

### 9.4. Lệch tiền: giữ bằng chứng gốc và mở đối soát

Một khoản nộp có thể gộp tiền của nhiều vận đơn; một khoản thu cũng có thể được nộp qua nhiều lần nếu quy trình cho phép. Bảng kê nộp phải có cách phân bổ và đối chiếu, không gắn tổng tiền ca cho từng vận đơn riêng lẻ.

Khi lệch, hồ sơ xử lý cần giữ số phải thu theo chỉ dẫn, số đã thu có căn cứ, số đã nộp được xác nhận và số đang chênh. Chỉ người có thẩm quyền mới phê duyệt điều chỉnh. Cảnh báo chênh lệch không tự xác định lỗi thuộc nhân viên, người nhận hay bộ phận kế toán khi chưa kiểm tra.

## 10. Chuyển kết quả phân tích thành tiêu chí nghiệm thu

Các ví dụ sau gắn với tình huống VD-482, trừ khi có nói khác. Đây là tiêu chí nghiệp vụ để trao đổi với kho, giao nhận và đối soát, không phải chỉ kiểm tra một màn hình có lưu được dữ liệu.

| Tình huống | Khi thực hiện | Kết quả cần nghiệm thu |
|---|---|---|
| Bảng kê dự kiến chưa phải thực nhận | BG-01 có ba kiện nhưng bên nhận mới xác nhận K-01 và K-02 | Chỉ hai kiện được ghi nhận đã nhận; K-03 vẫn có ngoại lệ; không đóng đủ ba kiện |
| Quét trùng cùng sự kiện | Gửi lại sự kiện nhận K-01 với cùng mã và nội dung | Chỉ một hiệu lực nghiệp vụ, không tăng số kiện; trả được kết quả đã xử lý |
| Kiện ngoài bảng kê | Quét K-99 không thuộc BG-01 | Không tự thêm vào bản đã chốt; có luồng ngoại lệ, không mất dấu bản quét |
| Giao một phần hợp lệ | POD-01 xác nhận K-01, K-02; K-03 hẹn lại | Hai kiện đã giao, K-03 chưa giao, VD-482 giao một phần; khoản phải thu tiếp là 250.000 đồng sau khi TH-01 hợp lệ |
| Lần giao thứ hai | LG-02 chỉ mang K-03 | Chỉ hiển thị nghĩa vụ 250.000 đồng của phần còn lại; không yêu cầu thu lại 350.000 đồng |
| Sai thứ tự đồng bộ | Sự kiện nhập kho trước giao được nhận sau POD hợp lệ | Bổ sung lịch sử đúng quan hệ; không lùi trạng thái hàng đã giao chỉ vì thời điểm nhận thông điệp muộn |
| Mất kết nối | NV-01 lưu POD-01 và TH-01 ngoại tuyến theo quy trình được phép rồi gửi lại | Phân biệt chờ đồng bộ với đã chấp nhận; chỉ một POD và một khoản thu có hiệu lực; kiểm tra xung đột phiên bản |
| Thiếu bằng chứng bắt buộc | Có quét giao nhưng chưa có xác nhận bắt buộc theo dịch vụ | Không kết luận giao thành công; có việc cần bổ sung/xử lý và người chịu trách nhiệm |
| Lệch nộp tiền | Thu 350.000 đồng nhưng bên nhận tiền xác nhận 340.000 đồng | Giữ khoản thu 350.000 đồng; mở chênh 10.000 đồng; không đẩy khoản lệch sang COD của K-03 |
| Sửa bảng kê sau xác nhận | Thêm kiện vào BG-01 đã được hai bên chốt | Không sửa âm thầm phạm vi chữ ký cũ; yêu cầu chứng từ bổ sung hoặc quy trình điều chỉnh được duyệt |
| Đưa kiện về kho phát | NL-01 xác nhận kho nhận K-03 sau LG-01 | Bên giữ đổi về kho; chưa phát sinh kết luận hoàn người gửi |
| Xem chứng từ theo vai trò | Người nhận mở biên nhận của mình | Chỉ thấy phần hàng, khoản tiền và thông tin được phép; không thấy dữ liệu các khách khác trên tuyến |

Ngoài kết quả tức thời, cần nghiệm thu khả năng truy ngược: từ một kiện đang lệch, tìm được bảng kê dự kiến, xác nhận thực nhận gần nhất, bên giữ hiện tại, sự kiện ngoại lệ và người đang xử lý. Từ một khoản COD lệch, tìm được chỉ dẫn thu có hiệu lực, biên nhận thu, các khoản nộp và điều chỉnh liên quan.

## 11. Điểm cần chốt khi khảo sát một đơn vị logistics

Khi làm việc với kho, điều phối, giao nhận và đối soát, BA nên chốt được những câu trả lời sau bằng biểu mẫu hoặc ví dụ đang dùng:

- Đơn vị đếm của mỗi chứng từ là sản phẩm, kiện, bao hay chuyến? Quan hệ giữa các đơn vị đó được lưu ở đâu?
- Chứng từ nào là dự kiến, chứng từ nào là xác nhận thực tế? Ai xác nhận và xác nhận đến mức nào?
- Mốc nào chuyển quyền giữ hàng và trách nhiệm? Có cho phép nhận một phần bảng kê không?
- Dịch vụ nào được giao một phần, theo kiện hay theo mặt hàng? COD được phân bổ và phê duyệt thế nào?
- Bằng chứng bắt buộc của mỗi kết quả giao là gì? Có thể thu thập khi ngoại tuyến không?
- Những trường nào được sửa trước và sau khi xác nhận? Khi điều chỉnh, bản gốc được giữ và liên kết ra sao?
- Hàng chưa giao đi về đâu, ai xác nhận nhận lại và khi nào mới được ra quyết định hoàn?
- Ai xử lý quét trùng, sự kiện mâu thuẫn, thiếu chứng từ và chênh lệch COD? Ngoại lệ được theo đến khi nào mới đóng?
- Bên nào được xem phiên bản đầy đủ, bên nào chỉ nhận bản rút gọn của chứng từ?

## Lỗi thường gặp và cách sửa

| Lỗi / biểu hiện sai | Nguyên nhân và hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| In được ba nhãn là đánh dấu đã nhận ba kiện | Đồng nhất chuẩn bị với thực nhận, làm mất dấu kiện chưa bàn giao | Giữ ba kiện ở tập dự kiến; chỉ xác nhận kiện được bên nhận chấp nhận, gắn mã bảng kê và ngoại lệ phần thiếu |
| Bảng kê ba kiện có ba lần quét nên chốt đủ, dù một kiện bị quét hai lần | Đếm sự kiện thô thay cho định danh vật lý; kiện thiếu vẫn lọt qua chặng sau | Sai: K-01, K-01, K-02 bằng ba kiện. Đúng: tập nhận chỉ có hai kiện; giữ dấu quét trùng, tiếp tục xử lý K-03 |
| Có POD của một kiện thì chốt cả vận đơn đã giao | POD không được gắn phạm vi hoặc quy tắc tổng hợp bỏ qua kiện còn lại | Gắn POD với đúng kiện và lần giao; tổng hợp vận đơn theo tập kiện hiện hành và quyền giao một phần |
| Kho nhận lại kiện chưa giao thì ghi đã hoàn người gửi | Gộp bàn giao cuối ca với hoàn tất luồng hoàn; chủ hàng tưởng đã nhận hàng | Dùng xác nhận nhận lại để đổi bên giữ về kho; chỉ đóng hoàn khi có bằng chứng người gửi thực nhận |
| PN-01 thiếu 10.000 đồng nên giảm TH-01 hoặc cộng vào lần giao sau | Trộn khoản đã thu với khoản nộp; người nhận có nguy cơ bị thu hai lần | Giữ biên nhận thu gốc, mở chênh lệch cho đối soát và chỉ điều chỉnh bằng chứng từ có thẩm quyền liên kết bản gốc |
| Thông điệp đến cuối luôn ghi đè trạng thái hiện tại | Dùng thứ tự đồng bộ như thứ tự nghiệp vụ; dữ liệu ngoại tuyến làm lùi kiện đã giao | Lưu thời điểm phát sinh và tiếp nhận; kiểm tra chuỗi bàn giao/POD, bổ sung sự kiện đến muộn hoặc mở xung đột, không tự lùi |
| Thêm kiện vào bảng kê đã ký hoặc gửi cả tuyến cho một người nhận | Bỏ kiểm soát phiên bản và phạm vi chia sẻ; chữ ký sai phạm vi hoặc lộ thông tin khách khác | Phát hành chứng từ bổ sung/điều chỉnh có phê duyệt; cấp bản rút gọn chỉ gồm phần hàng và tiền của người nhận đó |

## Bài thực hành

Bốn bài dưới đây là các tình huống độc lập, dùng hàng thông thường; không cộng dồn số liệu giữa các bài. Khi có tiền, đơn vị là đồng Việt Nam.

### Bài 1. Xác định đơn vị đếm và phạm vi bằng chứng

DH-210 có một vận đơn VD-210 gồm ba kiện A1, A2, A3. Phiếu đóng gói PG-210 ghi A1 có hai sản phẩm, A2 có một, A3 có ba. Bảng kê BG-210 dự kiến ba kiện; nhật ký nhận có A1, A1, A2; bên nhận xác nhận hai mã kiện khác nhau này, chưa nhận A3. Không phát sinh thu tiền hoặc giao cho người mua.

**Yêu cầu đầu ra:** Lập bốn dòng kết quả: tổng sản phẩm đã đóng, tổng kiện dự kiến, tổng kiện thực nhận và bằng chứng còn thiếu để chốt đủ bảng kê. Giải thích vì sao nhãn hoặc số dòng quét chưa đủ căn cứ.

### Bài 2. Kiểm soát phiên bản khi có kiện ngoài bảng kê

BG-320 phiên bản 1 đã được hai bên chốt chỉ gồm B1 và B2. Sau đó bên giao đưa thêm B3 và muốn sửa bảng kê cũ thành ba kiện; B3 có nhãn hợp lệ nhưng bên nhận chưa xác nhận thực nhận. Chính sách tình huống cho phép lập chứng từ bổ sung do điều phối duyệt, không cho sửa phạm vi bản đã chốt.

**Yêu cầu đầu ra:** Viết quyết định xử lý đối với bản gốc, một dòng chứng từ bổ sung có đủ mã liên kết/phạm vi/trạng thái, và hai tiêu chí Cho trước–Khi–Thì cho lúc quét B3 và lúc chấp nhận B3. Nêu trạng thái quyền giữ B3 trong thời gian chờ xác nhận.

### Bài 3. Ghép bằng chứng ngoại tuyến và sự kiện đến muộn

VD-430 chỉ có C1, được phép giao và thu tiền ngoại tuyến theo chỉ dẫn COD phiên bản 2 là 90.000 đồng. Chứng từ kho xác nhận giao C1 cho nhân viên lúc 09:00. Lúc 10:00, nhân viên lưu POD-C1 và TH-C1 hợp lệ, thu đủ 90.000 đồng tiền mặt; máy chủ nhận bộ này lúc 10:30. Sự kiện quét xuất tuyến lúc 09:05 đến máy chủ lúc 10:35; chuỗi bàn giao khớp. Thiết bị gửi lại cùng mã và nội dung của POD-C1, TH-C1 lúc 10:40. Không đổi chỉ dẫn, không có khoản thu khác, chưa nộp tiền.

**Yêu cầu đầu ra:** Lập bảng bốn mốc tiếp nhận/hiển thị gồm: trước 10:30, 10:30, 10:35 và 10:40. Mỗi mốc nêu trạng thái đồng bộ/bằng chứng, trạng thái C1 có thể khẳng định và số thu có hiệu lực trên máy chủ; tính COD chưa thu và tiền nhân viên còn phải nộp sau 10:40. Phân biệt lúc nhân viên đã thu thực tế với lúc hệ thống chấp nhận chứng từ.

### Bài 4. Tổng hợp hàng, chứng từ và lệch COD

Một vận đơn khác là VD-915 có hai kiện X và Y, tương ứng COD 120.000 đồng và 180.000 đồng. Chủ hàng cho phép giao một phần theo nguyên kiện; cước do chủ hàng trả riêng. Nhân viên nhận đủ hai kiện theo bảng kê đầu tuyến. Trong lần giao LG-915-01:

- Người nhận chấp nhận X, có POD hợp lệ cho X và biên nhận thu 120.000 đồng.
- Y chưa giao được do người nhận hẹn lại; nhân viên mang Y về và kho phát đã xác nhận nhận lại.
- Hệ thống nhận hai bản gửi có cùng mã sự kiện của khoản thu X, nội dung giống nhau.
- Cuối ca, bên nhận tiền chỉ xác nhận nhận 100.000 đồng từ nhân viên, không có tồn đầu ca hoặc khoản khác trong tình huống này.

Hãy xác định:

1. Những chứng từ nào phải liên kết để giải thích được hàng và tiền sau lần giao?
2. Trạng thái từng kiện, vận đơn và lần giao nên phản ánh điều gì?
3. COD còn phải thu của người nhận, số tiền nhân viên còn phải nộp và số tiền ghi nhận đã thu là bao nhiêu?
4. Có được chuyển Y sang “đã hoàn người gửi” hoặc sửa khoản thu X còn 100.000 đồng không? Vì sao?
5. Nếu sự kiện xuất tuyến đến máy chủ sau POD, có nên lùi X về trạng thái đang đi giao không?

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án Bài 1–4 sau khi tự giải</summary>

**Bài 1.** Có 6 sản phẩm đã đóng, 3 kiện dự kiến và 2 kiện thực nhận là A1, A2. Cần xác nhận nhận A3 hợp lệ hoặc hồ sơ xử lý dòng thiếu theo chính sách trước khi chốt đủ; không được sửa số dự kiến về 2 để xóa chênh. Nhãn chỉ chứng minh định danh; ba lần quét không chứng minh ba vật thể khác nhau vì A1 xuất hiện hai lần.

**Bài 2.** Giữ nguyên BG-320 phiên bản 1 và xác nhận của hai bên. Một dòng bổ sung có thể là: `BS-320-01 | gốc BG-320/v1 | B3 | bên giao: bên giao BG-320 | bên nhận: bên nhận BG-320 | chờ điều phối duyệt và chờ kiểm nhận`. Bổ sung người duyệt, thời điểm duyệt, người xác nhận và thời điểm nhận khi chúng thực sự phát sinh, không điền như đã hoàn tất trước. B3 chưa được xác nhận chuyển quyền giữ theo bản gốc; trách nhiệm vẫn thuộc bên giao cho tới mốc nhận hợp lệ. Nếu vật lý đã đặt tại điểm nhận, ghi rõ ngoại lệ hàng chờ kiểm nhận và người trông giữ tạm, không đánh đồng với việc hai bên đã chốt nhận.

- Cho trước BG-320/v1 đã chốt và B3 chưa thuộc phạm vi; khi quét B3, thì lưu dấu quét và hướng vào BS-320-01 chờ xử lý, không sửa chữ ký hay tăng số thực nhận trên BG-320/v1.
- Cho trước BS-320-01 đã được duyệt đúng quyền và bên nhận đã kiểm B3; khi bên nhận xác nhận nhận B3, thì ghi mốc và phạm vi chuyển giữ trên chứng từ bổ sung, truy được về BG-320/v1; tổng liên kết là ba kiện nhưng bản gốc vẫn chỉ xác nhận hai.

**Bài 3.** Sau mốc 10:00 nhân viên đã giao và thu thực tế theo đề, nhưng điều phối chưa thể coi dữ liệu ngoại tuyến chưa đến máy chủ là đã được hệ thống chấp nhận.

| Mốc | Đồng bộ / bằng chứng | Trạng thái C1 khẳng định từ dữ liệu máy chủ | Số thu có hiệu lực trên máy chủ |
|---|---|---|---:|
| Trước 10:30 | POD và TH đang chờ gửi tại thiết bị; máy chủ có xác nhận kho giao cho nhân viên | Đã bàn giao cho nhân viên; chưa đủ bằng chứng máy chủ để khẳng định giao khách | 0 |
| 10:30 | Chấp nhận POD-C1, TH-C1 đúng chỉ dẫn phiên bản 2 | Đã giao, có POD hợp lệ | 90.000 |
| 10:35 | Bổ sung sự kiện xuất tuyến phát sinh 09:05, chuỗi khớp | Giữ đã giao; không lùi về xuất tuyến | 90.000 |
| 10:40 | Hai bản gửi lại được nhận diện cùng sự kiện/nội dung | Giữ đã giao, chỉ một POD có hiệu lực | 90.000 |

Sau 10:40, COD chưa thu là 0; nhân viên còn phải nộp 90.000 đồng. Số 0 trên máy chủ trước 10:30 phản ánh chưa có bản thu được chấp nhận, không phải bằng chứng người nhận chưa trả tiền để yêu cầu thu lại.

**Bài 4.**

- Cần nối bảng kê đầu tuyến và xác nhận nhận hai kiện; POD cho X; bản ghi kết quả Y hẹn lại; biên nhận thu X; xác nhận kho nhận lại Y; chứng từ nộp 100.000 đồng và hồ sơ chênh lệch. Mỗi chứng từ giữ định danh của vận đơn, kiện và lần giao thích hợp.
- X đã giao, Y chưa giao và đang do kho phát giữ. LG-915-01 kết thúc với kết quả giao một phần; VD-915 chưa giao toàn bộ. Y chưa có căn cứ hoàn người gửi.
- Khoản thu có hiệu lực là **120.000 đồng**, không phải 240.000 đồng. Hai bản gửi cùng mã sự kiện không tạo hai lần thu.
- COD chưa thu của người nhận là **180.000 đồng**. Tiền nhân viên còn phải nộp là **20.000 đồng**, bằng 120.000 trừ 100.000. Không cộng khoản 20.000 này vào tiền phải thu khi giao Y.
- Không sửa biên nhận thu để khớp số nộp. Khoản chênh phải được xác minh và xử lý bằng bản ghi có thẩm quyền, giữ liên kết đến bản gốc.
- Không lùi X chỉ vì thông điệp xuất tuyến đến muộn; cần kiểm tra quan hệ sự kiện, chứng từ và tính hợp lệ, giữ kết luận theo chuỗi nghiệp vụ thực tế.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao nhận một bao nguyên niêm phong không đồng nghĩa đã kiểm đếm từng kiện bên trong?
2. Một vận đơn có hai lần giao có nhất thiết phát sinh hai nghĩa vụ COD riêng không? Phân biệt căn cứ của nghĩa vụ và khoản thu.
3. Nếu số tiền đã nộp bằng tổng COD dự kiến nhưng chưa có POD bắt buộc, có thể chốt giao đủ không?
4. Tại sao chỉ dùng thời gian do thiết bị ghi cũng chưa đủ để quyết định thứ tự trạng thái?
5. Hai bản quét cùng kiện nhưng khác mã sự kiện có luôn là trùng lặp cần xóa một bản không?
6. Vì sao người nhận cần nhận bản chứng từ rút gọn thay vì toàn bộ bảng kê tuyến?

<details>
<summary>Mở đáp án Câu hỏi 1–6</summary>

1. Xác nhận theo bao chỉ có phạm vi đơn vị chứa và điều kiện niêm phong đã kiểm. Phải có quan hệ bao–kiện tại lần đóng và mốc kiểm nhận chi tiết; nếu chưa mở/kiểm thì không được thể hiện như đã kiểm từng kiện.
2. Không. Nghĩa vụ dựa trên chỉ dẫn COD hiện hành và phân bổ được duyệt; lần giao chỉ là một lần thực hiện. Một nghĩa vụ có thể được thu qua nhiều lần cho các phần hàng khác nhau, nhưng khoản thu cũ không được tạo lại khi giao tiếp.
3. Không. Chứng từ nộp tiền chỉ chứng minh tiền đã bàn giao trong phạm vi xác nhận. Giao đủ phải dựa trên bằng chứng nhận hàng của đúng tập kiện; thiếu POD cần mở việc xử lý riêng, không suy diễn từ tiền.
4. Đồng hồ thiết bị có thể sai và các thiết bị có thể lệch nhau. Cần kiểm chứng quan hệ bàn giao, lần giao, phiên bản và bằng chứng liên quan, đồng thời giữ cả thời điểm phát sinh lẫn tiếp nhận để truy nguyên.
5. Không. Có thể là hai lần xử lý hợp lệ hoặc quét lặp; cần đối chiếu chặng, lần giao, chứng từ và bên giữ trước khi quyết định hiệu lực. Giữ dấu vết và mở ngoại lệ nếu chưa đủ căn cứ, không tự xóa lịch sử.
6. Người nhận chỉ cần phần hàng mình nhận và khoản mình trả. Bảng kê đầy đủ có thể chứa thông tin khách khác và ghi chú nội bộ, nên cấp bản rút gọn đúng quyền thay vì tiết lộ nguyên tuyến.

</details>

## Checklist nghiệm thu

- [ ] Tách được mã đơn, vận đơn, kiện và lần giao; thử một vận đơn nhiều kiện qua hai lần giao không mất liên kết.
- [ ] Mỗi chặng chỉ rõ chứng từ dự kiến, xác nhận thực nhận, người xác nhận và phạm vi chuyển giữ.
- [ ] Kết quả nhận thiếu hoặc thừa được lưu theo dòng kiện; số lần quét không được dùng thay số kiện duy nhất.
- [ ] Bảng kê đã chốt không bị sửa âm thầm; chứng từ bổ sung giữ bản gốc, thẩm quyền và phạm vi xác nhận mới.
- [ ] POD tham chiếu đúng lần giao và tập kiện; thiếu bằng chứng bắt buộc không thể chốt giao thành công.
- [ ] Giao một phần chỉ được chấp nhận theo chỉ dẫn; phần chưa giao có lý do và bên giữ tiếp theo.
- [ ] Chỉ dẫn COD có phiên bản; tổng phân bổ khớp nghĩa vụ hiện hành; cước không bị trộn vào COD nếu chưa có căn cứ.
- [ ] Gửi lại cùng sự kiện không tăng hàng hoặc tiền; hai sự kiện khác mã nhưng nghi trùng có luồng xem xét ngoại lệ.
- [ ] Sự kiện đến muộn có chuỗi hợp lệ không làm lùi kiện đã giao; xung đột thật có người xử lý thay vì bị bỏ qua.
- [ ] Thiết bị phân biệt chờ đồng bộ với đã chấp nhận; thử mất mạng và gửi lại không làm người nhận bị thu lần hai.
- [ ] Đối chiếu được số phải thu, đã thu và đã nộp; lệch tiền có hồ sơ riêng và không làm đổi bằng chứng thu gốc.
- [ ] Nhận lại kho và nhận hoàn người gửi có hai căn cứ khác nhau; bản chia sẻ cho người nhận không lộ dữ liệu khách khác.

## Ghi nhớ

Bộ chứng từ tốt không phải bộ có nhiều trang nhất. Đó là bộ đủ để người ở chặng tiếp theo nhận đúng hàng, hiểu đúng nghĩa vụ, xác nhận đúng phạm vi và để mọi ngoại lệ về hàng hoặc tiền đều có dấu vết cùng người chịu trách nhiệm xử lý.

## Tài liệu tham khảo

- [GS1 Logistic Label Guideline](https://ref.gs1.org/guidelines/logistic-label/): Tra cứu cấu trúc nhãn logistics, định danh đơn vị logistics và cách nối nhãn với luồng nhận/xuất. Không mặc định mã kiện nội bộ trong ví dụ là mã SSCC hoặc mọi doanh nghiệp đều đã áp dụng GS1.
- [GS1 EPCIS và Core Business Vocabulary](https://ref.gs1.org/epcis/): Tra cứu mô hình sự kiện để ghi nhận đối tượng, thời điểm, địa điểm và bối cảnh nghiệp vụ qua chuỗi cung ứng; dùng để đối chiếu các trường nhật ký quét ở mục 7, không thay thế quy tắc POD/COD của dịch vụ.
- [UN/CEFACT – Business Requirements Specification: Buy-Ship-Pay Reference Data Model](https://unece.org/trade/documents/2019/08/brs-buy-ship-pay-reference-data-model-bsp-rdm): Tra cứu mô hình tham chiếu liên kết dữ liệu mua bán, vận chuyển và thanh toán; hỗ trợ đối chiếu phạm vi đối tượng và luồng thông tin, không suy ra nghĩa vụ chứng từ pháp lý cho tình huống nội địa.

Các bảng quy tắc, tiêu chí nghiệm thu và số liệu trong bài là thiết kế minh họa cho giả định đã nêu, không phải tuyên bố rằng các nguồn trên bắt buộc áp dụng cùng một biểu mẫu hoặc chính sách giao một phần.
