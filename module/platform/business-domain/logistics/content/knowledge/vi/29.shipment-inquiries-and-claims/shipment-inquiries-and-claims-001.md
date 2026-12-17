# Tiếp nhận tra soát theo đơn, kiện, vận đơn hoặc khoản thu hộ

> **Trọng tâm bài học:** Xác định đúng đơn, kiện, vận đơn, lần giao hoặc khoản COD được phản ánh để lập hồ sơ tra soát và giao đúng đầu mối. **Nguyên tắc cốt lõi:** Giữ riêng lời phản ánh, dữ kiện đã xác minh và điểm còn mâu thuẫn; tiếp nhận hồ sơ không tự xác nhận thất lạc, bồi thường, đổi trạng thái hàng hay sửa tiền.

## Mục tiêu học tập

- Phân biệt đơn hàng, kiện hàng, vận đơn, lần giao và khoản thu hộ trong một hồ sơ tra soát.
- Xác định dữ liệu tối thiểu để tiếp nhận mà không buộc người gửi cung cấp những mã họ không có.
- Dùng nhật ký quét mã, bằng chứng giao hàng và bảng kê COD để ghi nhận mâu thuẫn cần xác minh.
- Mô tả quy tắc tiếp nhận đối với giao một phần, quét trùng, dữ liệu đến muộn, mất kết nối và lệch tiền.
- Viết tiêu chí nghiệm thu bảo đảm hồ sơ được chuyển đúng nơi nhưng không làm thay đổi sai trạng thái hàng hóa hay số dư tiền.

## Phạm vi của nghiệp vụ tiếp nhận

Một yêu cầu “kiểm tra giúp đơn này” có thể đang nói về bốn việc rất khác nhau: thiếu một kiện, vận đơn hiển thị sai, một lần giao bị phản ánh hoặc một khoản thu hộ chưa được đối soát. Nếu tiếp nhận sai đối tượng, bộ phận xử lý có thể tìm đúng vận đơn nhưng trả lời sai kiện, hoặc cộng cả tiền chưa thu vào số tiền đang bị thiếu.

Bài học tập trung vào cách phân tích nghiệp vụ **tiếp nhận và định tuyến tra soát** trong logistics: nhận yêu cầu, xác định đúng đối tượng, lưu bằng chứng ban đầu, phân loại và chuyển cho đầu mối có trách nhiệm. Tiếp nhận không đồng nghĩa với kết luận thất lạc, xác nhận giao thành công hoặc chấp thuận bồi thường.

### Tra soát, khiếu nại và yêu cầu bồi thường không phải một kết luận duy nhất

Trong bài này, sử dụng cách phân biệt nghiệp vụ sau:

| Loại yêu cầu | Người yêu cầu muốn biết hoặc muốn xử lý gì? | Việc cần làm khi tiếp nhận |
|---|---|---|
| Tra soát | Kiện đang ở đâu, ai giữ, vì sao trạng thái khác thực tế, tiền đã được ghi nhận chưa? | Xác định đối tượng, câu hỏi cần trả lời và nguồn dữ liệu cần kiểm tra |
| Khiếu nại | Phản ánh một kết quả hoặc cách phục vụ không đúng cam kết, yêu cầu giải quyết | Ghi rõ nội dung phản ánh, mong muốn xử lý và bằng chứng ban đầu |
| Đề nghị bồi thường | Đề nghị một khoản bù đắp cho thiệt hại được trình bày | Ghi nhận đề nghị và chuyển quy trình đánh giá phù hợp; chưa xác nhận đủ điều kiện hoặc mức chi trả |

Người dùng không phải tự chọn đúng thuật ngữ để được tiếp nhận. Câu “tôi khiếu nại vì chưa nhận được tiền” vẫn cần được làm rõ là chưa thu từ người nhận, chưa chốt đối soát hay đã chốt nhưng chưa chuyển cho người gửi.

**Đầu ra đạt yêu cầu của bước tiếp nhận** là một mã hồ sơ có phạm vi rõ, trạng thái xử lý rõ, đầu mối tiếp theo và thông tin còn thiếu. Không phải hồ sơ nào cũng đủ bằng chứng để xử lý nội dung ngay, nhưng hệ thống phải phân biệt được “đã ghi nhận yêu cầu” với “đã xác định được lô hàng cần tra soát”.

### Giả định dùng trong các ví dụ

Các ví dụ là tình huống học tập hư cấu về hàng hóa thông thường, không nguy hiểm. Mã hàng, cách chia COD, phân công và quy tắc đều là giả định của doanh nghiệp A, không phải chính sách của một hãng vận chuyển hay quy định pháp luật.

Doanh nghiệp A cho phép một đơn hàng có nhiều kiện; trong ví dụ, một vận đơn có thể bao phủ nhiều kiện của cùng đơn. Mỗi lần giao có mã riêng. COD được phân bổ theo từng kiện và được phê duyệt trước khi giao. Với doanh nghiệp dùng một vận đơn cho một kiện, cần thay quan hệ dữ liệu tương ứng, không áp dụng máy móc mô hình này.

## Chọn đúng đối tượng trước khi chọn bộ phận xử lý

### Năm đối tượng cần phân biệt

| Đối tượng | Ý nghĩa nghiệp vụ | Câu hỏi tra soát tiêu biểu | Lỗi tiếp nhận thường gặp |
|---|---|---|---|
| Đơn hàng | Yêu cầu mua bán hoặc giao hàng của khách hàng; có thể gồm nhiều mặt hàng và nhiều kiện | “Đơn này còn thiếu món nào?” | Dùng trạng thái một kiện để kết luận toàn đơn đã giao |
| Kiện hàng | Đơn vị vật lý được đóng gói, dán mã và bàn giao trong mạng lưới | “Kiện thứ hai đang ở kho hay trên tuyến?” | Tìm theo đơn nhưng không xác định kiện bị phản ánh |
| Vận đơn | Hồ sơ vận chuyển có mã tham chiếu, phạm vi hàng và thông tin dịch vụ theo cách tổ chức của doanh nghiệp | “Vận đơn báo hoàn tất có đúng không?” | Mặc định một vận đơn luôn là một kiện |
| Lần giao | Một lần thực hiện giao có thời điểm, người thực hiện, kết quả và bằng chứng riêng | “Tài xế nói đã gọi trong lần giao nào?” | Gộp lần giao thất bại với lần giao thành công sau đó |
| Khoản thu hộ | Nghĩa vụ hoặc giao dịch thu, ghi nhận, đối soát, chuyển trả tiền theo phạm vi được xác định | “600.000 đồng đã thu được chuyển trả đủ chưa?” | Xem số COD phải thu là số tiền chắc chắn đã thu |

Một mã nhập vào là **điểm bắt đầu tìm kiếm**, chưa chắc là phạm vi kết luận. Mã đơn có thể dẫn đến hai kiện; mã vận đơn có thể dẫn đến nhiều lần giao; một dòng chuyển tiền có thể phân bổ cho nhiều khoản thu.

Ví dụ quan hệ của doanh nghiệp A:

```text
Đơn DH-2301
└── Vận đơn VD-8001
    ├── Kiện K-01
    │   └── Lần giao LG-01 → bằng chứng giao → khoản thu TT-01
    └── Kiện K-02
        └── Lần giao LG-02 → kết quả chưa giao được

Khoản thu TT-01 → dòng phân bổ chuyển trả trong bảng kê BK-17
```

Bảng kê không thay thế mã khoản thu. Một bảng kê có thể chứa nhiều dòng. Khi tra soát một dòng, cần liên kết đúng dòng và khoản thu, không lấy tổng tiền của cả bảng kê để so với một kiện.

### Điểm vào khác nhau, hồ sơ vẫn cần cùng một ngữ nghĩa

| Điểm vào của người yêu cầu | Cần làm rõ trước khi chuyển xử lý | Phạm vi không được tự suy diễn |
|---|---|---|
| Mã đơn | Đơn thuộc người gửi nào; kiện hoặc mặt hàng nào bị phản ánh; toàn bộ hay một phần | Không mặc định mọi kiện trong đơn đều gặp sự cố |
| Mã kiện | Kiện gắn với vận đơn và đơn nào tại thời điểm sự kiện; chặng hoặc bàn giao nào liên quan | Không coi một mã quét hợp lệ là bằng chứng đã giao cho người nhận |
| Mã vận đơn | Vận đơn gồm những kiện nào; phản ánh trạng thái chung hay một lần giao cụ thể | Không dùng nhãn tổng hợp “Đã giao” để bỏ qua kiện chưa đủ bằng chứng |
| Khoản COD | Là tiền phải thu, đã thu, đã chốt hay đã chuyển; mã khoản thu, dòng bảng kê hoặc kỳ đối soát nào | Không tìm duy nhất theo số tiền vì nhiều giao dịch có thể cùng số tiền |
| Chưa có mã nội bộ | Có mã tham chiếu người gửi, ngày gửi, thông tin liên hệ được phép dùng hoặc chứng từ nào để khoanh vùng | Không chọn đại một kết quả gần giống rồi gắn vào hồ sơ |

Nếu có nhiều kết quả phù hợp, ghi nhận danh sách ứng viên trong phạm vi quyền truy cập, yêu cầu thêm thông tin phân biệt và để hồ sơ ở trạng thái chờ xác định đối tượng. Không tiết lộ chi tiết của các vận đơn không thuộc người yêu cầu để họ “chọn thử”.

