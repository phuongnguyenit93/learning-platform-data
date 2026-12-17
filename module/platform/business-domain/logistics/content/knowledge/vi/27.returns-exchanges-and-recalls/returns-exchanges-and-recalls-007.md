# Đưa hàng về tồn bán được, khu sửa chữa hoặc khu chờ hủy

> **Trọng tâm bài học:** Thiết kế quy tắc phân luồng từng đơn vị hoặc phần số lượng hàng hoàn sang tồn bán được, sửa chữa hay chờ hủy dựa trên thực nhận, kiểm tra và quyết định có thẩm quyền. **Nguyên tắc cốt lõi:** Quyết định xử lý, vị trí vật lý và quyền cấp phát phải được kiểm chứng riêng; một lần quét hoặc một kết quả giao hàng không thay thế được toàn bộ chuỗi bằng chứng bàn giao.

## Mục tiêu học tập

- Phân biệt quyết định xử lý, vị trí giữ hàng, quyền cấp phát và nghĩa vụ tài chính của cùng một dòng hàng hoàn.
- Thiết kế điều kiện chuyển về tồn bán được, chuyển sửa chữa và vào khu chờ hủy ở đúng cấp đơn vị hoặc số lượng thực nhận.
- Đối chiếu nhật ký quét, bằng chứng giao một phần, xác nhận bàn giao và bảng kê COD để giải thích lượng hàng và phần việc còn mở.
- Xử lý quét trùng, sự kiện đến sai thứ tự và đồng bộ sau mất mạng mà không tăng tồn lặp hoặc giải phóng hàng đang bị chặn.
- Viết quy tắc và tiêu chí nghiệm thu kiểm chứng được cả tác động tồn, trách nhiệm giữ hàng và quyền phê duyệt.

Một kiện hoàn đã về kho không có nghĩa là hàng bên trong đã sẵn sàng để bán lại. Kho có thể đã nhận đúng kiện nhưng chưa đếm đủ hàng; sản phẩm có thể còn nguyên vẹn nhưng thuộc đợt thu hồi; hoặc hàng đã sửa xong nhưng chưa được kiểm tra lại. Nếu hệ thống chỉ có nút “nhập hoàn”, những khác biệt này dễ bị gộp thành một lần tăng tồn bán được.

Trong nghiệp vụ **đổi trả và thu hồi**, bài toán cần phân tích là: mỗi đơn vị hàng đã nhận phải đi đâu, ai có quyền quyết định, bằng chứng nào cho phép chuyển trạng thái, và khi nào hệ thống được phép cho đơn hàng mới sử dụng số tồn đó. Bài học tập trung vào hàng tiêu dùng thông thường, không nguy hại, không sinh học và các luồng xử lý đã được doanh nghiệp cho phép. Không đề cập kỹ thuật sửa chữa hoặc phương pháp tiêu hủy.

## 1. Ba đích đến và một trạng thái trung gian bắt buộc

Ba đích đến không phải ba nhãn mô tả hình thức bên ngoài của sản phẩm. Mỗi đích đến kéo theo một nhóm quyền thao tác và một tác động khác nhau lên tồn kho.

| Đích đến | Ý nghĩa nghiệp vụ | Có thể cấp cho đơn bán mới? | Điều kiện rời trạng thái |
|---|---|---|---|
| Tồn bán được | Đã đủ điều kiện tái bán theo chính sách, đã được giải phóng và đặt tại vị trí hợp lệ | Có, nếu không có giữ chỗ hoặc chặn khác | Xuất bán, chuyển kho hoặc bị chặn lại khi có bằng chứng mới |
| Khu sửa chữa | Cần xử lý theo phạm vi sửa chữa được phép; vẫn phải theo dõi từng đơn vị hoặc số lượng | Không | Hoàn tất công việc và kiểm tra lại, hoặc có quyết định xử lý khác |
| Khu chờ hủy | Đã có quyết định đưa vào luồng chờ hủy, còn đang được giữ và kiểm soát | Không | Chỉ xuất khỏi tồn vật lý khi có nghiệp vụ hủy thực tế được cho phép và xác nhận |

Trước khi chọn một trong ba đích đến, cần có **khu tiếp nhận/cách ly chờ đánh giá**. Đây là nơi giữ hàng chưa đủ dữ kiện, hàng đang tranh chấp nhận dạng hoặc hàng chờ kiểm tra. Không đưa hàng chưa rõ tình trạng vào “chờ hủy” chỉ vì chưa biết xử lý ra sao.

Các khái niệm cần tách:

- **Tình trạng hàng:** nguyên vẹn, thiếu phụ kiện, móp bao bì, có lỗi chức năng hoặc chưa xác định.
- **Quyết định xử lý:** cho tái bán, chuyển sửa chữa hoặc chờ hủy.
- **Vị trí vật lý:** khu nhận hoàn, ô bán được, bàn sửa chữa, khu chờ hủy.
- **Khả năng cấp phát:** được phép hay không được phép lấy cho đơn mới.
- **Tình trạng tài chính:** hoàn tiền, đối soát COD hoặc bồi hoàn đã hoàn tất hay còn chênh lệch.

Một sản phẩm có quyết định “cho tái bán” nhưng chưa được xác nhận cất vào ô phù hợp vẫn chưa được cấp phát. Ngược lại, quét sản phẩm vào ô bán được không tự tạo ra quyền tái bán nếu quyết định chất lượng còn thiếu.

## 2. Xác định đúng đối tượng trước khi chuyển hàng

### 2.1. Không xử lý theo mã đơn hàng nếu cần quyết định theo từng sản phẩm

Trong logistics, cần phân biệt các đối tượng sau:

| Đối tượng | Câu hỏi nó trả lời | Không được suy ra chỉ từ đối tượng đó |
|---|---|---|
| Đơn hàng | Khách đã mua những mặt hàng và số lượng nào? | Tất cả mặt hàng trong đơn đều đã hoàn về |
| Kiện hàng | Hàng được đóng trong đơn vị vật lý nào? | Mỗi kiện chỉ chứa một mặt hàng hoặc chỉ có một đích xử lý |
| Vận đơn | Đơn vị vận chuyển đang theo dõi hành trình nào? | Vận đơn đã giao là toàn bộ đơn hàng đã được khách nhận |
| Lần giao | Một lần tiếp cận giao nhận cụ thể có kết quả gì? | Lần giao thất bại nghĩa là hàng đã quay lại kho |
| Hồ sơ hoàn/thu hồi | Việc hoàn được tiếp nhận theo lý do và phạm vi nào? | Số lượng được duyệt hoàn bằng số lượng thực nhận |
| Dòng hàng hoàn/đơn vị hàng | SKU, lô, serial và số lượng nào đang được đánh giá? | Các đơn vị cùng SKU có cùng tình trạng |

Một vận đơn hoàn có thể mang kiện chứa cả sản phẩm đủ điều kiện tái bán và sản phẩm cần sửa. Quyết định cấp kiện như “hoàn tốt” là không đủ để cập nhật tồn nếu các dòng hàng bên trong có kết quả khác nhau.

Với mặt hàng quản lý serial, quyết định gắn đến từng serial. Với mặt hàng không có serial, doanh nghiệp có thể dùng một dòng kiểm tra theo nhóm hàng đồng nhất, nhưng phải tách số lượng theo kết quả. Ví dụ, nhận 5 chiếc cùng SKU, kiểm tra được 3 chiếc đủ điều kiện bán và 2 chiếc cần sửa thì tạo hai phần số lượng có liên kết về cùng lần nhận; không thay cả dòng 5 chiếc thành “đủ điều kiện”.

### 2.2. Dữ liệu tối thiểu của một quyết định xử lý

Một bản ghi quyết định cần đủ để giải thích được việc chuyển tồn sau này:

| Nhóm dữ liệu | Trường tiêu biểu | Mục đích |
|---|---|---|
| Truy vết nguồn | Mã hồ sơ hoàn, đơn gốc, dòng đơn, kiện, vận đơn hoàn, lần nhận | Biết hàng từ đâu đến và đã qua những lần bàn giao nào |
| Nhận dạng thực nhận | SKU, đơn vị tính, serial/lô khi áp dụng, số lượng, chủ sở hữu hàng | Tránh nhập nhầm biến thể hoặc trộn hàng thuộc các chủ khác nhau |
| Kết quả kiểm tra | Tình trạng bao bì, sản phẩm, phụ kiện; mã lỗi; người và thời điểm kiểm tra | Phân biệt bằng chứng quan sát với quyết định phê duyệt |
| Quyết định | Đích xử lý, lý do, người có quyền, phiên bản quyết định | Kiểm soát quyền tái bán, sửa chữa hoặc chờ hủy |
| Di chuyển | Vị trí nguồn, vị trí đích, người giao/nhận, số lượng xác nhận | Đối chiếu quyết định với hàng đang nằm ở đâu |
| Kiểm soát | Cờ chặn thu hồi, chặn tài chính nếu có chính sách, ngoại lệ chưa đóng | Ngăn giải phóng khi vẫn còn điều kiện cản trở |
| Chống ghi nhận lặp | Mã sự kiện, mã nhiệm vụ chuyển, tham chiếu lần ghi sổ | Một thao tác chỉ làm thay đổi tồn một lần |

Không buộc mọi hàng tiêu dùng đều có lô hoặc serial. BA cần xác định cấp truy vết hiện có của từng nhóm hàng. Nếu doanh nghiệp không có dữ liệu đủ chi tiết để loại trừ một đơn vị khỏi phạm vi thu hồi, hệ thống không được tự cho đơn vị đó tái bán bằng cách giả định nó nằm ngoài phạm vi.

## 3. Quy tắc phân luồng: ưu tiên chặn trước, phân loại sau

### 3.1. Trình tự ra quyết định

Có thể mô tả luồng nghiệp vụ như sau:

```mermaid
flowchart TD
    A["Thực nhận tại khu chờ đánh giá"] --> B{"Đủ nhận dạng và chủ hàng?"}
    B -- "Chưa" --> C["Giữ cách ly và mở ngoại lệ"]
    B -- "Đủ" --> D{"Có chặn đang hiệu lực?"}
    D -- "Có" --> E["Giữ không cấp phát theo chỉ dẫn được duyệt"]
    D -- "Không" --> F{"Đủ kết quả kiểm tra?"}
    F -- "Chưa" --> G["Tiếp tục chờ đánh giá"]
    F -- "Đủ" --> H{"Đạt tiêu chuẩn tái bán?"}
    H -- "Đạt" --> I["Duyệt tái bán"]
    I --> J["Xác nhận cất đúng hàng và đúng vị trí"]
    J --> K{"Quyết định còn hiệu lực và không còn chặn?"}
    K -- "Đúng" --> L["Mở cấp phát theo quy tắc tồn"]
    K -- "Không" --> E
    H -- "Không đạt" --> M{"Có luồng sửa được phép và phù hợp?"}
    M -- "Có" --> N["Duyệt và bàn giao sửa chữa"]
    N --> O["Hoàn tất sửa và chờ kiểm tra lại"]
    O --> F
    M -- "Không" --> P["Trình quyết định chờ hủy và giữ không cấp phát"]
    P --> Q["Chỉ bàn giao vào khu chờ hủy khi được duyệt"]
```

“Không sửa được” không phải quyền tự động hủy. Trường hợp chưa được duyệt chờ hủy vẫn ở trạng thái không cấp phát, chờ quyết định. Nếu chính sách cho phép phương án khác ngoài ba đích đang xét, phải mở luồng ngoại lệ đã được cho phép, không ép nó vào một đích sai để đóng hồ sơ.

### 3.2. Điều kiện đưa về tồn bán được

Một bộ điều kiện mẫu để BA thảo luận với vận hành:

1. Đã đối chiếu đúng SKU/biến thể, số lượng và quyền quản lý hàng.
2. Kết quả kiểm tra thỏa tiêu chuẩn tái bán của nhóm hàng, gồm sản phẩm và các thành phần bắt buộc đi kèm.
3. Không có chặn thu hồi hoặc chặn nghiệp vụ đang có hiệu lực.
4. Các bước chuẩn bị trước tái bán mà chính sách yêu cầu đã hoàn tất và có xác nhận. Ví dụ, thay hộp theo quy trình được phép không đồng nghĩa với thay thế kết quả kiểm tra sản phẩm.
5. Người có quyền đã duyệt giải phóng đúng số lượng và phiên bản kết quả kiểm tra.
6. Kho xác nhận đúng hàng, đúng số lượng vào vị trí cho phép bán; hệ thống ghi nhận hoàn tất, không chỉ lưu yêu cầu từ thiết bị.

Không dùng câu “hàng nhìn còn mới thì nhập tồn”. Cần tiêu chí quan sát được, người chịu trách nhiệm và cách chứng minh từng điều kiện.

### 3.3. Điều kiện đưa sang sửa chữa

Cần nêu rõ nhóm lỗi được tiếp nhận, đơn vị có quyền đánh giá, nơi sửa, thời gian chờ mục tiêu và đầu ra của công việc. Đây là tiêu chí vận hành, không phải hướng dẫn kỹ thuật sửa sản phẩm.

Đối với mỗi lần chuyển sang sửa chữa, phải có:

- Lệnh công việc hoặc mã theo dõi, số lượng/serial và tình trạng bàn giao.
- Nơi nhận và xác nhận thực nhận; nếu dùng đơn vị sửa ngoài, theo dõi cả xuất giao, đang vận chuyển và nhận lại.
- Trạng thái không cấp phát trong suốt thời gian xử lý.
- Kết quả công việc, các phần số lượng hoàn thành và phần còn chờ.
- Nhiệm vụ kiểm tra lại độc lập với thao tác “sửa xong”.

Một sản phẩm sửa xong có thể đạt hoặc không đạt tiêu chuẩn tái bán. Không tạo đường tắt từ trạng thái “hoàn tất sửa” sang tồn bán được mà bỏ qua kiểm tra và giải phóng.

### 3.4. Điều kiện đưa vào khu chờ hủy

Chờ hủy là trạng thái kiểm soát tài sản, không phải thùng chứa dữ liệu cho mọi hàng lỗi. Hồ sơ cần có lý do, người quyết định, phạm vi số lượng và chứng cứ hỗ trợ theo chính sách của doanh nghiệp.

Hệ thống phải ngăn lấy hàng chờ hủy cho đơn bán hoặc cho công việc sửa không được duyệt. Trường hợp phát hiện quyết định chờ hủy sai nhưng hàng vẫn còn nguyên tại khu, cần một quy trình xét lại có quyền hạn và lưu vết. Không cho nhân viên chuyển trực tiếp sang ô bán được để “sửa nhầm”.

Chuyển vào khu chờ hủy **không giảm số lượng tồn vật lý**. Thời điểm giảm giá trị kế toán, dự phòng hoặc ghi giảm phải do chính sách kế toán quy định; không suy ra từ tên khu. Việc hủy thực tế là nghiệp vụ tiếp theo, cần phê duyệt và bằng chứng hoàn thành riêng, nằm ngoài thao tác phân khu trong bài này.

## 4. Tách quyết định, di chuyển và mở cấp phát

### 4.1. Mô hình trạng thái theo hai trục

Một chuỗi trạng thái duy nhất thường không đủ diễn tả trường hợp “đã duyệt nhưng chưa cất”. Mô hình nghiệp vụ có thể dùng hai trục:

**Trục xử lý chất lượng:**

```text
CHO_DANH_GIA -> DU_DIEU_KIEN_TAI_BAN
CHO_DANH_GIA -> CAN_SUA_CHUA
CHO_DANH_GIA -> CHO_HUY
```

Ba trạng thái sau là những kết quả thay thế nhau, không phải ba bước tuần tự. Riêng vòng sửa chữa đi theo `CAN_SUA_CHUA -> DANG_SUA -> CHO_KIEM_TRA_LAI`, rồi có quyết định mới phù hợp. Nếu thay đổi quyết định, lưu lịch sử phiên bản thay vì ghi đè mất kết quả cũ.

**Trục thực hiện kho:**

```text
TAI_KHU_CHO_DANH_GIA -> DA_TAO_NHIEM_VU_CHUYEN -> DANG_CHUYEN
                    -> DA_XAC_NHAN_TAI_DICH
```

Trong lúc đang chuyển, hàng vẫn phải có vị trí hoặc trách nhiệm giữ hàng rõ ràng, chẳng hạn “đang chuyển theo nhiệm vụ T-17”. Không để cùng một lượng vừa nằm ở khu nguồn vừa nằm ở đích hoặc biến mất khỏi báo cáo vị trí.

