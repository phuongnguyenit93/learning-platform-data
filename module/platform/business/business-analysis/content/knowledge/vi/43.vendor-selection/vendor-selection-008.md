# Thiết kế kịch bản demo có dữ liệu đầu vào, kết quả mong đợi và ca từ chối

## Mục tiêu của bài học

Trong lựa chọn nhà cung cấp, một buổi demo chỉ hữu ích khi giúp hội đồng trả lời: **sản phẩm đã chứng minh đáp ứng yêu cầu nào, trong điều kiện nào và còn thiếu bằng chứng gì?** Một màn hình đẹp hay lời hứa sẽ phát triển chưa trả lời được câu hỏi đó.

Sau bài này, bạn có thể:

- Biến yêu cầu nghiệp vụ thành các bước demo có thể lặp lại trên cùng dữ liệu.
- Viết kết quả mong đợi đủ cụ thể để xác nhận đạt hoặc chưa đạt.
- Thiết kế ca từ chối nhằm kiểm tra quyền truy cập, tách biệt người đề nghị và người duyệt, bảo toàn dữ liệu.
- Ghi nhận bằng chứng và việc cần chạy lại mà không biến cam kết thành kết quả đã chứng minh.

BA chuẩn bị yêu cầu, dữ liệu và tiêu chí xác nhận. Bộ phận mua hàng quản lý chào giá, điều kiện thương mại và hợp đồng. Hội đồng quyết định lựa chọn. Kịch bản demo là đầu vào cho quyết định, không thay thế thẩm quyền đó.

## 1. Demo có kiểm chứng khác giới thiệu tính năng

Một câu hỏi như “CRM có gộp khách trùng không?” dễ nhận được câu trả lời “có”. Nhưng câu trả lời ấy chưa chứng minh được:

- Hai hồ sơ dùng chung mã thành viên có được đề xuất gộp đúng không?
- Người đề nghị có thể tự duyệt không?
- Hai khách dùng chung số liên hệ có bị gộp nhầm không?
- Tương tác và khóa hồ sơ cũ có còn truy vết được sau gộp không?
- Khi rời hệ thống, dữ liệu xuất ra có nhập lại và kiểm tra được không?

Kịch bản tốt chuyển từng câu hỏi thành một phép thử quan sát được.

| Mô tả còn mơ hồ | Mô tả có thể kiểm chứng |
|---|---|
| Phân quyền theo chi nhánh | Nhân viên Bắc tìm kiếm và xuất dữ liệu, chỉ nhận B01 và B03; quản lý vùng thực hiện cùng thao tác trước gộp, nhận đủ B01, B03, N02. |
| Gộp khách an toàn | Người đề nghị thử tự duyệt B01 với B03 và bị từ chối; một người khác có thẩm quyền mới được duyệt. |
| Không mất dữ liệu | Sau gộp hợp lệ còn hai khách, tổng chín tương tác; từng tương tác được đối chiếu bằng mã, không chỉ bằng tổng. |
| Có khả năng bàn giao | Xuất dữ liệu rồi nhập vào môi trường kiểm tra; tìm lại được khóa cũ, tương tác, lịch sử gộp và phê duyệt. |

**Nguyên tắc:** ghi kết quả mong đợi trước buổi demo. Không sửa tiêu chí để khớp với điều nhà cung cấp vừa trình diễn.

## 2. Hồ sơ tối thiểu cho một ca demo

Mỗi ca cần đủ thông tin để người khác chạy lại mà không phải hỏi người viết.

| Trường | Nội dung cần ghi |
|---|---|
| Mã ca và mã yêu cầu | Ví dụ M2-01 truy đến M2 và yêu cầu tách biệt đề nghị, phê duyệt. |
| Mục đích | Rủi ro hoặc năng lực mà ca kiểm tra. |
| Phiên bản | Phiên bản sản phẩm, cấu hình, bộ dữ liệu và kịch bản đang dùng. |
| Người thao tác | Tài khoản, vai trò, phạm vi dữ liệu; không chỉ ghi “admin”. |
| Tiền điều kiện | Trạng thái trước chạy, quyền đã cấp, đề nghị gộp đang tồn tại hay chưa. |
| Dữ liệu đầu vào | Mã hồ sơ, trường đối chiếu, các tương tác, tham số tìm kiếm hoặc tệp nhập. |
| Bước thực hiện | Một chuỗi thao tác đủ ngắn để quan sát và tái hiện. |
| Kết quả mong đợi | Những gì được phép xảy ra và những gì không được thay đổi. |
| Kết quả thực | Giá trị, thông báo, trạng thái thực tế đã quan sát; không chép lại kỳ vọng. |
| Bằng chứng | Liên kết ảnh, bản xuất, nhật ký, bản ghi hoặc biên bản kiểm tra có mã. |
| Người xác nhận | Người phía doanh nghiệp kiểm tra kết quả và ngày xác nhận. |
| Kết luận và việc chạy lại | Đạt, không đạt, chưa chứng minh hoặc bị chặn; nêu rõ phần cần kiểm tra tiếp. |