## Thông tin phải giữ ngay lúc tiếp nhận

### Tách điều người yêu cầu nói khỏi điều hệ thống đã xác nhận

Một hồ sơ cần lưu riêng ba lớp thông tin:

1. **Phản ánh gốc:** lời trình bày và mong muốn của người yêu cầu, ví dụ “tôi mới nhận một trong hai kiện”.
2. **Dữ kiện đã quan sát:** nguồn cụ thể đang hiển thị điều gì, ví dụ ứng dụng hiển thị vận đơn hoàn tất; nhật ký có một sự kiện giao thành công của K-01.
3. **Điểm cần xác minh:** mâu thuẫn hoặc khoảng trống, ví dụ chưa có bằng chứng giao K-02; chưa xác định nguyên nhân thiếu 50.000 đồng.

Không đổi “khách phản ánh mất hàng” thành “đã mất hàng” trong loại kết luận. Không đổi “chưa tìm thấy dữ liệu giao” thành “chắc chắn chưa từng giao”.

### Bộ dữ liệu tiếp nhận đề xuất

| Nhóm dữ liệu | Nội dung nên có | Quy tắc nghiệp vụ |
|---|---|---|
| Định danh hồ sơ | Mã hồ sơ, thời điểm nhận, kênh nhận, mã yêu cầu của kênh nếu có | Mã hồ sơ phải dùng được để theo dõi dù chưa xác định xong vận đơn |
| Người yêu cầu | Vai trò người gửi/người nhận/đại diện, thông tin liên hệ cần thiết, kết quả xác minh quyền | Người phản ánh không mặc nhiên là người được nhận tiền hoặc được xem mọi thông tin |
| Đối tượng tham chiếu | Loại mã người dùng cung cấp, giá trị gốc, định danh nội bộ đã đối chiếu | Giữ giá trị gốc; phân biệt mã do người dùng nhập với mã đã xác nhận |
| Phạm vi vấn đề | Đơn, kiện, vận đơn, lần giao, khoản thu; chặng hoặc bàn giao liên quan | Có một đối tượng chính và các đối tượng liên quan; không gắn toàn bộ đơn nếu chỉ phản ánh một kiện |
| Nội dung | Điều xảy ra, thời điểm người yêu cầu quan sát, kết quả mong muốn | Không ép chọn “mất hàng” chỉ vì chưa biết vị trí kiện |
| Bằng chứng | Nhật ký, POD, ảnh, biên nhận, bảng kê; mã nguồn và thời điểm lấy dữ liệu | Lưu tham chiếu và phiên bản/ảnh chụp phù hợp, tránh chỉ lưu màn hình trạng thái hiện tại |
| Phân loại | Nhóm vấn đề, mức ảnh hưởng, lý do ưu tiên, đầu mối dự kiến | Dựa trên hậu quả vận hành và bằng chứng, không chỉ dựa vào tên kênh gửi |
| Trạng thái tiếp nhận | Đã xác định đối tượng hay chưa; dữ liệu còn thiếu; bước tiếp theo | Phân biệt việc thiếu hồ sơ bổ sung với việc chưa có đơn vị nhận xử lý |
| Liên kết | Hồ sơ cũ, hồ sơ liên quan, mã liên hệ của cùng cuộc gọi | Liên kết để không điều tra lặp nhưng vẫn giữ riêng các vấn đề khác trách nhiệm |
| Theo dõi | Đơn vị sở hữu, thời điểm bàn giao, mốc phản hồi áp dụng | Không hứa ngày giải quyết cuối cùng nếu mới xác nhận thời điểm cập nhật tiếp theo |

Nội dung bắt buộc phụ thuộc trạng thái. Để ghi nhận ban đầu, có thể chỉ cần kênh phản hồi, nội dung và ít nhất một manh mối tìm kiếm. Để chuyển xử lý một khoản COD cụ thể, cần xác định được khoản tiền hoặc phạm vi đối soát đủ rõ. Thiếu ảnh mở kiện không phải lý do từ chối ghi nhận một phản ánh về tiền thu hộ.

### Dữ liệu quan hệ cần bảo toàn

Mô hình hồ sơ có thể dùng các trường nghiệp vụ sau, không bắt buộc triển khai đúng tên kỹ thuật:

```text
HoSoTraSoat
  ma_ho_so
  thoi_diem_tiep_nhan
  nguoi_yeu_cau_va_vai_tro
  ket_qua_xac_minh_quyen
  noi_dung_goc
  loai_van_de
  doi_tuong_chinh {loai, ma_noi_bo}
  doi_tuong_lien_quan[] {loai, ma_noi_bo, vai_tro_lien_quan}
  bang_chung[] {nguon, ma_ban_ghi, thoi_diem_lay, pham_vi, tinh_trang_xac_minh}
  diem_mau_thuan[]
  thong_tin_can_bo_sung[]
  don_vi_so_huu
  trang_thai_ho_so
  moc_cap_nhat_tiep_theo
  ho_so_lien_quan[]
  lich_su_thay_doi[]
```

Nếu chưa xác định đối tượng, `doi_tuong_chinh` chưa được coi là đã xác thực. Hệ thống cần thể hiện rõ trạng thái này, thay vì tạo mã kiện giả để vượt qua điều kiện bắt buộc nhập.

## Luồng tiếp nhận từ yêu cầu đến đầu mối xử lý

### Bước 1: Ghi nhận yêu cầu và xác minh phạm vi được phép cung cấp

Ghi thời điểm nhận, kênh, nội dung gốc và thông tin đủ để phản hồi. Xác minh người yêu cầu theo chính sách của doanh nghiệp trước khi cung cấp lịch sử chi tiết, ảnh POD hoặc số liệu chuyển trả tiền.

Có thể ghi nhận một phản ánh khi chưa xác minh xong quyền truy cập, nhưng chỉ phản hồi thông tin tiếp nhận chung. Không yêu cầu mật khẩu, mã OTP ngân hàng hoặc thông tin thẻ đầy đủ để tra soát COD.

### Bước 2: Định danh và mở rộng quan hệ vừa đủ

Tra cứu theo mã đã nhận trong phạm vi chủ hàng/tài khoản phù hợp. Hiển thị các kiện hoặc khoản thu cần thiết để người tiếp nhận chọn đúng phạm vi. Đối chiếu ít nhất các thuộc tính phân biệt có sẵn, chẳng hạn mã tham chiếu của người gửi và ngày gửi, trước khi gắn kết quả.

Khi người yêu cầu chỉ biết “đơn có hai thùng, thiếu thùng nhỏ”, lưu lời mô tả và đối chiếu danh sách đóng kiện. Nếu chưa xác định thùng nhỏ tương ứng mã kiện nào, không đánh dấu ngẫu nhiên K-01 là bị thiếu.

### Bước 3: Xác định câu hỏi nghiệp vụ cần được trả lời

Câu hỏi phải đủ cụ thể để đơn vị nhận việc biết cần kiểm tra gì:

- Vị trí: “Điểm bàn giao hợp lệ gần nhất của K-02 là đâu, đơn vị nào đang chịu trách nhiệm xác minh?”
- Giao nhận: “Lần giao LG-01 có bằng chứng phù hợp với K-01 và người nhận không?”
- Trạng thái: “Vì sao VD-8001 được tổng hợp hoàn tất khi K-02 chưa có kết quả giao thành công hợp lệ?”
- Tiền: “Khoản TT-01 đã thu 600.000 đồng nhưng dòng chuyển trả được phân bổ mới là 550.000 đồng; phần chênh lệch được giải thích bởi bản ghi nào?”

“Kiểm tra đơn gấp” chưa phải câu hỏi đủ để phân công. Người tiếp nhận cần hỏi rõ vấn đề, không tự chuyển thành một loại khiếu nại bất kỳ.

### Bước 4: Kiểm tra hồ sơ trùng và bằng chứng ban đầu

Tìm hồ sơ đang mở có cùng đối tượng, cùng bản chất vấn đề và cùng sự việc. Nếu người nhận gọi lại về cùng kiện sau khi người gửi đã mở hồ sơ, có thể thêm lượt liên hệ và bằng chứng vào hồ sơ chính theo quyền cho phép. Không để việc hợp nhất làm lộ nội dung riêng của người gửi cho người nhận.

Nếu cùng vận đơn nhưng một yêu cầu hỏi thiếu kiện, yêu cầu khác hỏi chênh lệch COD, đó không phải hồ sơ trùng chỉ vì cùng mã vận đơn. Có thể tạo hai hồ sơ liên quan, với đầu mối và kết quả cần trả lời khác nhau.

### Bước 5: Phân tuyến và bàn giao có xác nhận

| Nhóm vấn đề | Đầu mối điều tra ban đầu trong mô hình hư cấu | Gói thông tin cần chuyển |
|---|---|---|
| Chưa rõ vị trí, thiếu quét ở kho hoặc trung chuyển | Điều phối vận hành phối hợp điểm bàn giao liên quan | Mã kiện, chuỗi quét đã có, lần bàn giao cuối, khoảng trống cần xác minh |
| Phản ánh kết quả lần giao, POD không khớp | Điều phối giao nhận | Mã kiện, mã lần giao, nội dung phản ánh, tham chiếu POD và nhật ký liên hệ được phép dùng |
| Trạng thái tổng hợp sai, quét trùng, dữ liệu đến muộn | Chủ quy trình vận hành; phối hợp hỗ trợ hệ thống khi cần | Mã sự kiện, thời điểm xảy ra/đồng bộ, tác động lên vận hành và trạng thái đang hiển thị |
| Chênh lệch đã thu, đối soát hoặc chuyển trả COD | Bộ phận đối soát tiền | Khoản thu, dòng bảng kê, số phải thu/đã thu/đã chuyển và phạm vi kỳ đối soát |