Quyền cấp phát là kết quả của nhiều điều kiện, không phải tên khu duy nhất:

```text
DuocCapPhat = DuDieuKienTaiBan
             VA DaDuyetGiaiPhong
             VA DaXacNhanTaiViTriBanDuoc
             VA KhongConChanHieuLuc
```

Số lượng có thể hứa cho đơn mới còn phải trừ lượng đã giữ chỗ và các cam kết liên quan theo quy tắc tồn của doanh nghiệp. Không tính cả hàng sửa chữa hay chờ hủy vào số lượng này.

### 4.2. Ma trận chuyển trạng thái và tác động tồn

| Sự kiện hợp lệ | Điều kiện trước | Kết quả được phép | Tác động cần kiểm soát |
|---|---|---|---|
| Xác nhận nhận hàng hoàn | Có hàng thực tế, đã đếm và xác định đối tượng đủ để ghi nhận | Tăng lượng đã nhận tại khu chờ đánh giá | Chưa tăng tồn cấp phát; chênh lệch so với dự kiến thành ngoại lệ |
| Duyệt kết quả tái bán | Đủ kiểm tra, đủ quyền, không còn chặn | Cho phép lập nhiệm vụ cất hàng | Chưa mở cấp phát chỉ vì đã duyệt |
| Xác nhận cất vào ô bán được | Đúng nhiệm vụ, đúng vị trí, đúng lượng và quyết định còn hiệu lực | Hoàn tất chuyển nội bộ, mở cấp phát khi đủ mọi điều kiện | Chuyển lượng khỏi khu nguồn một lần |
| Xác nhận nhận tại khu sửa | Có quyết định sửa và nhiệm vụ phù hợp | Theo dõi lượng đang sửa | Tổng tồn đang quản lý không tăng thêm |
| Xác nhận sửa xong | Công việc có kết quả, số lượng không vượt lượng nhận sửa | Chờ kiểm tra lại | Chưa tăng lượng bán được |
| Xác nhận vào khu chờ hủy | Quyết định chờ hủy được duyệt và còn hiệu lực | Theo dõi lượng chờ hủy, khóa cấp phát | Không ghi thành “đã hủy”, không tự xóa tồn |
| Phát hiện chặn thu hồi mới | Phạm vi chặn khớp với hàng đang quản lý | Khóa cấp phát, yêu cầu xử lý lượng đã được phân bổ | Không xóa lịch sử đã nhập; ngăn xuất tiếp theo phạm vi chặn |

BA cần thống nhất ranh giới trách nhiệm giữa kiểm tra chất lượng, kho, quản lý xử lý hàng và tài chính. Ví dụ, nhân viên nhận hoàn ghi nhận thực tế; người kiểm tra kết luận tình trạng; người có quyền phê duyệt đích đến; kho xác nhận di chuyển. Cách phân vai cụ thể tùy quy mô, nhưng quyền ghi nhận quan sát không mặc nhiên bao gồm quyền cho tái bán hoặc hủy.

### 4.3. Những bất biến để đối soát

Ở một thời điểm chốt dữ liệu, với phạm vi chỉ gồm một nhóm hàng hoàn đã nhận và chưa có xuất ra ngoài, có thể kiểm tra:

```text
TongDaNhan = ChoDanhGia + DuocGiuTaiKhuBanDuoc
           + TaiKhuSua + TaiKhuChoHuy + DangChuyenNoiBo
```

Mỗi đơn vị chỉ thuộc một nhóm vị trí tại một thời điểm. Nhóm “tại khu bán được” có thể bao gồm lượng vừa bị chặn lại, nên không đồng nghĩa toàn bộ đều được cấp phát. Khi có xuất giao sửa ngoài hoặc nghiệp vụ xuất khác, phải mở rộng phương trình theo phạm vi kho và quyền quản lý, không áp dụng máy móc công thức trên.

Các bất biến khác:

- Tổng số lượng quyết định cho các đích không vượt lượng thực nhận đủ điều kiện xử lý.
- Tổng lượng hoàn tất của nhiệm vụ không vượt lượng nhiệm vụ còn mở.
- Một serial không đồng thời thuộc hai vị trí hoặc hai lệnh sửa đang hoạt động.
- Số lượng dự kiến hoàn còn thiếu không được coi là hàng đang nằm trong kho.
- Hủy nhiệm vụ di chuyển chưa thực hiện không được làm giảm hàng thực tế tại nguồn.
- Mỗi lần mở cấp phát phải truy ra quyết định, bằng chứng kiểm tra và lần xác nhận vị trí tương ứng.

## 5. Dùng bằng chứng đúng mục đích, kể cả khi dữ liệu đến muộn

### 5.1. Nhật ký quét mã không thay thế toàn bộ hồ sơ

| Bằng chứng | Xác nhận tốt nhất điều gì? | Giới hạn |
|---|---|---|
| Nhật ký quét mã | Ai quét đối tượng nào, tại điểm nào, theo nhiệm vụ nào | Một lần quét mã kiện không chứng minh tình trạng từng sản phẩm |
| Biên bản kiểm đếm/kiểm tra | Số lượng thực nhận, tình trạng, phụ kiện, nhận dạng | Không tự chứng minh hàng đã cất vào đích |
| Bằng chứng giao hàng, giao một phần | Phần khách đã nhận, phần từ chối theo lần giao và chứng cứ được ghi nhận | Không chứng minh phần từ chối đã quay lại kho |
| Bàn giao vận chuyển hoàn | Trách nhiệm đối với kiện qua từng chặng | Không thay thế việc đếm và kiểm tra tại kho nhận |
| Bảng kê COD và chứng từ nộp tiền | Khoản phải thu, đã thu, đã nộp và chênh lệch | Không kết luận hàng lỗi, đạt tái bán hay đã hủy |
| Xác nhận vào vị trí đích | Hàng đã chuyển tới đâu và bao nhiêu | Chỉ hợp lệ khi nhiệm vụ, quyết định và phạm vi lượng còn hiệu lực |

Ví dụ, bằng chứng của lần giao ghi nhận khách nhận 2 trong 3 sản phẩm. Kho không được ghi tăng 1 sản phẩm hoàn chỉ dựa trên kết quả lần giao. Lượng này chỉ được ghi nhận tại kho khi đã thực nhận; nếu trên đường hoàn bị thiếu thì đây là ngoại lệ bàn giao, không phải tồn chờ kiểm tra có thể phân loại.

### 5.2. Quét trùng

Cần phân biệt hai dạng lặp:

1. **Cùng một sự kiện được gửi lại:** thiết bị gửi lại vì chưa nhận phản hồi. Hệ thống nhận ra mã sự kiện và trả kết quả đã ghi nhận; không tăng lượng lần hai.
2. **Hai sự kiện khác mã nhưng cùng thao tác thực tế:** nhân viên quét lại một serial hoặc quét vượt lượng nhiệm vụ. Hệ thống kiểm tra đối tượng, trạng thái và số lượng còn lại để chặn ghi nhận lặp về nghiệp vụ.

Với hàng không quản lý serial, không thể chỉ nhìn mã SKU để biết hai lần quét có trùng một chiếc hay không. Cần quy ước ghi nhận số lượng theo nhiệm vụ, vật chứa hoặc phiên kiểm đếm, cùng cách xác nhận phần lượng còn lại. Quét nhiều lần mã SKU không được tự xem là có thêm nhiều đơn vị.

### 5.3. Cập nhật sai thứ tự

Giả sử máy chủ nhận sự kiện “cất vào ô bán được” trước sự kiện “duyệt tái bán”. Máy chủ không nên tự tạo quyết định duyệt để làm hợp lệ thao tác cất. Có thể giữ sự kiện chờ xác minh hoặc từ chối có lý do tùy thiết kế, nhưng phải bảo đảm:

- Không mở cấp phát khi điều kiện tiền nhiệm chưa được xác minh.
- Không làm mất dấu hàng thực tế đã được đặt sai chỗ.
- Khi đủ dữ liệu, chỉ xử lý một lần và kiểm tra lại chặn đang hiệu lực.
- Nhân viên thấy rõ việc nào đang chờ, vì sao chờ và ai cần xử lý.