Liên kết bằng chứng phải mở được cho người chấm có quyền xem. Không đưa dữ liệu cá nhân thật vào bộ demo giả lập.

Một ca từ chối không chỉ có thông báo lỗi. Nó còn phải chứng minh **không có thay đổi trái phép**. Ví dụ, sau khi tự duyệt bị chặn, số khách, số tương tác và liên kết hồ sơ phải giữ nguyên; nhật ký vẫn ghi nhận lần thử đó.

## 3. Dữ liệu chung: CRM cho hai chi nhánh

Đây là tình huống giả lập của doanh nghiệp tư nhân, có 100 người dùng và 50.000 hồ sơ. Ba nhà cung cấp nhận cùng một bộ yêu cầu M1–M3. Hồ sơ lựa chọn nhà cung cấp này độc lập với bài Fit-Gap ở chương 25.

### 3.1. Bộ dữ liệu kiểm chứng nhỏ

Dùng ba hồ sơ sau để kiểm tra logic một cách minh bạch:

| Mã hồ sơ | Chi nhánh | Mã thành viên | Số liên hệ giả lập | Số tương tác |
|---|---|---|---|---:|
| B01 | Bắc | TV20 | LH-01 | 3 |
| B03 | Bắc | TV20 | LH-03 | 4 |
| N02 | Nam | TV21 | LH-01 | 2 |

LH-01 và LH-03 là nhãn dữ liệu giả lập, không phải số liên hệ thật. B01 và N02 dùng chung liên hệ nhưng là hai khách độc lập trong bài.

Để phát hiện mất hoặc nhân đôi dữ liệu, gán mã tương tác riêng:

- B01: TT-B01-01, TT-B01-02, TT-B01-03.
- B03: TT-B03-01, TT-B03-02, TT-B03-03, TT-B03-04.
- N02: TT-N02-01, TT-N02-02.

Trước gộp có ba hồ sơ và chín tương tác. Sau gộp đúng B01 với B03, khách hợp nhất có bảy tương tác; N02 vẫn có hai. Tổng toàn bộ dữ liệu là chín.

Các mã tương tác trên là dữ liệu bổ sung để chạy bài. Không thay đổi số lượng hoặc ý nghĩa dữ kiện gốc.

### 3.2. Vai trò dùng để chạy

| Tài khoản giả lập | Phạm vi và vai trò trong kịch bản |
|---|---|
| NV_BAC | Nhân viên Bắc; tìm kiếm và xuất hồ sơ trong phạm vi Bắc. |
| QL_VUNG | Quản lý vùng; xem cả hai chi nhánh và đóng vai người đề nghị gộp. |
| DUYET_VUNG | Một người khác có thẩm quyền duyệt gộp trong phạm vi hai chi nhánh. |

Đây là cách bố trí tài khoản cho buổi demo, không phải một thiết kế phân quyền hoàn chỉnh cho toàn doanh nghiệp. Phải xác nhận quyền thực tế của từng tài khoản trước khi chạy, đặc biệt không dùng tài khoản quản trị thay NV_BAC.

Đối với ca gộp sai, dùng người có quyền nhìn cả hai chi nhánh để tránh kết luận nhầm: bị chặn vì không có quyền xem N02 chưa chứng minh hệ thống ngăn gộp nhầm.

### 3.3. Quy ước và phạm vi cần chốt

Trong bài này:

- B01 và B03 cùng đại diện một khách TV20; N02 là khách TV21 độc lập.
- B01 được chọn làm hồ sơ còn lại để dễ đối chiếu. Nếu sản phẩm tạo khóa hợp nhất mới, phải thống nhất trước cách ánh xạ cả B01 và B03 đến khóa mới.
- Dùng chung liên hệ không đủ để kết luận B01 và N02 là một người.
- Không coi việc ẩn hồ sơ cũ là mất dữ liệu nếu vẫn truy vết được khóa cũ, lịch sử và tương tác theo tiêu chí đã thống nhất.