Đơn vị sở hữu hồ sơ chịu trách nhiệm phối hợp đến khi có kết quả, không chỉ chuyển tiếp qua nhiều nhóm. “Đã gửi sang kho” chưa phải “kho đã nhận xử lý”. Cần lưu thời điểm chuyển, người/nhóm nhận và trạng thái chấp nhận hoặc trả lại kèm lý do. Nếu chưa có nhóm nhận, hồ sơ vẫn nằm trong hàng đợi chưa bàn giao của đơn vị tiếp nhận.

### Bước 6: Xác nhận tiếp nhận đúng mức chắc chắn

Thông báo nên gồm mã hồ sơ, phạm vi đã ghi nhận, nội dung cần kiểm tra, thông tin còn thiếu và mốc cập nhật tiếp theo theo chính sách áp dụng. Ví dụ:

> Đã tiếp nhận hồ sơ TS-901 về kiện K-02 thuộc vận đơn VD-8001. Nội dung cần kiểm tra là kiện chưa được nhận nhưng vận đơn đang hiển thị hoàn tất. Bộ phận giao nhận sẽ đối chiếu lần giao và nhật ký đồng bộ. Đây là xác nhận tiếp nhận, chưa phải kết luận thất lạc hoặc bồi thường.

Nếu chưa định danh xong, phải nói “đang xác định kiện liên quan” thay vì khẳng định đã chuyển tra soát một kiện cụ thể.

## Đọc bằng chứng để tiếp nhận đúng, không để màn hình hiện tại thay lịch sử

### Nhật ký quét mã và bàn giao

Một sự kiện nên cho biết: mã sự kiện nguồn, loại sự kiện, mã kiện/vận đơn liên quan, địa điểm, đơn vị hoặc người thực hiện, thời điểm nghiệp vụ xảy ra và thời điểm hệ thống nhận. Nếu có, lưu mã chuyến, bao chứa hoặc biên bản bàn giao giúp nối sự kiện với chuyển giao trách nhiệm.

Hai thời điểm có ý nghĩa khác nhau:

- **Thời điểm xảy ra:** hành động thực tế được thiết bị ghi nhận là đã diễn ra lúc nào.
- **Thời điểm nhận/đồng bộ:** máy chủ nhận dữ liệu lúc nào.

Phải thể hiện múi giờ khi đối chiếu dữ liệu từ nhiều nguồn. Đồng hồ thiết bị lệch hoặc bản ghi thiếu múi giờ là điểm cần xác minh, không phải lý do sắp xếp lại lịch sử một cách chắc chắn.

Một quét tại kho cho biết hệ thống ghi nhận kiện tại kho, không tự chứng minh người nhận cuối đã nhận. Một lần chuyển trách nhiệm cần đối chiếu đúng chứng từ/bằng chứng bàn giao theo quy trình, không chỉ lấy người quét gần nhất làm người có lỗi.

### Bằng chứng giao hàng (POD)

Khi phản ánh “báo giao rồi nhưng chưa nhận”, người tiếp nhận cần kiểm tra POD có liên kết đúng kiện và lần giao không. Tùy quy trình, POD có thể gồm xác nhận người nhận, thời điểm, ảnh, chữ ký hoặc mã xác nhận. Tọa độ và ảnh là dữ kiện hỗ trợ, không phải lúc nào cũng tự đủ để khẳng định giao đúng người.

Các điểm cần ghi nhận:

- POD của K-01 không bao phủ K-02 nếu quy trình không có xác nhận giao cả hai kiện.
- POD ghi nhận giao thành công không tự chứng minh tiền COD đã thu đủ.
- Có POD nhưng người yêu cầu phản đối vẫn là một mâu thuẫn cần điều tra, không tự đóng hồ sơ.
- Không có POD trên máy chủ có thể do chưa đồng bộ; ghi “chưa có bằng chứng được đồng bộ”, không kết luận ngay rằng nhân viên không giao.

### Bảng kê COD và các số tiền khác nhau

Trong một phạm vi kiện, khoản thu và thời điểm chốt cụ thể, cần tách:

| Đại lượng | Ý nghĩa |
|---|---|
| COD phải thu hợp lệ | Số phải thu theo chỉ dẫn đang có hiệu lực cho phạm vi giao đó |
| COD đã thu được ghi nhận | Tổng giao dịch thu hợp lệ, sau điều chỉnh hợp lệ nếu có; không phải tổng số lần nhận bản tin |
| COD đã được đối soát | Số tiền đã được xác nhận trong kỳ/bảng kê, có thể khác số vừa báo thu chưa chốt |
| COD đã chuyển trả được phân bổ | Số chuyển trả xác định thuộc khoản thu đang xem, không phải toàn bộ giao dịch chuyển tiền chung |
| Chênh lệch chưa giải thích | Phần sai khác sau khi đã xác định cùng phạm vi, mốc chốt và các điều chỉnh được phép |

Chỉ so sánh các số cùng đơn vị tiền tệ, cùng phạm vi và cùng mốc nghiệp vụ. Nếu tiền chưa đến hạn chuyển hoặc bảng kê chưa chốt, phân loại “chưa chuyển/chờ đối soát” theo dữ liệu, không tự gắn nhãn “thiếu tiền”. Nếu có phí, hoàn tiền hoặc điều chỉnh, phải có căn cứ và liên kết; không tự trừ một mức phí ước lượng để làm hết chênh lệch.

## Quy tắc tiếp nhận các tình huống dễ gây sai

### Giao một phần

Cần phân biệt hai nghĩa:

- **Giao một phần đơn:** có kiện đã giao, có kiện chưa giao.
- **Giao một phần bên trong một kiện:** người nhận chỉ nhận một số mặt hàng của kiện; chỉ hợp lệ nếu dịch vụ và quy trình cho phép, có bằng chứng tương ứng.

Không suy ra nghĩa thứ hai từ nghĩa thứ nhất. Với doanh nghiệp A trong bài, chỉ cho phép giao theo nguyên kiện. Khi người nhận báo thiếu mặt hàng bên trong kiện đã nhận, ghi một phản ánh về nội dung kiện và bằng chứng liên quan, không tự sửa thành kiện chưa giao.

Nếu đơn gồm hai kiện, một kiện giao xong, một kiện chưa giao, hồ sơ tra soát phải giữ riêng kết quả của từng kiện. Nhãn vận đơn tổng hợp cần được kiểm tra theo quy tắc hoàn tất, không lấy thao tác mở hồ sơ làm lệnh đổi tất cả các kiện về “đang giao”.

### Quét trùng hoặc bản tin gửi lại

Cùng một mã sự kiện nguồn được truyền lại nhiều lần do mất kết nối không được tạo nhiều lần giao hay nhiều khoản thu. Dữ liệu phục vụ tra soát cần nhận ra sự kiện gốc và lần nhận lại.

Tuy nhiên, hai sự kiện có cùng loại và gần thời điểm chưa chắc là trùng: có thể là hai lần quét hợp lệ tại hai bàn giao khác nhau. Khi không có định danh sự kiện đáng tin cậy, đánh dấu nghi trùng và chuyển xác minh; không tự xóa bản ghi chỉ vì cùng mã kiện.

Cũng cần chống **trùng yêu cầu tiếp nhận** khi người dùng bấm gửi lại: cùng mã yêu cầu kênh phải trả về hồ sơ đã tạo. Đây là quy tắc khác với chống trùng sự kiện quét.

### Cập nhật sai thứ tự

Nếu sự kiện “ra tuyến” xảy ra trước “giao thành công” nhưng đồng bộ sau, việc nhận bản tin muộn không được tự làm lùi trạng thái hiện tại. Người tiếp nhận cần thấy cả hai thời điểm và nhãn dữ liệu đến muộn.

Không được dùng quy tắc đơn giản “trạng thái cao hơn luôn thắng”. Một sự kiện giao nhầm có thể được điều chỉnh theo quy trình có thẩm quyền. Hồ sơ tiếp nhận phải phân biệt **sự kiện đến muộn** với **điều chỉnh hợp lệ**, lưu lý do và liên kết đến bản ghi bị điều chỉnh.

### Mất kết nối ở điểm giao

Hệ thống trung tâm có thể chưa có POD hoặc bản ghi thu tiền trong lúc thiết bị đang ngoại tuyến. Hồ sơ cần ghi điểm dữ liệu cuối cùng, thời điểm đồng bộ gần nhất nếu có và bằng chứng từ các nguồn đang khả dụng.

Vẫn tiếp nhận phản ánh; không chờ thiết bị trực tuyến mới cấp mã hồ sơ. Phân loại bằng chứng “chờ đồng bộ”, xác định đơn vị theo dõi và mốc kiểm tra lại. Không hứa “chưa thu tiền” chỉ vì sổ trung tâm chưa thấy giao dịch. Khi dữ liệu bổ sung đến, thêm vào hồ sơ và ghi việc thay đổi đánh giá; không ghi đè lời phản ánh ban đầu.