Lưu cả thời điểm thao tác trên thiết bị và thời điểm máy chủ tiếp nhận. Thứ tự hiển thị theo giờ thiết bị không đủ để quyết định phiên bản hợp lệ vì đồng hồ có thể lệch. Quan hệ với nhiệm vụ, phiên bản quyết định và lịch sử xác nhận quan trọng hơn việc chọn bản ghi có dấu giờ lớn nhất.

### 5.4. Mất kết nối

BA cần thống nhất thao tác nào được ghi tạm khi mất mạng và thao tác nào cần xác nhận trực tuyến. Một phương án kiểm soát là cho phép lưu biên bản nhận hoặc chuyển hàng tạm, nhưng vẫn giữ lượng ở trạng thái không cấp phát đến khi máy chủ xác nhận đủ điều kiện.

Trong thời gian chờ đồng bộ, khu vật lý phải có cách nhận diện hàng “chưa được giải phóng”, tránh nhân viên khác lấy bán dựa trên vị trí bên ngoài. Khi có mạng trở lại, hệ thống kiểm tra lại trạng thái hiện tại, kể cả chặn thu hồi vừa phát sinh. Không phát lại mù quáng quyết định cũ rồi mở cấp phát.

Nếu đồng bộ bị từ chối trong khi hàng đã chuyển thực tế, cần tạo ngoại lệ vị trí để điều chỉnh có kiểm soát. Không chỉ xóa hàng khỏi màn hình thiết bị và coi như việc di chuyển chưa từng xảy ra.

### 5.5. Lệch COD

Chênh lệch COD và tình trạng sản phẩm thuộc hai trục khác nhau. Hàng đủ tiêu chuẩn chất lượng không trở thành hàng lỗi chỉ vì thiếu tiền nộp. Tuy nhiên, chính sách doanh nghiệp có thể yêu cầu chặn giải phóng tồn cho đến khi xác minh một loại tranh chấp cụ thể.

Yêu cầu phải chỉ rõ: loại chênh lệch nào tạo chặn, áp dụng cho dòng hàng hay cả hồ sơ, ai gỡ chặn và khi gỡ có cần kiểm tra lại điều kiện khác không. Nếu không có quy tắc chặn đã được xác nhận, ghi nhận ngoại lệ tài chính riêng, không tự sáng tạo chặn toàn bộ hàng hoàn.

Hoàn tiền khách cũng không chứng minh hàng đã về kho, và việc đưa hàng về tồn bán được không tự động đồng nghĩa đã hoàn tiền. Các bước có thể liên quan qua hồ sơ nhưng phải có chứng cứ hoàn tất riêng.

## 6. Sản phẩm mẫu: một lần hoàn, ba đích đến

### 6.1. Dữ kiện

Đây là tình huống giả lập để phân tích, không phải chính sách chung cho mọi doanh nghiệp.

Đơn `DH-240` gồm 5 chiếc túi đựng đồ vải cùng SKU `TUI-X`, giá 200.000 đồng/chiếc. Không có phí giao hàng hoặc giảm giá trong tình huống này. Doanh nghiệp gắn mã theo dõi từng chiếc là `T01` đến `T05` trong suốt quy trình hoàn.

- Kiện `K-240` đi theo vận đơn giao `VD-G240`.
- Ở lần giao `LG-240-1`, bằng chứng giao một phần xác nhận khách nhận `T01`, từ chối `T02` đến `T05`.
- COD phải thu của lần giao này là 200.000 đồng. Bằng chứng giao nhận ghi đã thu đủ, nhưng bảng kê nộp tiền hiện chỉ ghi 180.000 đồng. Chênh lệch 20.000 đồng đang chờ đối soát.
- Bốn chiếc từ chối được đóng trong kiện hoàn `KH-240`, đi theo vận đơn hoàn `VD-H240` và hồ sơ `HT-240`.
- Kho thực nhận đủ 4 chiếc, kiểm đếm và chụp bằng chứng gắn với từng mã. Không có chặn thu hồi, tranh chấp nhận dạng hoặc chủ hàng.

Kết quả kiểm tra và chính sách được cung cấp cho bài tập:

| Mã hàng | Kết quả | Quyết định đã được duyệt |
|---|---|---|
| T02, T03 | Đủ điều kiện tái bán | Chuyển vào khu bán được |
| T04 | Cần xử lý đường may theo luồng sửa được phép | Chuyển sửa chữa, kiểm tra lại sau hoàn tất |
| T05 | Không đạt tiêu chuẩn và không nằm trong phạm vi sửa được phép | Chuyển khu chờ hủy, chưa có nghiệp vụ hủy thực tế |

Doanh nghiệp quy định ngoại lệ nộp thiếu COD trong ca này không chặn phân loại hoặc giải phóng hàng đã nhận đủ; tài chính phải tiếp tục đối soát riêng.

Trong quá trình thao tác:

1. Kho xác nhận `T02` vào ô bán được. Thiết bị gửi lại chính sự kiện đó thêm một lần do mất phản hồi.
2. Với `T03`, máy chủ nhận sự kiện cất hàng trước bản ghi duyệt tái bán. Sự kiện cất được giữ chờ. Sau đó máy chủ nhận được phê duyệt hợp lệ, kiểm tra đủ tiền nhiệm và xác nhận lại việc cất hàng. Không có chặn mới.
3. `T04` được khu sửa chữa xác nhận nhận đủ. Chưa có kết quả sửa xong.
4. `T05` đã được xác nhận nhận tại khu chờ hủy.

### 6.2. Yêu cầu đối chiếu sản phẩm mẫu

Trước khi đọc phần đối chiếu, hãy trả lời:

1. Kho được ghi nhận bao nhiêu chiếc từ lần hoàn này? Vì sao không phải 5 chiếc?
2. Sau khi hoàn tất xử lý cả bốn thao tác, lượng bán được, sửa chữa và chờ hủy là bao nhiêu?
3. Tại thời điểm sự kiện cất `T03` còn chờ phê duyệt, lượng có thể cấp phát từ lần hoàn này là bao nhiêu?
4. Sự kiện gửi lại của `T02` có làm tăng tồn không? Cần kiểm tra gì ngoài mã sự kiện nếu nhân viên quét lại bằng một sự kiện khác?
5. Chênh lệch COD bao nhiêu và có thay đổi đích xử lý của `T05` không?
6. Có thể đóng hồ sơ phân luồng không? Có thể đồng thời kết luận sửa chữa, hủy và đối soát COD đều đã xong không?

### 6.3. Đối chiếu lập luận

<details>
<summary>Đáp án 1–6 và bảng đối soát hoàn chỉnh của sản phẩm mẫu</summary>

**1. Lượng thực nhận.** Kho nhận **4 chiếc**, là `T02` đến `T05`. `T01` đã được khách nhận, không có trong kiện hoàn. Giao một phần không phải hoàn toàn bộ đơn.

**2. Đối soát tại các đích.** Sau khi các sự kiện hợp lệ đã được xác nhận:

| Nhóm | Số lượng | Ghi chú |
|---|---:|---|
| Bán được | 2 | T02, T03; giả sử không có giữ chỗ nào khác |
| Sửa chữa | 1 | T04; chưa đủ điều kiện bán |
| Chờ hủy | 1 | T05; vẫn còn trong tồn vật lý |
| Chờ đánh giá/đang chuyển | 0 | Bốn chiếc đã được xác nhận tại đúng đích |
| Tổng tồn vật lý từ lần hoàn | 4 | 2 + 1 + 1, không cộng sự kiện gửi lại |

**3. Lượng cấp phát trong lúc chờ.** Khi sự kiện của `T03` còn chờ, chỉ **1 chiếc** từ lần hoàn đủ điều kiện cấp phát là `T02`. Dù `T03` thực tế đã ở ô bán được, nó vẫn phải bị khóa cho đến khi hệ thống xác minh và xác nhận đủ điều kiện. Trong đối soát vị trí, vẫn ghi nhận nơi thực tế của `T03` cùng trạng thái chưa giải phóng.

**4. Chống ghi nhận lặp.** Sự kiện gửi lại của `T02` không làm tăng lượng. Nếu nhận một sự kiện khác mã cho cùng chiếc `T02`, phải phát hiện chiếc này đã hoàn tất cùng nhiệm vụ, không còn lượng để chuyển thêm. Trường hợp cần chuyển thật sang vị trí khác phải có nhiệm vụ mới phù hợp, không tái dùng thao tác nhập hoàn.