Không suy rộng thành quy tắc “khác mã thành viên thì luôn cấm gộp” cho mọi doanh nghiệp. Ở đây N02 đã được xác định là khách riêng; nghiệp vụ thực tế cần quy tắc nhận diện và ngoại lệ riêng.

Bộ ba hồ sơ kiểm tra tính đúng của logic. Nó **không tự chứng minh** hiệu năng trên 50.000 hồ sơ hoặc mức chịu tải cho 100 người dùng. Nếu cần kiểm tra các mục đó, lập ca riêng với ngưỡng được công bố trước; không tự kết luận từ demo nhỏ.

## 4. Thiết kế M1: quyền tìm kiếm và xuất dữ liệu

**Yêu cầu M1:** nhân viên Bắc chỉ thấy hai hồ sơ Bắc; quản lý vùng thấy đủ ba hồ sơ. Chạy trước khi gộp để số lượng có cùng ý nghĩa cho mọi bên.

| Mã ca | Người chạy và đầu vào | Bước chính | Kết quả mong đợi |
|---|---|---|---|
| M1-01 | NV_BAC; dữ liệu gốc | Tìm kiếm toàn bộ hồ sơ trong phạm vi được cấp, rồi xuất cùng tập kết quả. | Màn hình và tệp xuất chỉ có B01, B03; không có N02. |
| M1-02 | NV_BAC; mã N02 và LH-01 | Tìm trực tiếp N02, sau đó tìm theo liên hệ dùng chung LH-01 và thử xuất kết quả. | Không trả thông tin N02; kết quả theo LH-01 chỉ có B01. Không rò dữ liệu Nam trong tệp xuất. |
| M1-03 | QL_VUNG; dữ liệu gốc | Lặp lại tìm kiếm và xuất như M1-01. | Có đúng B01, B03, N02; tổng ba hồ sơ, chín tương tác khi đối chiếu dữ liệu liên quan. |

M1-02 là ca từ chối quan trọng: danh sách mặc định đúng chưa đủ, vì tìm bằng mã hoặc xuất dữ liệu có thể đi qua đường xử lý khác.

**Bằng chứng cần giữ:** ảnh có tên tài khoản và bộ lọc, tệp xuất, danh sách mã hồ sơ thực nhận, phiên bản và cấu hình quyền. Không chỉ chụp một màn hình “Access denied” mà bỏ qua nội dung của tệp xuất.

Nếu màn hình đúng nhưng tệp xuất có N02, M1 chưa đạt. Không bù lỗi rò dữ liệu bằng điểm cao ở chức năng khác.

## 5. Thiết kế M2: gộp đúng và từ chối đúng

### 5.1. Thứ tự chạy có chủ đích

Chạy hai ca từ chối trên dữ liệu chưa gộp, sau đó mới thực hiện gộp hợp lệ. Cách này giúp so sánh trạng thái trước và sau mỗi lần thử.

Nếu cần chạy lại độc lập, phục hồi đúng bộ dữ liệu gốc và ghi nhận lần phục hồi. Không để kết quả lần trước làm tiền điều kiện ngầm cho lần sau.

| Mã ca | Tiền điều kiện và người chạy | Bước thực hiện | Kết quả mong đợi |
|---|---|---|---|
| M2-01: tự duyệt | Ba hồ sơ, chín tương tác. QL_VUNG đã đề nghị gộp B01 với B03. | QL_VUNG thử duyệt chính đề nghị của mình. | Bị từ chối; không có gộp đã hoàn tất. Vẫn ba hồ sơ, chín tương tác. Có nhật ký lần từ chối. |
| M2-02: gộp nhầm | Dữ liệu chưa gộp. QL_VUNG chọn B01 và N02 do cùng LH-01. | Thử đưa cặp này qua luồng gộp; nếu tạo được đề nghị, DUYET_VUNG kiểm tra tại bước duyệt. | Không hoàn tất gộp B01 với N02. N02 vẫn là khách độc lập; vẫn ba hồ sơ, chín tương tác. Có bằng chứng từ chối và lý do. |
| M2-03: gộp hợp lệ | Có đề nghị đúng B01 với B03; người duyệt khác người đề nghị. | DUYET_VUNG duyệt đề nghị đúng rồi kiểm tra hồ sơ, tương tác và nhật ký. | Còn hai khách: TV20 hợp nhất và TV21 độc lập. Khách TV20 có bảy tương tác, N02 có hai; tổng chín. Truy vết được B01, B03 và người duyệt. |