### Lệch tiền COD

Trước khi chuyển đối soát cần làm rõ người yêu cầu đang phản ánh lệch ở đâu:

1. Người nhận bị yêu cầu trả khác chỉ dẫn COD.
2. Nhân viên báo đã thu khác số phải thu.
3. Số đã thu khác số được chốt vào bảng kê.
4. Số đã chốt khác số đã chuyển trả được phân bổ.

Bốn vấn đề có bằng chứng và trách nhiệm khác nhau. Một biên nhận người nhận đã trả tiền giúp kiểm tra khâu thu; một dòng bảng kê chuyển trả giúp kiểm tra khâu hoàn trả cho người gửi. Không dùng một loại chứng từ để thay cho mọi khâu.

### Quy tắc tổng hợp để BA làm rõ với vận hành

| Mã | Quy tắc tiếp nhận |
|---|---|
| TN-01 | Mỗi hồ sơ nêu một vấn đề chính; có thể liên kết nhiều đối tượng nếu cùng một sự việc |
| TN-02 | Mọi mã đã đối chiếu phải giữ loại đối tượng, không lưu tất cả vào một trường “mã đơn” |
| TN-03 | Chưa định danh đủ vẫn được ghi nhận ban đầu; chưa được chuyển như một hồ sơ đã xác định chắc chắn đối tượng |
| TN-04 | Trùng mã gửi yêu cầu của cùng kênh không tạo thêm hồ sơ; liên hệ mới về cùng sự việc được gắn vào hồ sơ chính theo quyền |
| TN-05 | Quét trùng không tự tạo lần giao hoặc giao dịch thu mới |
| TN-06 | Thời điểm đồng bộ không thay thế thời điểm nghiệp vụ; dữ liệu muộn không tự làm lùi trạng thái |
| TN-07 | Giao một phần cần thể hiện trạng thái và số tiền theo phạm vi được phép giao, không theo tổng đơn một cách mặc định |
| TN-08 | Tiếp nhận hồ sơ không tự đổi trạng thái vận chuyển, xác nhận thất lạc, hoàn tiền hoặc chấp nhận bồi thường |
| TN-09 | Chênh lệch COD chỉ được tính sau khi xác định cùng khoản thu, mốc chốt và điều chỉnh có căn cứ |
| TN-10 | Khi đổi phân loại, gắn lại đối tượng hoặc bàn giao, phải lưu ai đổi, lúc nào, lý do và giá trị trước/sau |
| TN-11 | Hồ sơ chỉ được coi là đã bàn giao khi đầu mối nhận được xác định và có xác nhận theo cơ chế vận hành |
| TN-12 | Việc xem và chia sẻ POD, thông tin người nhận, số liệu COD phải theo vai trò và phạm vi hồ sơ |

## Sản phẩm mẫu: nhận một liên hệ, tách đúng hai vấn đề

### Dữ kiện hư cấu

Tất cả thời điểm dưới đây thuộc cùng ngày 18/06/2025, múi giờ UTC+7. Người gửi đã được xác minh quyền tra soát đơn DH-2301.

| Đối tượng | Nội dung |
|---|---|
| Đơn DH-2301 | Hai kiện, tổng COD phải thu 1.000.000 đồng |
| Vận đơn VD-8001 | Bao gồm K-01 và K-02 |
| Kiện K-01 | COD phân bổ đã duyệt: 600.000 đồng |
| Kiện K-02 | COD phân bổ đã duyệt: 400.000 đồng |
| Chính sách của tình huống | Chỉ giao nguyên kiện; chỉ ghi hoàn tất vận đơn khi mọi kiện có kết quả hoàn tất hợp lệ; không có phí khấu trừ hoặc điều chỉnh trong các khoản tiền dưới đây |

Nhật ký và chứng từ sẵn có lúc 13:00:

| Mã nguồn | Đối tượng | Nội dung | Xảy ra lúc | Hệ thống nhận lúc |
|---|---|---|---|---|
| EVT-200 | K-01 | Ra tuyến giao | 09:30 | 10:30 |
| EVT-201 | K-01, LG-01 | Giao thành công, có POD-01 đúng K-01 | 10:05 | 10:06 |
| EVT-201, truyền lại | K-01, LG-01 | Bản tin giống sự kiện EVT-201, cùng mã nguồn | 10:05 | 10:07 |
| TT-01 | K-01, LG-01 | Ghi nhận thu COD 600.000 đồng | 10:05 | 10:06 |
| EVT-202 | K-02, LG-02 | Chưa giao được, người nhận hẹn lại; thiết bị ngoại tuyến đến 10:40 | 10:08 | 10:40 |
| SNAP-01 | VD-8001 | Ảnh chụp màn hình hiển thị “Đã giao” | Chụp lúc 10:10 | Đính kèm lúc 13:00 |
| BK-17, dòng 08 | TT-01 | Chốt số phải chuyển trả 600.000 đồng, phân bổ chuyển trả đã xác nhận 550.000 đồng; bảng kê đã khóa lúc 12:00 | 12:00 | 12:00 |

Dòng bảng kê trong tình huống đã được xác nhận ở mốc chốt nêu trên; không phải tiền đang chờ đến hạn. Không có giao dịch thu COD nào của K-02 trong dữ liệu được cung cấp.

Lúc 13:00, người gửi phản ánh:

> Người nhận mới nhận một kiện nhưng vận đơn báo đã giao hết. Bảng kê trả tôi 550.000 đồng trong khi kiện đã giao phải thu 600.000 đồng. Kiểm tra giúp kiện còn lại và phần tiền chênh lệch.

### Cách tiếp nhận phù hợp

**Hồ sơ TS-901: tra soát K-02 và trạng thái tổng hợp VD-8001.**

- Đối tượng chính: K-02. Đối tượng liên quan: DH-2301, VD-8001, LG-02; K-01 là dữ liệu đối chiếu phạm vi giao một phần.
- Phản ánh: người nhận chưa nhận kiện còn lại nhưng vận đơn từng hiển thị hoàn tất.
- Dữ kiện: K-01 có bằng chứng giao; K-02 có sự kiện chưa giao được đã đồng bộ lúc 10:40; ảnh chụp trạng thái tổng hợp tại 10:10 khác với quy tắc hoàn tất của tình huống.
- Câu hỏi chuyển xử lý: xác minh kế hoạch xử lý K-02 và nguyên nhân hiển thị hoàn tất vận đơn; đối chiếu nguồn tổng hợp, không mặc định trạng thái lúc 13:00 vẫn giống ảnh chụp 10:10.
- Đầu mối ban đầu: điều phối giao nhận, phối hợp chủ quy trình trạng thái.

**Hồ sơ TS-902: tra soát phần chuyển trả của TT-01.**

- Đối tượng chính: khoản thu TT-01. Đối tượng liên quan: K-01, LG-01, BK-17 dòng 08, DH-2301.
- Số đã thu: 600.000 đồng. Số phải chuyển trả đã chốt: 600.000 đồng. Số đã chuyển trả được phân bổ: 550.000 đồng.
- Chênh lệch chưa giải thích tại mốc chốt: `600.000 - 550.000 = 50.000 đồng`.
- Đầu mối: đối soát tiền. Kết luận lúc tiếp nhận: có chênh lệch cần xác minh, chưa quy trách nhiệm cho cá nhân hay khẳng định tiền đã mất.

Hai hồ sơ liên kết với nhau và cùng lượt liên hệ ban đầu, nhưng không hợp nhất thành một vấn đề chung “đơn lỗi” vì cần hai câu trả lời và hai tuyến xử lý khác nhau.

### Các suy luận phải tránh

- **Không tính thiếu COD là 450.000 đồng.** Khoản 400.000 đồng của K-02 là phải thu cho kiện chưa có dữ liệu giao/thu thành công; nó không nằm trong số đã thu cần chuyển trả của TT-01.
- **Không tính K-01 được giao hai lần.** Hai dòng EVT-201 là một sự kiện nghiệp vụ được truyền lại.
- **Không đưa K-01 về “ra tuyến” lúc 10:30.** EVT-200 đến muộn nhưng xảy ra trước sự kiện giao thành công.
- **Không lấy POD-01 làm POD của cả vận đơn.** Phạm vi chứng từ chỉ là K-01.
- **Không xác nhận K-02 đã thất lạc.** Dữ kiện hiện có nói về lần giao chưa thành công và mâu thuẫn hiển thị; chưa đủ kết luận mất kiện.
- **Không tự sửa sổ COD để khớp 550.000 đồng.** Mọi điều chỉnh tiền phải qua quy trình có thẩm quyền, có căn cứ và lưu vết.

### Gói bàn giao đầu-cuối và tiêu chí nghiệm thu mẫu

Tại mốc 13:00, hồ sơ có thể đủ điều kiện phân tuyến nhưng chưa có bằng chứng đầu mối đã nhận việc. Để hoàn tất vòng tiếp nhận của ví dụ, **giả định diễn biến tiếp theo**: gói thông tin được chuyển lúc 13:05; điều phối giao nhận xác nhận nhận TS-901 lúc 13:10, đối soát tiền xác nhận nhận TS-902 lúc 13:15. Cả hai thống nhất cập nhật tiếp theo lúc 16:00 cùng ngày, UTC+7; đây là mốc hư cấu của tình huống, không phải cam kết giải quyết hay thời hạn chung.