**5. Đối soát COD.** Chênh lệch COD là **20.000 đồng = 200.000 - 180.000**. Không tính 4 chiếc hoàn thành khoản phải thu thêm trong lần giao này. Theo dữ kiện chính sách, chênh lệch không chặn giải phóng `T02`, `T03` và không thay đổi quyết định chất lượng của `T05`.

**6. Mốc hoàn tất.** Có thể hoàn tất **bước phân luồng kho** khi bốn chiếc đã có quyết định và đã bàn giao đủ vào đích, nếu quy trình định nghĩa mốc đóng này như vậy. Không thể kết luận hồ sơ đầu cuối đã giải quyết hết: `T04` còn sửa chữa và kiểm tra lại, `T05` còn chờ nghiệp vụ hủy, tài chính còn 20.000 đồng cần đối soát. Trạng thái tổng phải phản ánh được những phần việc còn mở thay vì chỉ có một nhãn “đã xử lý”.

</details>

### 6.4. Bộ quy tắc đầu ra và lý do thiết kế

Bộ quy tắc sau là sản phẩm bàn giao áp dụng riêng cho `HT-240`; mỗi nhiệm vụ phải lưu mã hàng, hồ sơ hoàn, quyết định và phiên bản, nguồn–đích, người giao–nhận, lượng xác nhận và mã sự kiện.

| Quy tắc | Điều kiện và bằng chứng | Kết quả nghiệp vụ cần lưu |
|---|---|---|
| R1 — Nhận hoàn | Kho đã kiểm đếm T02–T05, liên kết KH-240 và VD-H240 | Tạo 4 đơn vị thực nhận không cấp phát; không nhập lại T01 theo số lượng đơn gốc |
| R2 — Giải phóng | T02 hoặc T03 có kiểm tra đạt, duyệt hiện hành, xác nhận cất hợp lệ và không có chặn | Hoàn tất một nhiệm vụ cho đúng mã hàng; cho cấp phát phần đủ điều kiện, không giải phóng cả kiện |
| R3 — Sự kiện lặp hoặc chờ | T02 gửi lại sự kiện đã ghi nhận; T03 chưa xác minh đủ tiền nhiệm | T02 nhận lại kết quả cũ, không ghi sổ thêm; T03 có ngoại lệ chờ và vị trí thực tế, chỉ giải phóng sau xác minh |
| R4 — Bàn giao sửa | Quyết định sửa T04 còn hiệu lực và nơi sửa xác nhận nhận | Giữ T04 không cấp phát, gắn trách nhiệm nơi sửa; yêu cầu kiểm tra lại sau hoàn tất công việc |
| R5 — Bàn giao chờ hủy | Có phê duyệt cho T05 và xác nhận nhận tại khu kiểm soát | Giữ T05 trong tồn vật lý, khóa cấp phát; không ghi là đã hủy và không tự ghi giảm |
| R6 — Kết thúc bước kho | Cả 4 đơn vị có đích và bàn giao hợp lệ; ngoại lệ COD không chặn theo chính sách ca này | Đóng bước phân luồng, còn mở công việc sửa, chờ xử lý tiếp được phép và đối soát 20.000 đồng |

Ba lựa chọn thiết kế quan trọng:

1. **Quyết định theo mã hàng thay vì theo kiện:** cùng KH-240 có ba kết quả khác nhau, nên một trạng thái ở cấp kiện sẽ làm sai quyền cấp phát của ít nhất một phần hàng.
2. **Tách phê duyệt khỏi xác nhận di chuyển:** việc T03 đã nằm tại ô không đủ chứng minh được phép bán. Hai bằng chứng riêng giúp điều tra thao tác sai thứ tự mà không làm mất dấu vị trí.
3. **Tách đóng bước kho khỏi nghĩa vụ đầu cuối:** T04, T05 và khoản COD có người phụ trách, bằng chứng và mốc kết thúc khác nhau. Nhãn tổng hợp phải chỉ ra phần còn mở để không bỏ quên việc sau bàn giao.

**Nhánh biên để nghiệm thu:** nếu xuất hiện chặn thu hồi cho T03 trước lúc giải quyết sự kiện chờ, R2 không còn thỏa. Hệ thống vẫn giữ vị trí thực tế, không tăng lượng cấp phát, mở việc xử lý theo chỉ dẫn được duyệt và chỉ đóng nhiệm vụ khi bàn giao kiểm soát đã được xác nhận; không áp dụng lại kết quả “không có chặn” đã cũ.

## 7. Tiêu chí nghiệm thu cho luồng phân khu

Các tiêu chí dưới đây mô tả hành vi cần quan sát được. BA cần thay mã, vai trò và ngưỡng theo quy trình thực tế trước khi đưa vào bộ kiểm thử.

### 7.1. Đưa hàng đạt về tồn bán được

**Cho trước:** một đơn vị đã được kiểm tra đạt, có phê duyệt còn hiệu lực, không bị chặn và đang ở khu chờ đánh giá.

**Khi:** nhân viên xác nhận cất đúng đơn vị vào ô bán được được phép.

**Thì:** hệ thống ghi nhận chuyển nội bộ một lần, giảm lượng ở nguồn tương ứng, tăng lượng tại đích, mở cấp phát theo điều kiện tồn và lưu đủ người, thời điểm, nhiệm vụ, quyết định. Nếu vị trí đích không hợp lệ, không mở cấp phát; nếu hàng đã chuyển ngoài thực tế phải có ngoại lệ để xử lý vị trí.

### 7.2. Nhận hoàn một phần và phân loại tách lượng

**Cho trước:** dự kiến nhận 5 chiếc nhưng kho mới nhận 3; trong đó 2 chiếc đạt tái bán, 1 chiếc cần sửa.

**Khi:** kho xác nhận kiểm đếm và phân luồng 3 chiếc.

**Thì:** chỉ 3 chiếc được ghi vào tồn đã nhận, 2 chiếc còn thiếu được theo dõi riêng. Hai chiếc đạt chỉ có thể được cấp phát sau khi đủ điều kiện cất hàng; chiếc cần sửa không được gộp vào lượng bán được. Hệ thống không tự đóng phần chưa nhận hoặc gán một quyết định cho cả 5 chiếc.

### 7.3. Quét trùng và gửi lại sau mất kết nối

**Cho trước:** một sự kiện hoàn tất cất hàng đã được ghi sổ thành công nhưng thiết bị chưa nhận phản hồi.

**Khi:** thiết bị gửi lại sự kiện, kể cả sau khi kết nối lại.

**Thì:** hệ thống trả kết quả nhất quán với lần ghi nhận trước, không tăng tồn hoặc giảm nguồn lần hai. Nếu là sự kiện mới nhưng cùng đơn vị và nhiệm vụ đã hoàn tất, thao tác cũng không làm phát sinh lượng mới; nhật ký ghi rõ lý do không thực hiện.

### 7.4. Dữ liệu đến sai thứ tự hoặc quyết định bị thay thế

**Cho trước:** sự kiện cất hàng đến trước phê duyệt, hoặc đang tham chiếu một phiên bản quyết định đã bị thay thế.

**Khi:** hệ thống xử lý sự kiện.

**Thì:** không mở cấp phát dựa trên điều kiện chưa hợp lệ. Sự kiện được giữ chờ hoặc trả lỗi theo thiết kế đã thống nhất, có người chịu trách nhiệm xử lý. Sau khi nhận phê duyệt, hệ thống kiểm tra lại phiên bản và các chặn hiện hành trước khi xác nhận, không chỉ sắp xếp lại nhật ký theo thời gian.

### 7.5. Hàng sửa xong nhưng chưa kiểm tra lại

**Cho trước:** khu sửa báo hoàn thành 3 trong 4 chiếc đã nhận sửa.

**Khi:** kết quả hoàn thành được xác nhận.

**Thì:** 3 chiếc chuyển sang chờ kiểm tra lại, 1 chiếc vẫn đang sửa; lượng bán được chưa tăng. Chỉ phần được kiểm tra đạt, được duyệt và cất hợp lệ mới có thể tái bán. Không ép cả 4 chiếc theo cùng kết quả.

### 7.6. Hàng chờ hủy và yêu cầu đổi quyết định