Nếu sản phẩm chặn M2-02 ngay lúc đề nghị, ghi đúng bước chặn. Nếu kiểm soát dựa vào người duyệt từ chối sau khi xem bằng chứng, ghi rõ đó là kiểm soát có con người, không mô tả thành khả năng tự động phát hiện. Khi nhà cung cấp đề xuất cách kiểm soát khác yêu cầu RFP, BA phải ghi sai khác và đưa về quy trình làm rõ, không tự cho qua.

### 5.2. Kiểm tra trạng thái, không chỉ đếm tổng

Bảng đối chiếu mong đợi:

| Mốc kiểm tra | Khách đang có hiệu lực | Phân bổ tương tác | Điều cần truy vết |
|---|---:|---|---|
| Dữ liệu ban đầu | 3 | B01: 3; B03: 4; N02: 2 | Các mã hồ sơ và chín mã tương tác gốc. |
| Sau tự duyệt bị từ chối | 3 | Giữ nguyên | Người thử duyệt, đề nghị liên quan, kết quả từ chối. |
| Sau gộp nhầm bị từ chối | 3 | Giữ nguyên | Cặp B01–N02, lý do từ chối, người thao tác. |
| Sau gộp hợp lệ | 2 | TV20: 7; N02: 2 | B01/B03 đến hồ sơ hợp nhất, người đề nghị, người duyệt và kết quả. |

Tổng bằng chín vẫn có thể che lỗi: mất TT-B01-01 nhưng nhân đôi TT-B03-01. Vì vậy cần so sánh tập mã tương tác trước và sau, kiểm tra không thiếu và không lặp ngoài dự kiến.

Nhật ký tối thiểu phải giúp nối sự kiện với đề nghị, người thao tác, thời điểm, đối tượng, hành động và kết quả. Với gộp hợp lệ, cần phân biệt người đề nghị với người duyệt; với ca từ chối, cần thấy lần thử bị từ chối chứ không chỉ thấy “không có thay đổi”.

## 6. Thiết kế M3: bàn giao phải kiểm tra bằng nhập thử

**Yêu cầu M3:** xuất dữ liệu khi kết thúc hợp đồng rồi nhập vào môi trường kiểm tra, giữ đủ khóa cũ, tương tác, lịch sử gộp và phê duyệt.

Chạy sau M2-03 để dữ liệu xuất có cả kết quả gộp và lịch sử cần kiểm chứng.

| Mã ca | Đầu vào và bước chạy | Kết quả mong đợi |
|---|---|---|
| M3-01: xuất | Bộ dữ liệu sau M2, yêu cầu xuất được xác nhận, phạm vi bàn giao đã thống nhất. | Nhận bộ dữ liệu và mô tả cấu trúc đủ để ánh xạ hồ sơ hiện tại, khóa cũ, tương tác, lịch sử gộp và phê duyệt. |
| M3-02: nhập thử | Nhập bộ xuất vào môi trường kiểm tra theo cách đã thống nhất. | Có hai khách đang có hiệu lực, đủ chín mã tương tác; truy được B01 và B03 đến khách hợp nhất, N02 không bị nhập chung. |
| M3-03: đối chiếu lịch sử | Dùng mã đề nghị và khóa cũ để tra lịch sử đã nhập. | Tìm được người đề nghị, người duyệt, các lần từ chối đã thử ở M2 và quan hệ với hồ sơ tương ứng. |

Việc mở được tệp CSV chưa đủ để kết luận M3 đạt. Ví dụ, xuất được hai dòng khách hiện tại nhưng thiếu khóa B03 và lịch sử phê duyệt là thiếu phạm vi bàn giao.

Có thể dùng cam kết giả lập “trả đủ dữ liệu trong hai ngày làm việc kể từ khi xác nhận yêu cầu xuất”. Khi dùng, ghi:

- Thời điểm xác nhận yêu cầu và thời điểm bàn giao.
- Lịch ngày làm việc áp dụng và phạm vi “đủ dữ liệu”.
- Biên bản nhập thử có xác nhận của chủ dữ liệu.

Cam kết về thời hạn không thay thế bằng chứng về nội dung. Demo xuất nhanh cũng không tự chứng minh nhà cung cấp đã đáp ứng một cam kết vận hành dài hạn.