| Trường đầu ra | TS-901 | TS-902 |
|---|---|---|
| Người yêu cầu và quyền | Người gửi DH-2301 đã xác minh | Cùng người gửi, quyền tra soát khoản COD thuộc đơn |
| Đối tượng và vấn đề chính | K-02: chưa nhận kiện, cần xác minh giao nhận và trạng thái tổng hợp | TT-01: chuyển trả ít hơn số phải chuyển đã chốt |
| Liên kết phục vụ xử lý | DH-2301, VD-8001, LG-02; K-01 đối chiếu phạm vi; TS-902 liên quan | DH-2301, K-01, LG-01, BK-17 dòng 08; TS-901 liên quan |
| Bằng chứng chuyển kèm | EVT-202 có hai thời điểm; EVT-201 và POD-01 chỉ cho K-01; SNAP-01 chụp 10:10 | TT-01 thu 600.000 đồng; BK-17 dòng 08 khóa lúc 12:00, phải chuyển 600.000 đồng, đã chuyển phân bổ 550.000 đồng |
| Điều cần trả lời | Kế hoạch xử lý K-02; nguyên nhân trạng thái VD-8001 tại thời điểm ảnh chụp | Căn cứ giải thích chênh lệch 50.000 đồng của đúng dòng đã chốt |
| Sở hữu sau xác nhận | Điều phối giao nhận; phối hợp chủ quy trình trạng thái | Đối soát tiền |
| Lịch sử bàn giao | Chuyển 13:05; xác nhận nhận 13:10 | Chuyển 13:05; xác nhận nhận 13:15 |
| Trạng thái và cập nhật | Đã nhận xử lý; cập nhật lúc 16:00 | Đã nhận xử lý; cập nhật lúc 16:00 |
| Giới hạn kết luận | Chưa kết luận mất K-02 hoặc sửa trạng thái kiện | Chưa quy trách nhiệm, chưa hoàn tiền hay chấp thuận bồi thường |

**Bộ tiêu chí Given–When–Then của sản phẩm mẫu:**

| Mã | Given — Điều kiện | When — Sự kiện/thao tác | Then — Kết quả quan sát được |
|---|---|---|---|
| AC-01 | K-01 có POD hợp lệ; K-02 chưa giao được; chính sách yêu cầu mọi kiện hoàn tất | Tiếp nhận phản ánh về K-02 | Tạo TS-901 đúng K-02, giữ riêng bằng chứng của K-01; không bác phản ánh vì nhãn vận đơn hoặc tự đổi trạng thái hàng |
| AC-02 | EVT-201 đã được dùng một lần; bản truyền lại có cùng mã và nội dung | Bổ sung nhật ký vào hồ sơ | Tham chiếu một sự kiện nghiệp vụ cùng dấu vết truyền lại; không sinh lần giao hay khoản thu thứ hai |
| AC-03 | EVT-200 xảy ra 09:30, nhận 10:30; EVT-201 giao thành công xảy ra 10:05 | Đọc chuỗi sự kiện | Hiển thị cả thời điểm xảy ra và nhận; không suy ra K-01 quay về ra tuyến lúc 10:30 |
| AC-04 | BK-17 dòng 08 đã khóa; không phí hoặc điều chỉnh; các số cùng phạm vi | Lập TS-902 | Ghi chênh lệch 50.000 đồng; không cộng 400.000 đồng chưa thu của K-02 và không sửa sổ tiền |
| AC-05 | Hồ sơ đã chuyển 13:05, chưa có xác nhận nhận | Đầu mối chưa phản hồi | Giữ “đã chuyển, chờ đầu mối nhận”, đơn vị tiếp nhận vẫn theo dõi; chỉ chuyển “đã nhận xử lý” sau xác nhận có thời điểm |

### Vì sao chọn thiết kế này và nhánh ngoại lệ

1. **Tách hai hồ sơ có liên kết:** câu hỏi về kiện và câu hỏi về tiền cần hai đầu mối; liên kết tránh hỏi lại bối cảnh nhưng không làm mờ trách nhiệm của từng bên.
2. **Giữ bằng chứng theo phạm vi và mốc:** POD-01 không bao phủ K-02, SNAP-01 không chứng minh trạng thái hiện tại, BK-17 dòng 08 không đại diện tổng bảng kê. Nhờ vậy có thể tái dựng đúng căn cứ lúc tiếp nhận.
3. **Tách trạng thái tiếp nhận khỏi hàng và tiền:** xác nhận nhận việc chỉ chuyển trách nhiệm điều tra, không được tạo giao hàng thành công, hoàn tiền hoặc xóa chênh lệch.
4. **Dùng xác nhận bàn giao:** mốc gửi và mốc nhận khác nhau giúp phát hiện hồ sơ bị treo thay vì coi “gửi đi” là đã có người giải quyết.

**Nhánh ngoại lệ:** nếu đối soát tiền trả TS-902 do chưa truy cập được bản khóa BK-17 dòng 08, lưu lý do trả lại và giao tiếp nhận bổ sung quyền/tham chiếu phù hợp. TS-902 chưa được ghi “đã nhận xử lý”; TS-901 vẫn có thể tiến triển độc lập. Không tạo số tiền điều chỉnh để vượt bước kiểm tra và không gửi bảng kê cho người không có quyền.

## Trạng thái hồ sơ không phải trạng thái vận chuyển

Một thiết kế tiếp nhận có thể dùng các trạng thái nghiệp vụ sau:

```mermaid
flowchart TD
    A["Đã ghi nhận yêu cầu"] --> B{"Đủ quyền và xác định đúng đối tượng?"}
    B -- "Chưa" --> C["Chờ xác minh hoặc bổ sung, có người theo dõi"]
    C -- "Có thông tin mới" --> B
    B -- "Đủ" --> D["Đủ điều kiện phân tuyến"]
    D --> E{"Đã có hồ sơ cùng sự việc?"}
    E -- "Có" --> F["Gắn lượt liên hệ theo quyền, giữ hồ sơ chính"]
    E -- "Không" --> G["Chuyển gói hồ sơ đến đầu mối phù hợp"]
    G --> H{"Đầu mối xác nhận nhận việc?"}
    H -- "Chưa hoặc trả lại" --> I["Chờ nhận hoặc bổ sung, tiếp nhận còn theo dõi"]
    I -- "Chuyển lại hoặc có phản hồi" --> H
    H -- "Có" --> J["Đã nhận xử lý, lưu chủ sở hữu và mốc cập nhật"]
```

Đây chỉ là đoạn đầu vòng đời hồ sơ, không mô tả toàn bộ quy trình giải quyết khiếu nại. Cần có lý do chờ và người phụ trách, tránh mọi trường hợp đều mang nhãn mơ hồ “đang xử lý”.

| Hành động với hồ sơ | Có tự đổi trạng thái kiện hoặc số tiền không? |
|---|---|
| Tạo hồ sơ “khách phản ánh chưa nhận” | Không; đây là lời phản ánh cần xác minh |
| Bổ sung bản tin giao hàng đồng bộ muộn | Không qua thao tác tiếp nhận; hệ thống nghiệp vụ đánh giá sự kiện theo quy tắc riêng và hồ sơ ghi nhận kết quả mới |
| Chuyển hồ sơ sang đối soát | Không; chưa phải lệnh chuyển tiền hoặc sửa khoản thu |
| Gắn hồ sơ trùng vào hồ sơ chính | Không; chỉ thay quan hệ xử lý và giữ lịch sử liên hệ |
| Xác nhận đầu mối đã nhận xử lý | Không; chỉ xác nhận trách nhiệm xử lý tra soát |

Nếu cần sửa trạng thái hàng hóa sau điều tra, yêu cầu đó phải có quyền thực hiện, lý do và bằng chứng theo luồng điều chỉnh riêng. Không tạo một nút “xác nhận khiếu nại” vừa đóng hồ sơ, vừa sửa giao hàng, vừa sửa COD mà không làm rõ từng tác động.

## Tiêu chí nghiệm thu cho chức năng tiếp nhận

Các tiêu chí dưới đây kiểm tra kết quả nghiệp vụ quan sát được, không buộc một cách triển khai công nghệ cụ thể.