**Cho trước:** một đơn vị đã vào khu chờ hủy, chưa có xác nhận hủy thực tế.

**Khi:** nhân viên thử lấy cho đơn mới hoặc tự chuyển sang ô bán được.

**Thì:** không cho cấp phát hoặc chuyển vượt quyền; tồn vật lý vẫn được theo dõi. Nếu cần xét lại, hệ thống yêu cầu luồng phê duyệt phù hợp và giữ lịch sử quyết định cũ. Không cho xem “đã vào khu chờ hủy” như bằng chứng “đã hủy”.

### 7.7. Chặn thu hồi phát sinh trong lúc ngoại tuyến

**Cho trước:** thiết bị lưu tạm xác nhận cất hàng theo quyết định cũ; trong lúc mất mạng, phạm vi hàng đó bị đặt chặn thu hồi trên hệ thống trung tâm.

**Khi:** thiết bị đồng bộ.

**Thì:** không mở cấp phát theo bản cũ. Hệ thống giữ chặn, ghi nhận ngoại lệ vị trí nếu cần và giao việc đưa hàng về khu kiểm soát. Nhật ký phải thể hiện cả thao tác đã xảy ra ngoài thực tế và lý do không được giải phóng.

### 7.8. Chênh lệch COD không bị che bởi hoàn tất kho

**Cho trước:** phân luồng vật lý đã hoàn tất, nhưng còn khoản chênh COD đang mở.

**Khi:** người dùng xem hoặc đóng bước kho.

**Thì:** hệ thống có thể hoàn tất bước kho nếu đủ điều kiện của bước này, nhưng không tự xóa ngoại lệ COD hay đánh dấu toàn bộ nghĩa vụ đã xong. Chặn tài chính, nếu chính sách có quy định, chỉ được gỡ bởi vai trò và bằng chứng tương ứng.

## 8. Đầu ra BA cần bàn giao cho vận hành và đội hệ thống

Một bộ yêu cầu dùng được nên cho phép người khác truy từ quy tắc đến sự kiện và số tồn, thay vì chỉ mô tả ba nút chọn đích đến.

- **Bảng tiêu chuẩn theo nhóm hàng:** điều kiện tái bán, phạm vi sửa được phép, căn cứ chờ hủy, tình huống giữ cách ly và người có quyền quyết định. Các tiêu chuẩn chưa được xác nhận phải ghi là điểm cần chốt, không biến thành quy tắc ngầm.
- **Mô hình đối tượng và quan hệ:** đơn hàng, kiện, vận đơn, lần giao, hồ sơ hoàn, dòng hàng, đơn vị theo dõi và nhiệm vụ di chuyển; nêu cấp áp dụng cho từng trạng thái.
- **Ma trận chuyển trạng thái:** sự kiện khởi phát, điều kiện trước, người xác nhận, bằng chứng, tác động tồn và đường xử lý ngoại lệ.
- **Quy tắc đối soát:** lượng dự kiến so với thực nhận; lượng tại từng khu; nhiệm vụ quá hạn chưa xác nhận; serial trùng; lượng không cấp phát và lý do; hồ sơ phân luồng xong nhưng còn sửa, chờ hủy hoặc COD.
- **Mẫu màn hình và nhật ký:** cho thấy quyết định hiện hành, vị trí thực tế, khả năng cấp phát và phần việc còn mở là những thông tin riêng. Công nghệ quét mã, thiết bị ngoại tuyến hoặc tích hợp WMS chỉ có ý nghĩa khi hỗ trợ người vận hành hiểu đúng các thông tin này.
- **Bộ tình huống nghiệm thu:** có cả ca bình thường, nhận thiếu, chia kết quả trên cùng SKU, quét trùng, sai thứ tự, mất mạng và chặn mới phát sinh; kết quả kỳ vọng phải kiểm tra được cả tồn lẫn trách nhiệm bàn giao.

Điểm kiểm soát cuối cùng là: **hàng về kho, hàng được quyết định đích đến, hàng được bàn giao vào đích và hàng được phép bán lại là bốn sự kiện khác nhau**. Tách đúng bốn sự kiện này giúp kho không bán nhầm hàng chưa đủ điều kiện, không làm mất dấu hàng sửa chữa/chờ hủy và không đóng nhầm các nghĩa vụ còn tồn tại sau một lần hoàn.

## Lỗi thường gặp và cách sửa

| Lỗi / biểu hiện sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Nhập lại toàn bộ đơn khi vận đơn ghi hoàn | Nhầm kết quả giao hoặc vận chuyển với thực nhận; hàng khách đã nhận cũng bị cộng tồn | Sai: đơn 5 chiếc bị nhập hoàn 5. Đúng: đối chiếu lần giao, kiện hoàn và kiểm đếm; chỉ ghi lượng kho xác nhận nhận, phần thiếu theo dõi riêng |
| Gán cả kiện là “bán được” | Dùng cấp kiện để thay kết quả từng dòng; hàng cần sửa bị cấp cho đơn mới | Tách theo mã hàng hoặc lượng đồng nhất của cùng SKU. Mỗi phần có kết quả kiểm tra, quyết định và nhiệm vụ riêng; tổng phần tách không vượt thực nhận |
| Quét vào ô bán được là tự mở cấp phát | Nhầm vị trí với quyền bán; hàng chưa được duyệt hoặc có chặn vẫn có thể bị lấy | Kiểm tra đồng thời quyết định hiện hành, giải phóng, xác nhận đích và chặn. Đã đặt sai ô thì khóa cấp phát, ghi vị trí thực tế và giao xử lý ngoại lệ |
| Tăng tồn cho mỗi lần gửi lại hoặc dùng mã sự kiện mới để nhập lại cùng chiếc | Chỉ đếm số bản tin hoặc chỉ chống trùng theo mã bản tin; nguồn giảm hai lần, đích tăng hai lần | Trả kết quả cũ cho cùng mã sự kiện; với mã khác, kiểm tra đơn vị hàng, nhiệm vụ, trạng thái và lượng còn lại trước khi ghi nhận |
| Đồng bộ theo giờ thiết bị rồi áp dụng phê duyệt cũ | Bỏ qua phiên bản hoặc chặn mới; hàng thu hồi được giải phóng sau lúc có mạng lại | Giữ không cấp phát khi chưa được máy chủ xác nhận; kiểm tra tiền nhiệm, phiên bản, chặn hiện hành và giữ cả hai mốc thời gian để điều tra |
| “Sửa xong” được chuyển thẳng sang bán | Lấy hoàn tất công việc thay kiểm tra chất lượng; phần sửa chưa đạt hoặc chưa nhận lại vẫn bị hứa bán | Tạo trạng thái chờ kiểm tra lại theo lượng hoàn thành; chỉ giải phóng phần đạt sau phê duyệt và bàn giao vị trí hợp lệ |
| Đưa vào khu chờ hủy là xóa luôn tồn | Nhầm quyết định/phân khu với hoàn thành xử lý tài sản; không còn số để đối chiếu hàng đang giữ | Giữ lượng vật lý và người chịu trách nhiệm tại khu; chỉ nghiệp vụ tiếp theo được phép, đủ phê duyệt và bằng chứng mới làm thay đổi tồn theo phạm vi của nó |
| Đóng bước kho làm mất ngoại lệ COD | Dùng một nhãn hoàn tất cho cả kho và tài chính; thiếu tiền không còn ai theo dõi | Đóng riêng bước phân luồng, giữ khoản chênh, người phụ trách và chứng từ đối soát; chỉ chặn hàng theo chính sách đã được xác nhận |

## Bài thực hành

Mỗi bài là một ca giả lập **độc lập**, không cộng số lượng hoặc số tiền giữa các bài. Hàng đều là hàng tiêu dùng thông thường, không nguy hại, không sinh học; chỉ xét phân loại, quyền cấp phát và bàn giao được phép, không thực hiện sửa chữa hay hủy thực tế.

1. **Phân luồng cơ bản và nhận thiếu.** Hồ sơ `HT-A` dự kiến nhận 8 hộp đựng đồ cùng SKU; kho thực nhận 6, đã nhận dạng đủ. Kiểm tra và phê duyệt hiện hành phân 3 hộp đạt tái bán, 2 hộp vào luồng sửa được phép, 1 hộp vào khu chờ hủy. Cả 6 đã được nơi nhận xác nhận đúng đích; không có chặn hoặc giữ chỗ. **Đầu ra:** lập bảng số lượng tại ba đích, lượng cấp phát, lượng chưa nhận và tổng vật lý; nêu một quy tắc không được dùng để tự đóng 2 hộp còn thiếu.