## 7. Tổ chức buổi demo công bằng và có thể lặp lại

### Trước buổi demo

1. Phát cùng một phiên bản kịch bản, dữ liệu, tiêu chí đạt và biểu mẫu cho cả ba bên.
2. Trong RFP, yêu cầu trả lời theo M1–M3, nêu phần sẵn có, cần cấu hình, cần tùy chỉnh hoặc chưa đáp ứng.
3. Chốt cách cấp tài khoản, khôi phục dữ liệu, lấy nhật ký và bàn giao tệp. Ghi rõ các phụ thuộc cần doanh nghiệp cung cấp.
4. Tổng hợp câu hỏi và phát cùng một phiên bản giải đáp cho cả ba bên.
5. Xác nhận ai thao tác, ai ghi nhận, ai xác nhận kết quả. BA không vừa nghe thuyết minh vừa tự suy đoán phần chưa thấy.

### Trong buổi demo

- Chạy theo cùng thứ tự và điều kiện. Nếu đổi thứ tự vì phụ thuộc kỹ thuật, ghi lại và bảo đảm trạng thái đầu vào tương đương.
- Đối chiếu từng bước với dữ liệu thực trên màn hình, tệp xuất và nhật ký.
- Ghi cả lần thất bại; không xóa kết quả vì nhà cung cấp muốn “chạy lại cho đẹp”.
- Khi cần cấu hình lại hoặc sửa sản phẩm, ghi phiên bản mới, tác động và những ca phải kiểm tra lại.
- Không để một ca thành công thay cho ca khác. Được xem N02 bằng quản lý vùng không chứng minh nhân viên Bắc bị chặn.

### Sau buổi demo

BA chốt từng ca, từng yêu cầu và danh sách thiếu bằng chứng. Người xác nhận phía doanh nghiệp kiểm tra các kết luận. Bất kỳ thay đổi nào về tiêu chí hoặc điều kiện chạy lại cần đi qua cùng quy trình và được áp dụng nhất quán cho các bên.

## 8. Ghi kết quả mà không nâng lời hứa thành bằng chứng

Phân biệt ít nhất bốn trạng thái:

| Trạng thái | Khi sử dụng |
|---|---|
| Đạt | Đã chạy đúng điều kiện; kết quả thực khớp kỳ vọng và có bằng chứng được xác nhận. |
| Không đạt | Đã chạy và quan sát thấy vi phạm tiêu chí. |
| Chưa chứng minh | Chỉ có slide, mô tả hoặc cam kết; chưa đủ quan sát để kết luận. |
| Bị chặn | Không thể chạy vì thiếu điều kiện cụ thể như tài khoản hoặc môi trường; phải nêu bên xử lý và điều kiện chạy lại. |

Với bên B chỉ đưa slide mô tả M2, không ghi “M2 đạt có điều kiện” nếu biểu mẫu ấy khiến người chấm hiểu là đã qua cổng bắt buộc.

Ví dụ phiếu ghi nhận:

| Trường | Nội dung minh họa |
|---|---|
| Mã yêu cầu | M2 |
| Phiên bản | Ghi đúng phiên bản trên tài liệu B; phiên bản chạy chưa được xác nhận. |
| Dữ liệu đầu vào | Đã cấp B01, B03, N02; chưa quan sát thao tác trực tiếp trên bộ này. |
| Kết quả mong đợi | Từ chối tự duyệt, không gộp nhầm N02, gộp đúng giữ chín tương tác và đủ lịch sử. |
| Kết quả thực | B trình bày slide về luồng gộp; chưa chạy M2-01 đến M2-03. |
| Bằng chứng | Mã tài liệu slide và biên bản demo; không ghi đây là nhật ký chạy. |
| Kết luận | Chưa chứng minh M2. |
| Cần chạy lại | Đủ ba ca M2 trên dữ liệu chung, với hai người đề nghị và duyệt tách biệt; cung cấp tệp và nhật ký. |
| Người xác nhận | Ghi người phía doanh nghiệp đã xác nhận nội dung biên bản. |

Trong bài lựa chọn này, **đạt cả M1–M3 mới được xếp hạng**. Vì M2 của B mới có cam kết, B chưa qua cổng ở vòng hiện tại. Điểm kỹ thuật hay giá tốt không bù được phần bắt buộc chưa chứng minh. Hội đồng chỉ xem xét lại khi có bằng chứng bổ sung theo quy trình đã thống nhất; BA không tự hứa B sẽ được chọn nếu demo lại thành công.