| Tình huống | Điều kiện và thao tác | Kết quả cần nghiệm thu |
|---|---|---|
| Tra cứu bằng mã đơn có nhiều kiện | Đơn có hai kiện; người yêu cầu chọn kiện chưa nhận | Hồ sơ lưu đúng mã đơn và mã kiện chính; không gắn mặc định mọi kiện là chưa giao |
| Chỉ có mã vận đơn | Vận đơn gồm nhiều kiện và nhiều lần giao | Người tiếp nhận thấy phạm vi cần chọn; hồ sơ phân biệt kiện và lần giao, không chỉ lưu một chuỗi mã chung |
| Chưa biết mã kiện | Có phản ánh và mã tham chiếu chưa đủ phân biệt hai ứng viên | Cấp mã ghi nhận; để chờ xác định đối tượng; không gắn tùy ý vào ứng viên đầu tiên |
| Chưa xác minh quyền | Người gọi cung cấp được mã vận đơn nhưng chưa qua xác minh | Ghi nhận được yêu cầu; không lộ POD hoặc số liệu riêng ngoài quyền |
| Giao một phần | K-01 có POD, K-02 chưa giao được | Phản ánh về K-02 được tiếp nhận; POD của K-01 không được dùng để bác bỏ hoặc đóng phản ánh của K-02 |
| Quét gửi lại | Hai bản tin cùng mã sự kiện nguồn và cùng nội dung | Chỉ có một sự kiện nghiệp vụ được dùng khi tổng hợp bằng chứng; không tạo thêm lần giao/thu tiền |
| Hai quét gần nhau nhưng khác sự kiện | Cùng kiện có hai quét tại hai điểm bàn giao | Không tự xóa một quét chỉ vì gần thời điểm; giữ được căn cứ để xác minh |
| Dữ liệu đến sai thứ tự | Sự kiện ra tuyến đến sau sự kiện giao nhưng xảy ra trước | Hồ sơ hiển thị được hai loại thời điểm; việc tiếp nhận không gây lùi trạng thái kiện |
| Thiết bị ngoại tuyến | Người yêu cầu gửi trước khi có POD đồng bộ | Cấp mã hồ sơ và ghi bằng chứng chờ đồng bộ; không kết luận chắc chắn đã giao hoặc chưa giao chỉ từ khoảng trống dữ liệu |
| COD giao một phần | Dữ kiện DH-2301 tại mốc chốt của tình huống | Chênh lệch TT-01 là 50.000 đồng; 400.000 đồng của K-02 được tách khỏi số tiền đã thu phải chuyển |
| Bảng kê chưa chốt | Số chuyển trả tạm thời thấp hơn số báo thu, còn trong kỳ chưa chốt | Hiển thị rõ mốc và trạng thái kỳ; không tự kết luận thiếu tiền cuối kỳ |
| Gửi yêu cầu lại do lỗi mạng | Cùng kênh gửi lại cùng mã yêu cầu sau khi lần đầu đã tạo thành công | Trả về mã hồ sơ cũ, không tạo thêm hồ sơ hay hứa hai tuyến xử lý độc lập |
| Cùng vận đơn, hai vấn đề | Một liên hệ phản ánh thiếu kiện và lệch COD | Tách hai vấn đề hoặc hai hồ sơ liên kết; giữ đầu mối và câu hỏi xử lý riêng |
| Chuyển nhóm chưa được nhận | Đã gửi cho kho nhưng kho chưa xác nhận nhận việc | Chưa hiển thị “đã nhận xử lý”; có người phụ trách hàng đợi và lịch sử bàn giao |
| Sửa liên kết sai | Hồ sơ được gắn nhầm kiện, người có quyền sửa lại | Lưu mã trước/sau, người sửa, thời điểm và lý do; không mất phản ánh gốc |

Điểm quan trọng là kiểm tra cả **việc phải xảy ra** và **việc không được xảy ra**. Ví dụ, tạo hồ sơ thành công chưa đủ nếu thao tác đó làm tất cả kiện trong đơn chuyển thành “giao thất bại” hoặc làm nhân đôi khoản thu.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Nhập mọi mã vào trường “mã đơn”, không lưu loại mã | Đơn, vận đơn, kiện và khoản thu bị nhập nhằng; nhóm nhận việc điều tra sai phạm vi | Lưu loại mã, giá trị gốc và mã đã đối chiếu. Sai: TS-902 gắn chung VD-8001; đúng: TT-01 là đối tượng chính, BK-17 dòng 08 là chứng từ liên quan |
| Dùng POD một kiện để bác phản ánh chưa nhận cả đơn | Không kiểm tra phạm vi chứng từ; kiện chưa giao bị đóng tra soát oan | Đối chiếu POD với kiện và lần giao. POD-01 chỉ cho K-01/LG-01, vẫn tiếp nhận K-02 |
| Coi mỗi bản tin gửi lại là lần giao hoặc khoản thu mới | Đếm lần nhận bản tin thay cho sự kiện nghiệp vụ; nhân đôi số đã giao/đã thu | Đối chiếu mã sự kiện nguồn và nội dung; EVT-201 truyền lại vẫn là một sự kiện, giữ dấu vết truyền lại để kiểm tra |
| Cho bản tin đồng bộ cuối cùng quyết định trạng thái | Nhầm thời điểm máy chủ nhận với thời điểm nghiệp vụ; kiện đã giao bị đưa lại ra tuyến | Lưu cả hai mốc kèm múi giờ; EVT-200 xảy ra 09:30 không đảo giao thành công lúc 10:05 chỉ vì nhận lúc 10:30 |
| Chưa thấy POD hoặc khoản thu khi thiết bị ngoại tuyến nên kết luận “chưa giao, chưa thu” | Biến khoảng trống đồng bộ thành sự thật; thông báo sai hoặc phát sinh xử lý giao lại không cần thiết | Ghi “chờ đồng bộ”, cấp mã hồ sơ, giao người kiểm tra lại; cập nhật đánh giá có lịch sử khi dữ liệu đến |
| Lấy tổng COD đơn trừ số chuyển trả một khoản thu | Trộn tiền chưa thu với tiền đã thu; thổi phồng chênh lệch và phân sai trách nhiệm | So cùng khoản, đơn vị tiền, mốc chốt và điều chỉnh. Với TT-01: 600.000 − 550.000 = 50.000 đồng, không phải 450.000 đồng |
| Đánh dấu “đã nhận xử lý” ngay khi gửi nhóm khác hoặc gửi cả bảng kê cho mọi người gọi | Thiếu xác nhận bàn giao và kiểm tra quyền; hồ sơ bị bỏ quên hoặc lộ dữ liệu không liên quan | Tách gửi/nhận, giữ chủ sở hữu hàng đợi đến khi có xác nhận; khi phản hồi người nhận chỉ chia sẻ dữ liệu đúng quyền, không toàn bộ bảng kê người gửi |

## Bài thực hành

Năm bài tăng dần từ khoanh vùng đối tượng đến tổng hợp hồ sơ. Bài 1–4 là các ca hư cấu độc lập với nhau và với sản phẩm mẫu; không cộng dữ kiện hoặc số tiền giữa các ca. Bài 5 sử dụng duy nhất tình huống DH-2301 ở phần **Sản phẩm mẫu**, không giả định thêm khoản phí, giao dịch hoàn tiền, lần giao hoặc kiện hàng nào khác.

### Bài 1. Khoanh vùng khi chưa có mã kiện

**Đầu vào:** Người gửi đã được xác minh chỉ nhớ mã tham chiếu REF-A và ngày gửi 20/06/2025. Trong đúng tài khoản của họ có DH-A gồm K-A1, K-A2 và DH-B gồm K-B1; cả hai đơn cùng mang REF-A trong ngày đó. Họ nói “thiếu thùng nhỏ”, nhưng danh sách hiện có chưa chứa kích thước hoặc khối lượng kiện.

**Đầu ra yêu cầu:** Lập phiếu ghi nhận gồm mã hồ sơ đề xuất, giá trị tra cứu gốc, trạng thái xác định đối tượng, hai thông tin cần bổ sung và hai điều không được tự kết luận. Nêu rõ có thể chọn ngay K-A2 hay không.

### Bài 2. Đọc nhật ký truyền lại và đến muộn

**Đầu vào:** Cùng ngày 21/06/2025, UTC+7, K-B2 thuộc VD-B2 có E-B1 “ra tuyến” xảy ra 08:00, nhận 11:00; E-B2 “giao thành công” xảy ra 09:00, nhận 09:02, gắn LG-B2 và POD-B2 đúng kiện. E-B2 có bản truyền lại cùng mã và nội dung, nhận 09:03. Không có điều chỉnh giao hàng hoặc giao dịch COD trong ca này.

**Đầu ra yêu cầu:** Lập chuỗi sự kiện nghiệp vụ không trùng, đếm số lần giao được chứng minh và viết hai tiêu chí Given–When–Then: một cho truyền lại, một cho sự kiện đến muộn. Không suy thêm khoản thu từ POD.

### Bài 3. Tiếp nhận khi điểm giao ngoại tuyến

**Đầu vào:** Lúc 14:00 ngày 22/06/2025, UTC+7, người nhận K-C1 đã xác minh phản ánh chưa nhận hàng. Máy chủ chỉ có sự kiện ra tuyến lúc 09:00; thiết bị nhân viên ngoại tuyến từ 12:00. Điều phối giao nhận có thể theo dõi đồng bộ và thống nhất mốc cập nhật 15:00. Chưa có hồ sơ cũ về sự việc. Xét riêng hai nhánh lúc 14:30: (a) có POD-C1 ghi giao lúc 13:20 cho đúng K-C1/LG-C1; (b) POD mới ghi cho K-C2, không phải K-C1.

**Đầu ra yêu cầu:** Viết xác nhận tiếp nhận 2–3 câu lúc 14:00, xác định bằng chứng và đầu mối cần theo dõi. Với mỗi nhánh lúc 14:30, nêu thao tác cập nhật hồ sơ và điều chưa được kết luận; không gộp hai nhánh.

### Bài 4. Lập gói tra soát COD theo dòng phân bổ