2. **Hai dạng quét lặp.** Hồ sơ `HT-B` đã nhận đủ ba chiếc có mã `B01`, `B02`, `B03` tại khu chờ đánh giá. Nhiệm vụ `NB-1` cho chuyển riêng B01 vào ô bán được với quyết định còn hiệu lực và không có chặn. Máy chủ đã ghi nhận thành công sự kiện `E-B1`; sau đó nhận lại E-B1 và nhận sự kiện mới `E-B2` cũng yêu cầu hoàn tất B01 theo NB-1. Hai chiếc còn lại chưa được duyệt. **Đầu ra:** ghi kết quả cho từng sự kiện, lượng tại nguồn/đích, lượng cấp phát và hai lớp kiểm tra chống trùng.

3. **Mất mạng, cập nhật trễ và chặn mới.** `C01` thuộc hồ sơ `HT-C` được duyệt tái bán theo quyết định `Q-C/v1`. Nhân viên đặt vào ô bán khi ngoại tuyến và lưu sự kiện tạm; trước khi sự kiện đến máy chủ, quản lý đã đặt chặn thu hồi có hiệu lực cho C01. Khi có mạng, sự kiện cất đến trước bản ghi bàn giao nguồn. Thiết bị vẫn hiện “đã cất”; chưa có đơn nào được cấp C01. **Đầu ra:** lập bảng phân biệt vị trí thực tế, trạng thái xác nhận, quyền cấp phát và người giữ trách nhiệm; viết hai tiêu chí Cho trước–Khi–Thì cho lần đồng bộ và khi bản ghi bàn giao đến sau. Giả định quy trình giao kho đang giữ hàng xử lý ngoại lệ vị trí cho đến khi bên nhận kiểm soát xác nhận bàn giao.

4. **Thiết kế tổng hợp với giao một phần và COD.** Đơn `DH-D` gồm 7 chiếc giỏ nhựa cùng giá 100.000 đồng/chiếc, không phí hoặc giảm giá. Bằng chứng lần giao `LG-D1` xác nhận khách nhận 3, từ chối 4; đã thu 300.000 đồng, bảng kê đã nộp 280.000 đồng. Kiện hoàn `KH-D` dự kiến có 4 nhưng kho chỉ nhận 3. Trong số thực nhận, có 1 chiếc đạt và đã được duyệt/cất đúng ô, 1 chiếc đã bàn giao khu sửa, 1 chiếc có quyết định chờ hủy nhưng vẫn ở khu chờ đánh giá, chưa bàn giao đích. Không có giữ chỗ hay chặn; chính sách ca này không dùng chênh COD để chặn phân luồng. **Đầu ra:** lập bảng đối soát hàng và tiền, nêu việc còn mở cùng vai trò phụ trách, quyết định có được đóng bước phân luồng không, và viết ba tiêu chí nghiệm thu cho chiếc chưa vào khu chờ hủy, phần hoàn thiếu và khoản COD.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

**1. Phân luồng cơ bản và nhận thiếu.**

| Chỉ tiêu của HT-A | Số hộp | Giải thích |
|---|---:|---|
| Tại khu bán được | 3 | Đã kiểm tra, duyệt và cất hợp lệ |
| Tại khu sửa | 2 | Chưa đủ điều kiện tái bán |
| Tại khu chờ hủy | 1 | Vẫn được theo dõi trong tồn vật lý |
| Có thể cấp phát | 3 | Không có chặn hoặc giữ chỗ theo đề |
| Dự kiến nhưng chưa nhận | 2 | Bằng 8 trừ 6, không phải tồn trong kho |
| Tổng vật lý đã nhận | 6 | Bằng 3 + 2 + 1, không cộng thêm lượng cấp phát |

Không được dùng quy tắc “đã có quyết định cho phần thực nhận thì đóng toàn hồ sơ”. Hai hộp thiếu cần ngoại lệ đối chiếu bàn giao; chỉ được kết thúc phần thiếu theo quy trình được phép với căn cứ riêng, không tạo tồn giả để khớp dự kiến.

**2. Hai dạng quét lặp.**

| Sự kiện | Kết quả xử lý | Thay đổi lượng do bản tin này |
|---|---|---|
| E-B1 lần đầu | Hoàn tất NB-1 cho B01 | Chuyển 1 từ nguồn sang đích |
| E-B1 gửi lại | Trả kết quả đã ghi nhận | 0 |
| E-B2 | Không thực hiện hoàn tất lần nữa; ghi lý do NB-1/B01 đã hoàn tất | 0 |

Cuối ca: nguồn 2, đích 1, tổng vật lý 3, cấp phát 1. Lớp thứ nhất đối chiếu mã sự kiện để an toàn khi gửi lại; lớp thứ hai đối chiếu B01, NB-1, trạng thái và lượng còn lại để chặn lặp nghiệp vụ dù mã sự kiện khác. Không coi hai chiếc chưa duyệt là hàng bán được chỉ vì cùng SKU.

**3. Mất mạng, cập nhật trễ và chặn mới.**

| Trục kiểm soát C01 | Kết quả mong đợi |
|---|---|
| Vị trí thực tế | Ghi nhận bằng chứng đang ở ô bán, kèm ngoại lệ chưa đủ xác nhận; không giả vờ hàng chưa di chuyển |
| Trạng thái xác nhận | Sự kiện tạm/chờ đối chiếu bàn giao; không coi màn hình thiết bị là kết quả ghi sổ trung tâm |
| Quyền cấp phát | Bị khóa do chặn thu hồi; Q-C/v1 không đủ để giải phóng |
| Trách nhiệm | Kho đang giữ C01 chịu xử lý ngoại lệ, quản lý có quyền chỉ định luồng kiểm soát; chỉ chuyển trách nhiệm sau xác nhận bàn giao của bên nhận |

- **Tiêu chí đồng bộ:** Cho trước C01 có chặn hiện hành và sự kiện cất ngoại tuyến chưa đủ tiền nhiệm; khi đồng bộ; thì không mở cấp phát, không ghi sổ lặp, giữ nhật ký thao tác và tạo ngoại lệ vị trí cho kho xử lý theo chỉ dẫn được duyệt.
- **Tiêu chí dữ liệu đến sau:** Cho trước bản ghi bàn giao nguồn đã đến và vị trí được đối chiếu; khi hệ thống xử lý lại sự kiện chờ; thì kiểm tra chặn hiện hành, tiếp tục khóa C01 và không dùng Q-C/v1 để tự gỡ chặn. Có thể hoàn thiện bằng chứng vị trí mà vẫn giữ không cấp phát vì hai trục khác nhau.

**4. Thiết kế tổng hợp với giao một phần và COD.**

| Đối soát DH-D | Kết quả | Căn cứ |
|---|---:|---|
| Khách đã nhận | 3 chiếc | Bằng chứng LG-D1 |
| Dự kiến hoàn | 4 chiếc | Phần từ chối, chưa phải thực nhận |
| Kho thực nhận | 3 chiếc | 1 bán được + 1 tại sửa + 1 còn ở khu đánh giá |
| Hoàn còn thiếu | 1 chiếc | Dự kiến 4 trừ thực nhận 3 |
| Tại khu chờ hủy | 0 chiếc | Đã quyết định 1 nhưng chưa bàn giao vào đích |
| Có thể cấp phát | 1 chiếc | Chỉ phần đã đủ mọi điều kiện tái bán |
| COD phải thu / đã thu | 300.000 / 300.000 đồng | 3 chiếc khách nhận, không phải 7 chiếc của đơn |
| Đã nộp / chênh chưa nộp | 280.000 / 20.000 đồng | Không tạo khoản phải thu thêm cho 4 chiếc từ chối |

Chưa đóng bước phân luồng cho cả phần thực nhận vì chiếc chờ hủy chưa được đích nhận; phần hoàn thiếu cũng chưa được giải quyết. Kho chịu trách nhiệm hoàn tất bàn giao vào khu kiểm soát; vận hành hoàn phối hợp bên giao và kho đối chiếu 1 chiếc thiếu theo từng lần bàn giao; khu sửa theo dõi công việc và kiểm tra lại; tài chính đối soát 20.000 đồng với người/bên nộp theo bảng kê. Người giữ chiếc chờ hủy vẫn là bên đang giữ thực tế cho đến khi có xác nhận nhận của đích.