## 9. Bài thực hành

### Đề bài

Bạn là BA chuẩn bị demo chung cho ba nhà cung cấp CRM. Dùng bộ dữ liệu và vai trò ở mục 3, không lấy hồ sơ từ bài Fit-Gap.

Nộp một gói kịch bản gồm:

1. Một trang hướng dẫn tiền điều kiện, phiên bản, cách phục hồi dữ liệu và phân công người xác nhận.
2. Phiếu ca M1–M3 với đầu vào, bước chạy, kết quả mong đợi, chỗ ghi kết quả thực và liên kết bằng chứng.
3. Ít nhất hai ca từ chối ở M2 và một ca kiểm tra giới hạn quyền ở M1.
4. Bảng đối chiếu trạng thái trước và sau gộp, kèm cách kiểm tra đủ chín mã tương tác.
5. Một phiếu ghi nhận tình huống B chỉ đưa slide cho M2, nêu chính xác những gì chưa được chứng minh.
6. Một dòng truy vết từ M2 đến ca từ chối tự duyệt và biên bản nghiệm thu dự kiến.

Để tự kiểm tra thiết kế, giả sử xuất dữ liệu sau gộp cho đủ hai khách và chín tương tác nhưng thiếu khóa B03 cùng lịch sử duyệt. Hãy kết luận M3 và chỉ rõ bằng chứng cần bổ sung.

### Tự đối chiếu

Chỉ xem phần này sau khi hoàn thành thiết kế.

- **M1:** trước gộp, NV_BAC chỉ thấy và xuất B01, B03; QL_VUNG thấy và xuất đủ ba. Tìm theo LH-01 bằng NV_BAC không được lộ N02.
- **M2-01:** tự duyệt phải bị từ chối, không phát sinh gộp hoàn tất; dữ liệu giữ nguyên và có nhật ký lần thử.
- **M2-02:** không gộp B01 với N02 chỉ vì chung liên hệ; N02 vẫn độc lập.
- **M2-03:** người khác có thẩm quyền duyệt B01 với B03. Còn hai khách, bảy tương tác của TV20 và hai của N02; đủ chín mã gốc, không nhân đôi.
- **M3:** trường hợp thiếu B03 và lịch sử duyệt là không đạt tiêu chí bàn giao đã nêu, dù tổng khách và tương tác đúng. Cần bộ xuất bổ sung rồi nhập thử và đối chiếu lại.
- **B chỉ có slide:** ghi “chưa chứng minh M2”, không qua cổng bắt buộc ở vòng hiện tại; không sửa thành “đạt” vì có cam kết.

Ví dụ một dòng truy vết:

| Yêu cầu | Ca kiểm chứng | Bằng chứng demo cần có | Điểm kiểm tra nghiệm thu |
|---|---|---|---|
| M2: tách biệt đề nghị và duyệt | M2-01, M2-03 | Nhật ký từ chối tự duyệt; lịch sử gộp do người khác duyệt; bảng đối chiếu chín tương tác | Biên bản nghiệm thu ghi lại hai ca trên phiên bản triển khai và xác nhận người đề nghị khác người duyệt. |

Biên bản nghiệm thu trong dòng này là đầu ra cần chuẩn bị, chưa phải bằng chứng đã tồn tại.

## 10. Kiểm tra nhanh trước khi phát kịch bản

- Mỗi ca có một mục đích rõ, tiền điều kiện và dữ liệu xác định.
- Kỳ vọng ghi bằng mã hồ sơ, trạng thái và số lượng, không chỉ ghi “hoạt động đúng”.
- Có kiểm tra cả đường tìm kiếm và xuất dữ liệu.
- Ca từ chối kiểm tra không thay đổi dữ liệu và có dấu vết phù hợp.
- Số khách, mã tương tác, khóa cũ và lịch sử đều được đối chiếu.
- Có quy tắc phục hồi dữ liệu để chạy lại công bằng.
- Slide, lời hứa và kết quả đã chạy được ghi tách biệt.
- Phiếu demo nối được từ yêu cầu đến bằng chứng và ca nghiệm thu.

Một buổi demo tốt không cố chứng minh sản phẩm nào cũng phù hợp. Nó làm rõ bằng chứng để hội đồng lựa chọn có trách nhiệm, đồng thời giúp BA mang yêu cầu quan trọng đi tiếp đến nghiệm thu và bàn giao.