**Đầu vào:** Đơn DH-D có K-D1 được phân bổ COD 700.000 đồng và K-D2 là 300.000 đồng. TT-D1 đã thu hợp lệ 700.000 đồng cho K-D1; K-D2 chưa giao, chưa có giao dịch thu. BK-D dòng 04 của TT-D1 đã khóa, số phải chuyển trả 700.000 đồng; hai dòng chuyển trả đã xác nhận phân bổ cho TT-D1 là 400.000 và 250.000 đồng. Không có phí, hoàn tiền hoặc điều chỉnh; tất cả bằng VND và cùng mốc khóa. Người gửi đã xác minh phản ánh tiền chuyển chưa đủ.

**Đầu ra yêu cầu:** Tính tổng phải thu của đơn, số đã thu, số đã chuyển phân bổ và chênh lệch cần tra soát. Lập gói chuyển đối soát gồm đối tượng chính, chứng từ, câu hỏi cần trả lời và giới hạn kết luận; giải thích phần 300.000 đồng.

### Bài 5. Tổng hợp gói tiếp nhận DH-2301

**Đầu vào:** Toàn bộ dữ kiện DH-2301 tại mốc 13:00 trong sản phẩm mẫu. **Đầu ra yêu cầu:**

a. Lập hai phiếu tiếp nhận ngắn cho TS-901 và TS-902, mỗi phiếu gồm: vấn đề chính, người yêu cầu/vai trò, đối tượng chính, đối tượng liên quan, dữ kiện đã có, điểm cần xác minh, đầu mối và điều chưa được kết luận.

b. Liệt kê ba nguồn bằng chứng cần giữ để không phụ thuộc vào màn hình trạng thái hiện tại.

c. Chỉ ra số tiền phải thu của toàn đơn, số đã thu trong dữ kiện và chênh lệch chuyển trả đang cần tra soát. Giải thích vì sao ba số không thể dùng thay nhau.

d. Viết một tiêu chí nghiệm thu cho trường hợp thiết bị gửi lại EVT-201 và một tiêu chí cho EVT-200 đến muộn.

e. Nếu người nhận gọi lại hỏi đúng vấn đề K-02 khi TS-901 còn mở, cần kiểm tra điều gì trước khi tạo hồ sơ mới hoặc cung cấp kết quả từ hồ sơ cũ?

<details>
<summary>Đáp án gợi ý Bài thực hành 1–5</summary>

**Bài 1.** Có thể cấp hồ sơ TS-A, lưu loại mã “tham chiếu người gửi”, giá trị REF-A, ngày 20/06/2025 và phản ánh “thiếu thùng nhỏ”. Trạng thái: đã ghi nhận, chờ xác định đối tượng; chưa có kiện chính đã xác thực. Hai thông tin nên bổ sung là xác nhận đơn qua chứng từ gửi có mã riêng và danh sách/ảnh đóng kiện đủ liên kết “thùng nhỏ” với mã kiện. Không chọn K-A2 vì chưa có căn cứ phân biệt DH-A/DH-B lẫn kiện; chưa được kết luận mất kiện hoặc rằng tất cả kiện của một đơn đều chưa giao. Cách này vẫn cho phép theo dõi yêu cầu mà không tạo liên kết giả.

**Bài 2.** Chuỗi theo thời điểm xảy ra: E-B1 ra tuyến 08:00 → E-B2 giao thành công 09:00, thuộc một lần giao LG-B2 có POD-B2. Giữ mốc nhận 11:00 của E-B1 và mốc nhận lại 09:03 của E-B2 để giải thích độ trễ, không đếm thành sự kiện mới.

- Given E-B2 đã ghi nhận, When nhận lại cùng mã/nội dung lúc 09:03, Then có một sự kiện giao và một lần giao được chứng minh, không sinh lần giao mới. Truyền lại là bản tin thứ hai, không phải hoạt động giao thứ hai.
- Given giao hợp lệ lúc 09:00 và E-B1 xảy ra 08:00, When nhận E-B1 lúc 11:00, Then hiển thị đủ hai mốc và không lùi K-B2 về ra tuyến chỉ vì bản tin đến sau. Không xác nhận COD đã thu vì ca không có giao dịch tiền.

**Bài 3.** Xác nhận mẫu: “Đã tiếp nhận hồ sơ TS-C về phản ánh chưa nhận kiện K-C1. Điều phối giao nhận đang đối chiếu dữ liệu vì thiết bị chưa đồng bộ, dự kiến cập nhật lúc 15:00 hôm nay. Đây chưa phải kết luận đã giao hoặc thất lạc.” Gói theo dõi giữ phản ánh gốc, sự kiện ra tuyến 09:00, trạng thái ngoại tuyến từ 12:00 và khoảng trống POD, với điều phối giao nhận là đầu mối xác minh.

- Nhánh (a): thêm POD-C1 cùng mã LG-C1, thời điểm giao được ghi 13:20 và thời điểm dữ liệu đến 14:30. Ghi mâu thuẫn giữa bằng chứng mới và phản ánh chưa nhận; chuyển điều phối xác minh đúng người nhận, không tự đóng hồ sơ vì có POD hoặc suy ra thu đủ COD.
- Nhánh (b): POD của K-C2 không chứng minh giao K-C1. Không gắn nó làm bằng chứng giao K-C1; ghi sự không khớp và tiếp tục yêu cầu dữ liệu đúng phạm vi. Hai nhánh là thay thế, không cộng thành hai lần giao.

**Bài 4.** Phải thu toàn đơn = 700.000 + 300.000 = 1.000.000 đồng; đã thu = 700.000 đồng; chuyển trả phân bổ = 400.000 + 250.000 = 650.000 đồng; chênh lệch tại mốc khóa = 700.000 − 650.000 = 50.000 đồng. Đối tượng chính TT-D1; liên quan K-D1, DH-D, BK-D dòng 04 và hai dòng phân bổ chuyển trả đã xác nhận. Chuyển đối soát câu hỏi: “Căn cứ nào giải thích 50.000 đồng chưa khớp của TT-D1 tại mốc khóa?” Chưa kết luận mất tiền hay trách nhiệm cá nhân, chưa sửa sổ. Phần 300.000 đồng của K-D2 là nghĩa vụ chưa thu, không phải tiền TT-D1 đã thu còn thiếu chuyển trả; đây là lý do không lấy tổng đơn trừ 650.000 đồng.

**Bài 5.** Đối chiếu từng phần a–e:

- a. TS-901 lấy K-02 làm đối tượng chính, gắn VD-8001, DH-2301 và LG-02 để xác minh giao nhận/trạng thái; giữ phản ánh chưa nhận, EVT-202, đối chiếu POD-01 chỉ cho K-01 và SNAP-01. Điểm chưa rõ là kế hoạch K-02 và nguyên nhân hiển thị hoàn tất; đầu mối điều phối giao nhận, phối hợp chủ quy trình trạng thái; chưa kết luận thất lạc. TS-902 lấy TT-01 làm đối tượng chính, gắn K-01, LG-01, DH-2301 và BK-17 dòng 08; đã có thu 600.000 đồng và phân bổ chuyển 550.000 đồng, cần xác minh chênh lệch 50.000 đồng; chuyển đối soát tiền, chưa quy trách nhiệm hoặc bồi thường. Cả hai do người gửi đã xác minh yêu cầu, không phải mặc nhiên do người nhận yêu cầu. Mốc 13:00 chưa có xác nhận nhận việc nên chưa được ghi “đã nhận xử lý”.
- b. Giữ nhật ký sự kiện với thời điểm xảy ra và đồng bộ; POD-01 với phạm vi K-01/LG-01; BK-17 dòng 08 cùng trạng thái khóa kỳ. Ảnh SNAP-01 là bằng chứng bổ sung về điều người yêu cầu đã thấy, không phải nguồn duy nhất xác nhận trạng thái hiện tại.
- c. Toàn đơn phải thu 1.000.000 đồng; đã thu được ghi nhận là 600.000 đồng; chênh lệch chuyển trả tại mốc chốt là 50.000 đồng. Phần 400.000 đồng của K-02 không phải khoản đã thu bị thiếu chuyển trả trong tình huống này vì chưa có giao dịch thu cho kiện đó.
- d. Given đã có EVT-201 hợp lệ, When thiết bị gửi lại cùng mã và nội dung, Then không tạo lần giao hoặc khoản thu mới, chỉ giữ dấu vết truyền lại. Given EVT-200 xảy ra 09:30 và giao thành công 10:05, When EVT-200 nhận lúc 10:30, Then vẫn hiển thị thời điểm xảy ra 09:30 và không đảo ngược kết quả K-01 chỉ vì nhận sau. Hai tiêu chí bảo vệ số lần giao và thứ tự nghiệp vụ khác với thứ tự truyền tin.
- e. Với người nhận gọi lại, xác minh vai trò và phạm vi được xem, kiểm tra có phải cùng sự việc không, rồi thêm lượt liên hệ vào hồ sơ phù hợp nếu được phép. Không gửi toàn bộ bảng kê COD của người gửi cho người nhận, cũng không tạo hồ sơ trùng chỉ vì khác người gọi; cùng sự việc không đồng nghĩa cùng quyền xem.

</details>

## Những câu hỏi BA cần chốt với vận hành trước khi triển khai