- **Tiêu chí chờ hủy:** Cho trước 1 chiếc có quyết định chờ hủy nhưng còn tại khu đánh giá; khi xem tồn và đóng phân luồng; thì hiện đúng vị trí, khóa cấp phát, chưa coi đã bàn giao hoặc đã hủy. Chỉ xác nhận chuyển nội bộ khi khu chờ hủy nhận đúng hàng theo quyết định còn hiệu lực.
- **Tiêu chí nhận thiếu:** Cho trước dự kiến hoàn 4 nhưng thực nhận 3; khi ghi nhận và phân luồng; thì tồn vật lý chỉ tăng 3, mở chênh 1 với tham chiếu kiện và bàn giao, không tự đóng hoặc sinh hàng để cân số.
- **Tiêu chí COD:** Cho trước đã thu 300.000 và đã nộp 280.000 đồng, chính sách không chặn hàng; khi phân luồng kho hoàn tất sau đó; thì vẫn giữ ngoại lệ 20.000 đồng cùng người phụ trách và chứng từ. Không gán khoản lệch thành lỗi chất lượng hoặc đánh dấu đối soát tiền đã xong.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một quyết định “đủ điều kiện tái bán” chưa đủ để mở cấp phát ngay?
2. “Tại khu chờ hủy” và “đã hủy” khác nhau ở bằng chứng và số lượng tồn vật lý như thế nào?
3. Tại sao chỉ dùng mã sự kiện để chống trùng vẫn chưa đủ khi nhân viên quét lại cùng đơn vị hàng?
4. Điều gì xảy ra với yêu cầu giải phóng khi bằng chứng cất hàng hợp lệ đến muộn nhưng đã xuất hiện chặn thu hồi mới?
5. Một chiếc đã sửa xong và một chiếc đã kiểm tra lại đạt khác nhau ở điểm kiểm soát nào?
6. Khi nào kết thúc bước phân luồng vẫn có thể đi cùng ngoại lệ COD hoặc công việc sửa chữa còn mở?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. Quyết định mô tả quyền xử lý chất lượng, chưa chứng minh hàng đã vào vị trí cho phép cấp phát. Phải có phê duyệt giải phóng, xác nhận cất hợp lệ và không còn chặn; lượng hứa bán còn chịu quy tắc giữ chỗ.
2. Khu chờ hủy chỉ chứng minh hàng đã được bàn giao vào nơi giữ có kiểm soát và vẫn còn tồn vật lý. “Đã hủy” cần nghiệp vụ tiếp theo được cho phép, phê duyệt và bằng chứng hoàn thành riêng; không suy ra việc ghi giảm chỉ từ tên khu.
3. Mã sự kiện nhận diện việc gửi lại cùng bản tin, không bảo đảm hai bản tin khác mã là hai thao tác thật. Phải đối chiếu đơn vị hoặc lượng, nhiệm vụ và trạng thái còn mở để không ghi nhận cùng việc hai lần.
4. Không giải phóng theo điều kiện cũ. Bằng chứng đến muộn có thể giúp xác nhận vị trí, nhưng xử lý hiện tại phải kiểm tra chặn còn hiệu lực và giao việc giữ hoặc bàn giao kiểm soát theo quyền hạn.
5. “Sửa xong” là kết quả công việc; “kiểm tra lại đạt” là kết luận sau xử lý. Ngay cả khi đạt, vẫn cần phê duyệt hiện hành và xác nhận vị trí bán được trước khi cấp phát, vì các bằng chứng này phục vụ những quyết định khác nhau.
6. Khi quy trình định nghĩa đóng phân luồng là đã có quyết định và bàn giao đủ phần thuộc phạm vi bước kho, đồng thời chính sách không còn chặn liên quan. Những nghĩa vụ sửa, xử lý tiếp và COD được theo dõi riêng với người phụ trách, không bị nhãn hoàn tất kho che mất.

</details>

## Checklist nghiệm thu / rà soát

- [ ] Mỗi quyết định truy được đến hồ sơ hoàn, dòng hàng/đơn vị theo dõi, lần thực nhận và chủ hàng; không chỉ dựa mã đơn hoặc kiện.
- [ ] Có đối chiếu lượng dự kiến với thực nhận; phần khách đã nhận và phần còn trên đường không bị nhập thành tồn kho.
- [ ] Bảng phân luồng nêu tiêu chí, bằng chứng và người có quyền cho cả tái bán, sửa chữa, chờ hủy và giữ chờ đánh giá.
- [ ] Quyền cấp phát chỉ mở khi đủ quyết định hiện hành, giải phóng, xác nhận vị trí hợp lệ và không còn chặn; kiểm thử không thể lấy hàng chỉ nhờ quét vào ô.
- [ ] Tổng lượng ở các vị trí và đang chuyển khớp phạm vi thực nhận; mỗi đơn vị hoặc phần lượng chỉ thuộc một nhóm vị trí tại thời điểm chốt.
- [ ] Mỗi bàn giao có bên giao, bên nhận, nhận dạng, lượng, nhiệm vụ và xác nhận; chuyển trách nhiệm không chỉ dựa việc bên nguồn bấm hoàn tất.
- [ ] Gửi lại cùng sự kiện và gửi sự kiện khác mã cho cùng nhiệm vụ đã xong đều không làm tăng đích hoặc giảm nguồn lần hai.
- [ ] Ca sai thứ tự, quyết định bị thay thế và mất mạng đều giữ không cấp phát khi chưa đủ điều kiện, lưu cả thời điểm thao tác và tiếp nhận, không mất dấu vị trí thực tế.
- [ ] Ca chặn thu hồi mới phát sinh được kiểm tra lại khi đồng bộ và trước giải phóng; không áp dụng mù quyết định cũ.
- [ ] Hàng sửa xong được tách phần lượng chờ kiểm tra lại; hàng chờ hủy vẫn có tồn vật lý, khóa cấp phát và bằng chứng bàn giao riêng, không tự ghi là đã hủy.
- [ ] Quy tắc COD chỉ rõ căn cứ phải thu, đã thu, đã nộp, chênh lệch, người xử lý và phạm vi chặn nếu có; không dùng chênh tiền thay kết luận chất lượng.
- [ ] Mốc đóng bước phân luồng được kiểm thử cùng các nghĩa vụ còn mở; không tự đóng phần hoàn thiếu, sửa chữa, xử lý tiếp hoặc tài chính chưa có bằng chứng hoàn tất.

## Tài liệu tham khảo

Các liên kết dưới đây dẫn tới trang gốc chính thức; tra theo đúng tên tài liệu nêu trong liên kết. Dùng chuẩn để đối chiếu cách tổ chức nhận dạng, sự kiện và kiểm soát; tiêu chuẩn tái bán, quyền quyết định và quy tắc kế toán cụ thể vẫn phải được doanh nghiệp xác nhận.

1. [GS1 — Global Traceability Standard](https://www.gs1.org/)  
   Tra nguyên tắc nhận dạng đối tượng, ghi nhận dữ liệu truy vết và liên kết qua các lần bàn giao để thiết kế hồ sơ hàng hoàn đến từng đích.
2. [GS1 — EPCIS và Core Business Vocabulary (CBV)](https://www.gs1.org/)  
   Tra mô hình sự kiện về đối tượng, thời gian, địa điểm và bối cảnh nghiệp vụ; dùng phân biệt bước xử lý, tình trạng hàng và vị trí trong nhật ký phân luồng.
3. [ISO — ISO 9001:2015, mục 8.7 về kiểm soát đầu ra không phù hợp](https://www.iso.org/)  
   Tra yêu cầu kiểm soát, quyết định xử lý và hồ sơ đối với đầu ra không phù hợp; dùng rà quyền phê duyệt, giữ cách ly và xác minh sau khắc phục.
4. [IFRS Foundation — IAS 2 Inventories](https://www.ifrs.org/)  
   Tra nguyên tắc giá trị hàng tồn kho và ghi nhận ghi giảm; dùng phân biệt chuyển vị trí vật lý với quyết định kế toán, không suy ra ghi giảm từ nhãn “chờ hủy”.