- Một vận đơn của doanh nghiệp thực sự bao phủ một hay nhiều kiện? Quan hệ đó có thay đổi khi tách kiện, dán lại nhãn hoặc đổi chặng không, và giữ lịch sử liên kết bằng cách nào?
- Thế nào là giao một phần được phép: một số kiện, một số mặt hàng hay cả hai? POD và COD phải gắn đến mức nào?
- Nguồn nào xác nhận từng dữ kiện: giao nhận, bàn giao kho, số đã thu và số đã chuyển trả? Khi nguồn mâu thuẫn, ai có thẩm quyền xác minh hoặc điều chỉnh?
- Mã sự kiện nào dùng nhận diện truyền lại? Nếu không có mã đáng tin cậy, hồ sơ nghi trùng được ai kiểm tra?
- Thiết bị có thể ngoại tuyến bao lâu theo quy trình vận hành? Trong khoảng đó, ai theo dõi hồ sơ và khi nào cần cập nhật cho người yêu cầu?
- Mốc nào là tiếp nhận, đủ thông tin, đầu mối đã nhận và phản hồi tiếp theo? Trạng thái chờ bổ sung có ảnh hưởng thời hạn theo chính sách nào, và có lưu cả thời gian nhận ban đầu không?
- Một khoản chuyển tiền được phân bổ cho từng khoản COD như thế nào? Trường hợp phí, điều chỉnh hoặc chuyển nhiều lần được biểu diễn và phê duyệt ra sao?
- Khi hai người cùng phản ánh một sự việc, thông tin nào được dùng chung để điều tra và thông tin nào chỉ người có quyền mới được xem?

Các câu trả lời phải trở thành quy tắc dữ liệu, phân quyền, phân công và tiêu chí nghiệm thu cụ thể. Không để các nhãn chung như “đơn lỗi”, “COD thiếu” hoặc “đã chuyển bộ phận liên quan” thay thế cho trách nhiệm cần xác định.

## Câu hỏi tự kiểm tra

1. Vì sao mã vận đơn do người gọi cung cấp chưa đủ để xác định phạm vi kiện và quyền xem POD?
2. POD hợp lệ có tự chứng minh COD đã thu đủ không? Cần loại dữ kiện nào để kiểm tra khoản thu?
3. Phân biệt trùng yêu cầu tiếp nhận với trùng sự kiện quét: mỗi loại cần giữ hoặc trả về đối tượng nào?
4. Khi thời điểm xảy ra thiếu múi giờ hoặc đồng hồ thiết bị có dấu hiệu sai, vì sao không nên tự sắp lại lịch sử thành một thứ tự chắc chắn?
5. Một hồ sơ cùng liên kết đơn và vận đơn có bắt buộc bao gồm mọi vấn đề COD của đơn đó không? Khi nào cần tách hồ sơ liên quan?
6. Vì sao trạng thái “đã chuyển, chờ đầu mối nhận” cần khác “đã nhận xử lý”, và thông báo tiếp nhận có phải cam kết bồi thường không?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. Mã vận đơn chỉ là điểm tra cứu; một vận đơn có thể bao phủ nhiều kiện theo mô hình doanh nghiệp. Cần xác định kiện/lần giao bị phản ánh và xác minh vai trò, phạm vi quyền trước khi cung cấp POD; biết mã không tự tạo quyền xem dữ liệu.
2. Không. POD phục vụ xác minh giao đúng phạm vi; khoản thu cần giao dịch thu, biên nhận hoặc nguồn ghi nhận thu hợp lệ liên kết đúng kiện/lần giao. Khi kiểm tra chuyển trả còn cần bảng kê và phân bổ, vì giao hàng, thu tiền và chuyển trả là các nghiệp vụ khác nhau.
3. Trùng yêu cầu cùng kênh và mã yêu cầu phải trả lại mã hồ sơ đã tạo, tránh mở hai luồng xử lý. Trùng sự kiện quét theo định danh nguồn/nội dung phải giữ một sự kiện nghiệp vụ cùng dấu vết nhận lại, tránh nhân đôi giao/thu; mã hồ sơ và mã sự kiện không thay thế nhau.
4. Trục thời gian chưa đáng tin có thể làm một sự kiện cũ trông như mới hoặc ngược lại. Giữ nguyên dữ liệu nguồn, đánh dấu điểm không chắc và yêu cầu đối chiếu nguồn thời gian/bàn giao có thẩm quyền; sửa thứ tự tùy ý sẽ làm sai căn cứ truy vết trách nhiệm.
5. Không. Đối tượng liên quan bổ sung bối cảnh, không tự mở rộng vấn đề chính. Cần tách hồ sơ liên quan khi câu hỏi xử lý và đầu mối khác nhau, chẳng hạn thiếu một kiện và chênh lệch chuyển trả của kiện đã giao; nhờ đó mỗi vấn đề có chủ sở hữu và kết quả riêng.
6. Gửi đi chưa chứng minh đầu mối nhận trách nhiệm, nên phải lưu xác nhận nhận, thời điểm và người/nhóm sở hữu trước khi chuyển trạng thái. Thông báo tiếp nhận chỉ xác nhận đã ghi nhận và nêu bước tiếp theo; điều kiện, thẩm quyền và mức bồi thường thuộc quy trình đánh giá riêng.

</details>

## Checklist nghiệm thu

- [ ] Hồ sơ lưu riêng loại mã và giá trị gốc, không nhập lẫn đơn, kiện, vận đơn, lần giao và khoản thu vào một loại đối tượng.
- [ ] Ca chưa đủ định danh vẫn cấp mã ghi nhận, có lý do chờ và thông tin cần bổ sung, không gắn tùy tiện vào ứng viên đầu tiên.
- [ ] Chỉ cung cấp POD, thông tin người nhận và số liệu COD sau khi kiểm tra đúng vai trò và phạm vi; dữ liệu ngoài hồ sơ không bị lộ.
- [ ] Nhật ký phục vụ tra soát giữ mã sự kiện nguồn, thời điểm xảy ra, thời điểm nhận và múi giờ hoặc cờ thiếu dữ liệu thời gian.
- [ ] Thử bản tin quét gửi lại không tạo lần giao hay khoản thu mới; gửi lại cùng yêu cầu của kênh trả về đúng hồ sơ cũ.
- [ ] Ca giao một phần giữ kết quả từng kiện; POD của kiện đã giao không bác phản ánh về kiện còn lại hoặc tự hoàn tất toàn vận đơn.
- [ ] Sự kiện đến muộn không tự làm lùi trạng thái; điều chỉnh có thẩm quyền phải được phân biệt bằng lý do và liên kết sự kiện bị điều chỉnh.
- [ ] Ca ngoại tuyến có hồ sơ, người theo dõi và mốc cập nhật, ghi bằng chứng chờ đồng bộ thay vì kết luận chắc chắn từ dữ liệu còn thiếu.
- [ ] Chênh lệch COD được đối chiếu đúng khoản thu, dòng phân bổ, đơn vị tiền, mốc khóa và điều chỉnh có căn cứ; không cộng tiền chưa thu.
- [ ] Bàn giao có cả mốc chuyển, xác nhận nhận hoặc lý do trả lại, cùng chủ sở hữu theo dõi; thiếu xác nhận không mang nhãn “đã nhận xử lý”.
- [ ] Sửa phân loại hoặc gắn lại kiện lưu người sửa, thời điểm, lý do, giá trị trước/sau và giữ nguyên lời phản ánh gốc.
- [ ] Tạo hoặc liên kết hồ sơ không tự đổi trạng thái kiện, sửa tiền, xác nhận mất hàng hoặc chấp thuận bồi thường; các ca nghiệm thu kiểm tra cả tác động không được xảy ra.

## Kết luận

Tiếp nhận tra soát tốt bắt đầu từ **đúng đối tượng, đúng phạm vi, đúng bằng chứng và đúng trách nhiệm tiếp theo**. Đơn hàng không phải kiện; vận đơn không phải lần giao; tiền phải thu không phải tiền đã thu hay đã chuyển trả. Hồ sơ phải lưu được sự khác biệt đó, kể cả khi quét trùng, đồng bộ muộn, giao một phần hoặc số tiền chưa khớp. Nhiệm vụ của bước tiếp nhận là làm rõ điều cần điều tra và giao việc có thể theo dõi, không biến phản ánh ban đầu thành một kết luận chưa được chứng minh.

## Tài liệu tham khảo

- [GS1 — EPCIS và Core Business Vocabulary](https://www.gs1.org/standards/epcis)
  Tra cứu cấu trúc thông tin sự kiện và ngữ nghĩa quá trình kinh doanh để xác định bằng chứng truy vết cần giữ khi tiếp nhận tra soát; không dùng chuẩn sự kiện để tự kết luận trách nhiệm hoặc bồi thường.
- [GS1 — Serial Shipping Container Code (SSCC)](https://www.gs1.org/standards/id-keys/sscc)
  Tra cứu định danh đơn vị logistics phục vụ liên kết kiện, quét và bàn giao; đối chiếu phạm vi mã thực tế của doanh nghiệp, không mặc định mã đơn thương mại hay vận đơn là SSCC.
- [ISO — ISO 10002, Quality management — Customer satisfaction — Guidelines for complaints handling in organizations](https://www.iso.org/)
  Tra cứu theo số hiệu ISO 10002 trong danh mục ISO để tham khảo cách tổ chức tiếp nhận, ghi nhận, theo dõi và xử lý khiếu nại. Quy tắc COD, quan hệ vận đơn–kiện và mốc phản hồi trong bài vẫn là chính sách hư cấu, không phải nội dung được gán cho ISO.
