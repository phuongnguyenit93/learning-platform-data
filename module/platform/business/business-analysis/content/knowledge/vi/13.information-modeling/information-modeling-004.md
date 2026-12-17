# Xây dựng mô hình dữ liệu khái niệm và logic ở mức cần thiết

Một bảng gom mọi thông tin vào một dòng có thể dễ nhìn lúc đầu, nhưng khó biểu diễn một sự kiện được nhận hai lần hoặc một dữ kiện chỉ biết qua tra cứu. Ngược lại, mô hình quá chi tiết quá sớm có thể khiến nhóm tranh luận tên cột, kiểu lưu và công nghệ khi còn chưa thống nhất “một dòng là một đối tượng gì”.

BA xây mô hình theo câu hỏi cần giải quyết. Mô hình khái niệm giúp thống nhất các đối tượng và quan hệ nghiệp vụ. Mô hình logic làm rõ thuộc tính, định danh, số lượng, nguồn cùng các ràng buộc cần cho hành vi và dữ liệu. Mức chi tiết đủ là mức giúp quyết định, thực hiện và kiểm chứng phần được giao mà không phải tự đoán những điều quan trọng.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Chọn phạm vi cùng câu hỏi sử dụng trước khi tạo thực thể hoặc thuộc tính.
- Phân biệt mô hình khái niệm, logic và thiết kế vật lý.
- Chuyển một câu chuyện nghiệp vụ thành đối tượng, quan hệ, định danh và thuộc tính đúng nghĩa.
- Giữ lịch sử, nguồn và các lần nhận tách khỏi dữ kiện nghiệp vụ khi cần đối soát.
- Kiểm tra mô hình bằng dữ liệu bình thường, trùng, sai thứ tự, thiếu và xung đột.

## 1. Ba mức mô hình phục vụ các quyết định khác nhau

| Mức | Trọng tâm | Câu hỏi điển hình | Chưa cần chốt nếu không có lý do |
|---|---|---|---|
| Khái niệm | Đối tượng nghiệp vụ, ý nghĩa và quan hệ chính. | Vận đơn, sự kiện giao hàng và lần nhận có phải cùng đối tượng không? | Tên cột, kiểu dữ liệu cụ thể, chỉ mục, công nghệ lưu. |
| Logic | Thuộc tính, khóa, bội số, tính bắt buộc, nguồn và quy tắc liên kết. | Mã nào nhận diện sự kiện; lưu thời điểm nào; một sự kiện có mấy lần nhận? | Cấu trúc vật lý, phân vùng, máy chủ hoặc cơ chế triển khai cụ thể. |
| Vật lý | Cách hiện thực hóa trong công nghệ cùng điều kiện vận hành. | Bảng/cột/kiểu, chỉ mục, ràng buộc và cơ chế thực thi cụ thể. | Chỉ quyết định trong trách nhiệm và căn cứ được giao. |

Ranh giới tên gọi có thể khác giữa tổ chức. Một sơ đồ logic có thể dùng ký hiệu bảng; mô hình khái niệm có thể đã thể hiện số lượng chính. Cần nói rõ mức và quyết định nó hỗ trợ, không chỉ đặt tên tài liệu.

Mô hình logic không phải lúc nào cũng buộc quan hệ dữ liệu vào một thiết kế lưu trữ duy nhất. Bài dùng cách trình bày gần mô hình quan hệ để đọc rõ khóa và liên kết. Nhóm kỹ thuật tiếp tục chọn cách thực thi phù hợp yêu cầu, ràng buộc cùng nguồn lực.

## 2. Bắt đầu bằng câu hỏi và giao dịch mẫu

Trước khi vẽ, lập một phạm vi ngắn:

```text
Quy trình, đối tượng và quyết định đang hỗ trợ:
Người/hệ thống cần dùng thông tin:
Những câu hỏi phải trả lời được:
Nguồn quy tắc, định nghĩa và dữ liệu:
Giao dịch/tình huống đại diện cùng ngoại lệ:
Phần ngoài phạm vi, giả định và câu hỏi mở:
Mức mô hình dự kiến, người rà và điều kiện đủ dùng:
```

Ví dụ cho đối soát giao hàng:

- Một vận đơn đã có những sự kiện nào theo từng nguồn?
- Sự kiện nào nhận nhiều lần qua thông báo?
- Thứ tự nhận có khác thứ tự xảy ra không?
- Sự kiện nào có ở nguồn tra cứu nhưng chưa có ở kênh thông báo tại mốc chốt?
- Trạng thái hiển thị dựa vào nguồn/quy tắc nào, sai lệch nào còn cần xác minh?

Câu hỏi giúp chọn đối tượng cần tách. Nếu chỉ lưu trạng thái cuối trên vận đơn, khó trả lời trùng, thiếu và lịch sử. Nếu chỉ lưu mọi bản thông báo, khó phân biệt số lần nhận với số sự kiện nghiệp vụ.

Không cần mô hình toàn bộ bán hàng, thanh toán và kho chỉ vì chúng có thể liên quan giao hàng. Ghi điểm liên kết cùng câu hỏi ngoài phạm vi khi cần; mở rộng có lý do thay vì đưa mọi danh từ vào sơ đồ.

## 3. Xác định đối tượng bằng định danh và vòng đời

Một loại đối tượng có thể đáng tách khi có định danh, thuộc tính, vòng đời hoặc quan hệ riêng mà câu hỏi phân tích cần giữ.

| Câu chuyện | Đối tượng cần xem xét | Lý do |
|---|---|---|
| Một vận đơn có nhiều sự kiện. | Vận đơn và sự kiện. | Sự kiện có mã, nội dung, thời điểm và số lượng riêng. |
| Một sự kiện được gửi lại. | Sự kiện và lần nhận. | Một sự kiện có thể có nhiều bản truyền, thời điểm nhận khác nhau. |
| Tra cứu cho biết sự kiện kênh thông báo chưa có. | Sự kiện và bằng chứng tra cứu. | Biết sự kiện tồn tại không đồng nghĩa từng nhận thông báo cho nó. |
| Hai nguồn cùng mã nhưng khác nội dung. | Bằng chứng/quan sát nguồn cùng dữ kiện đang được xác nhận. | Không được ghi đè một bản rồi mất khả năng đối chiếu. |

Không phải cứ có tên gọi là tạo một thực thể riêng. Một mã danh mục đơn giản có thể là thuộc tính ở mức đang xét; nếu cần quản lý phiên bản, hiệu lực và quan hệ riêng, mức mô hình có thể cần sâu hơn. Giải thích lựa chọn theo nhu cầu thay vì chỉ theo thói quen.

### Định nghĩa trước khi đặt tên trường

Ví dụ:

- **Vận đơn:** đối tượng giao nhận được mã vận đơn nhận diện trong phạm vi đã xác nhận.
- **Sự kiện giao hàng:** hoạt động/trạng thái được nguồn ghi nhận cho vận đơn, nhận diện bằng mã vận đơn và mã sự kiện trong dữ kiện bài.
- **Lần nhận thông báo:** một bản thông báo hệ thống nhận tại một thời điểm, có mã lần nhận riêng.
- **Bằng chứng tra cứu:** một kết quả từ lượt tra cứu được xác định, chứa thông tin nguồn về một sự kiện.

Các định nghĩa làm rõ `mã lần nhận` không thay `mã sự kiện`. Hai bên cùng dùng từ “sự kiện” cho dòng nhận và hoạt động nghiệp vụ cần được làm rõ trước khi tạo khóa.

## 4. Xây mô hình khái niệm cho giao hàng

Dữ kiện mô-đun yêu cầu đối soát theo **mã vận đơn và mã sự kiện** khi sự kiện đến sai thứ tự, gửi trùng hoặc thất lạc. Mô hình sau là một phương án minh họa để đáp ứng các câu hỏi đã nêu, chưa ấn định công nghệ.

```mermaid
flowchart LR
    V[Vận đơn] -->|Có các sự kiện| E[Sự kiện giao hàng]
    E -->|Có thể được nhận nhiều lần| N[Lần nhận thông báo]
    E -->|Có thể được xác nhận qua tra cứu| T[Bằng chứng tra cứu]
```

Quan hệ có ý nghĩa:

- Mỗi sự kiện thuộc một vận đơn trong phạm vi bài.
- Một sự kiện có thể chưa có lần nhận thông báo, dù đã biết qua nguồn tra cứu.
- Một sự kiện có thể có nhiều lần nhận, không trở thành nhiều hoạt động nghiệp vụ.
- Một sự kiện có thể có nhiều bằng chứng tra cứu theo thời điểm hoặc lượt kiểm tra.
- Một lần nhận/bằng chứng liên kết với đúng sự kiện sau khi định danh đã được kiểm tra.

Đây chưa là mọi quan hệ cần cho một hệ thống thật. Nếu mã vận đơn có thể trùng giữa đối tác hoặc thay theo thời gian, cần phạm vi đối tác/định danh bổ sung được xác nhận. Không tự giả định hai mã văn bản giống nhau luôn là một đối tượng ngoài phạm vi dữ liệu đã nêu.

### Kiểm tra bằng phản ví dụ

Hỏi liệu mô hình có biểu diễn được sự kiện có nguồn tra cứu nhưng không có thông báo không. Nếu quan hệ bắt mọi sự kiện có ít nhất một lần nhận thông báo, câu trả lời là không; nó đã biến điều cần phát hiện thành điều không thể có trong mô hình.

Hỏi liệu một sự kiện có hai lần nhận không. Nếu chỉ có một cột `nhan_luc` bị ghi đè trên sự kiện, có thể mất lịch sử. Cần biết câu hỏi có cần giữ mọi lần nhận hay chỉ một tổng hợp, rồi mô hình hóa nguồn tương ứng.

## 5. Chuyển sang mô hình logic

### 5.1. Định danh và thuộc tính tối thiểu

Bộ sau là thiết kế logic minh họa. Nó tách ý nghĩa nguồn để không biến một kết quả tra cứu thành thông báo đã nhận.

| Đối tượng | Định danh/liên kết | Thuộc tính cần cho phạm vi đối soát |
|---|---|---|
| VAN_DON | `ma_van_don` là khóa trong phạm vi mô hình đã xác nhận. | Thông tin nghiệp vụ tối thiểu cần nhận diện; không tự thêm dữ liệu khách hàng ngoài mục đích. |
| SU_KIEN | Cặp `(ma_van_don, ma_su_kien)` nhận diện sự kiện; `ma_van_don` liên kết vận đơn. | Nội dung, thời điểm xảy ra đang được nguồn/quy tắc xác nhận; trạng thái xác minh nếu cần. |
| LAN_NHAN | `ma_lan_nhan` riêng; cặp mã liên kết sự kiện. | Thời điểm nhận, nội dung/thời điểm do bản nhận cung cấp hoặc tham chiếu nguồn đủ để đối chiếu, phiên bản giao tiếp nếu liên quan. |
| BANG_CHUNG_TRA_CUU | Trong ví dụ, cặp mã sự kiện cùng `ma_luot_tra_cuu` nhận diện một dòng kết quả. | Thời điểm tra cứu/nguồn, nội dung/thời điểm nguồn trả; phạm vi/độ đầy đủ của nguồn cần liên kết. |

Khóa của `BANG_CHUNG_TRA_CUU` trong phương án đơn giản là `(ma_luot_tra_cuu, ma_van_don, ma_su_kien)`, với giả định mỗi lượt có tối đa một dòng cho mỗi sự kiện. Nếu đối tác trả nhiều phiên bản của cùng sự kiện trong một lượt, phải làm rõ và đổi mô hình phù hợp, không tự bỏ dòng xung đột.

Nếu cần quản lý lượt tra cứu như đối tượng có người thực hiện, kết quả chung, lỗi hoặc nhiều vận đơn, có thể tách `LUOT_TRA_CUU` thành thực thể. Bài không bắt thêm thực thể đó khi câu hỏi hiện tại có thể được đáp ứng bằng liên kết thông tin nguồn đủ rõ. Mức dừng phụ thuộc quyết định, không phải số bảng tối đa cố định.

### 5.2. Quan hệ và số lượng

```text
VAN_DON 1 — 0..n SU_KIEN
  Mỗi sự kiện thuộc đúng một vận đơn theo khóa trong phạm vi.

SU_KIEN 1 — 0..n LAN_NHAN
  Một sự kiện có thể chưa có hoặc có nhiều lần nhận thông báo.

SU_KIEN 1 — 0..n BANG_CHUNG_TRA_CUU
  Một sự kiện có thể chưa tra cứu hoặc có nhiều bằng chứng từ các lượt.
```

Không phải mọi số tối thiểu đều được bảo đảm chỉ bằng một FK. FK từ con đến cha giữ tham chiếu theo ràng buộc; điều kiện cha cần có con, nếu có, có thể cần quy tắc/kiểm tra khác. Cũng cần phân biệt đường nối logic với ràng buộc thực tế đã được triển khai.

### 5.3. Không ép bản nhận lỗi vào dữ liệu đã chuẩn hóa

Mô hình trên nói về các bản đã định danh được sự kiện. Một thông điệp thiếu mã, sai cấu trúc hoặc từ nguồn chưa được phép có thể chưa liên kết được đúng sự kiện. Cần nhu cầu lưu dấu/tiếp nhận lỗi trong phạm vi phù hợp, không bịa một mã vận đơn hoặc sự kiện để thỏa khóa ngoại.

Có thể cần đối tượng bản nhận thô hoặc hồ sơ lỗi riêng tùy nhu cầu và quyền dữ liệu. Chưa chọn kiến trúc ở đây; điều phải giữ là không mất bằng chứng cần thiết, không làm dữ liệu chưa xác minh trông như sự kiện hợp lệ và không ghi thông tin nhạy cảm ngoài mục đích.

### 5.4. Nguồn và giá trị xác nhận không được trộn

Nếu N1 và N2 cùng sự kiện nhưng khác nội dung, cần giữ các bản có nguồn, phát hiện xung đột và tìm quy tắc/người xác nhận. Không tự cho bản đến sau ghi đè sự kiện chuẩn. Mô hình phải cho phép giải thích nguồn của kết quả cuối, không chỉ giữ một giá trị không rõ vì sao.

Thời điểm xảy ra và nhận phải tách; một nguồn thời gian không thay thế nguồn kia. Trạng thái cuối của vận đơn có thể là dữ liệu dẫn xuất theo quy tắc cùng sự kiện đã được xác nhận; không mặc định `MAX(thoi_diem_nhan)` là chân lý nghiệp vụ cho mọi trường hợp.

## 6. Kiểm tra mô hình bằng dữ liệu giả lập

### 6.1. Dữ kiện

Nguồn tra cứu Q01 tại 12:06 ngày D1 xác nhận các sự kiện dưới đây. Mọi mốc cùng múi giờ, các cặp mã duy nhất trong phạm vi mô hình. Mã E03 được phép xuất hiện ở hai vận đơn khác nhau.

| Vận đơn | Mã sự kiện | Nội dung | Xảy ra ngày D1 |
|---|---|---|---|
| W01 | E01 | Đã nhận hàng. | 10:00 |
| W01 | E02 | Đang vận chuyển. | 11:00 |
| W01 | E03 | Đã giao. | 12:00 |
| W02 | E03 | Đã giao. | 11:30 |

Nhật ký nhận thông báo đến 12:05:

| Mã lần nhận | Vận đơn | Mã sự kiện | Nhận ngày D1 |
|---|---|---|---|
| N01 | W01 | E03 | 12:01 |
| N02 | W01 | E02 | 12:02 |
| N03 | W01 | E03 | 12:03 |
| N04 | W02 | E03 | 12:04 |

N01/N03 có cùng nội dung nghiệp vụ. Chủ nghiệp vụ xác nhận E03 là trạng thái cuối của từng vận đơn trong bộ dữ kiện, không có sự kiện đảo/hoàn trả khác. Đây là căn cứ của ví dụ, không phải quy tắc chung mọi hệ thống phải lấy thời gian lớn nhất.

### 6.2. Mô hình phải biểu diễn được gì?

Sau đối soát Q01:

- Có hai vận đơn, bốn sự kiện nghiệp vụ khác nhau và bốn lần nhận thông báo.
- Có bốn dòng bằng chứng tra cứu của Q01, không phải bốn lần nhận thông báo mới.
- W01/E03 có hai lần nhận; W02/E03 là một sự kiện khác vì khác vận đơn.
- W01/E01 có bằng chứng tra cứu nhưng không có thông báo ở nhật ký đến 12:05.
- W01/E02 xảy ra trước E03 nhưng nhận sau; không dùng thứ tự nhận để lùi trạng thái.

Trước Q01, chỉ có ba cặp mã sự kiện khác nhau qua thông báo: W01/E03, W01/E02, W02/E03. Sau Q01 mới có thêm kiến thức về W01/E01 từ nguồn tra cứu. Giữ thời điểm và nguồn để không trình bày như A đã biết mọi sự kiện từ đầu.

Bốn dòng bằng chứng chứa E03 ở cả W01, W02; nếu dùng mỗi `ma_su_kien` làm khóa toàn cục, mô hình có thể gộp nhầm. Nếu dùng `ma_lan_nhan` làm định danh sự kiện, mô hình lại nhân đôi W01/E03. Hai lỗi ngược nhau đều bắt nguồn từ nhầm đối tượng.

## 7. Dùng mô hình để tìm quy tắc còn thiếu

| Quan sát khi thử dữ liệu | Câu hỏi cần làm rõ |
|---|---|
| Hai nguồn cùng cặp mã khác nội dung. | Đây là sửa hợp lệ, lỗi hay xung đột; nguồn nào có quyền xác nhận? |
| Sự kiện chỉ biết qua tra cứu. | Có được cập nhật trạng thái ngay không, hay cần kiểm tra; giữ nguồn thế nào? |
| Không có vận đơn tương ứng cho thông báo. | Có được tạo đối tượng mới, cần tra cứu hay ghi sai lệch theo quyền nào? |
| Mã được tái sử dụng hoặc có nhiều đối tác. | Phạm vi duy nhất cần thêm thành phần nào có căn cứ? |
| Bản sự kiện đến muộn. | Trạng thái được quyết định theo quy tắc nào; có sự kiện đảo/điều chỉnh không? |
| Dữ liệu bị xóa hoặc nguồn không sẵn. | Thời hạn/điều kiện lưu, trách nhiệm, khả năng đối soát và giới hạn nào áp dụng? |

ERD không tự trả lời mọi câu hỏi. Ghi nguồn, người có quyền/hiểu biết, tác động và mốc cần biết. Không chọn thiết kế tiện nhất để thay một quyết định nghiệp vụ chưa có.

Quy tắc đầu vào, tổng hợp và quyền cần liên kết với thực thể/thuộc tính liên quan. Ví dụ, cùng cặp mã duy nhất hỗ trợ nhận diện trùng nhưng chưa chứng minh thông báo thật, trạng thái đúng hoặc người gọi có quyền. Cần cả nguồn và hành vi thực thi.

## 8. Kiểm tra mức chi tiết bằng các bối cảnh khác

### Đơn hàng và hoàn tiền

Bối cảnh độc lập của mô-đun: đơn 900.000 đồng có hai yêu cầu hoàn 300.000 đồng và 200.000 đồng, yêu cầu thứ hai gửi trùng. Nếu cả hai yêu cầu độc lập thành công một lần và bản gửi lại không tạo khoản mới, tổng đúng 500.000 đồng, phần giá trị chưa hoàn 400.000 đồng.

Mô hình khái niệm cần phân biệt đơn, yêu cầu, lần gửi và khoản hoàn khi câu hỏi cần chống trùng/đối soát. Mô hình logic cần khóa, phạm vi, trạng thái nguồn cùng liên kết đủ để biết bản gửi lại vẫn là một yêu cầu. Không khử trùng theo số tiền; không gộp nhầm đơn/khách vì tên hoặc tiền giống nhau.

Giới hạn tổng hoàn, gửi đồng thời, cùng mã khác nội dung và kết quả chưa rõ cần quy tắc cùng cơ chế thực thi; chỉ có PK/FK không tự bảo vệ mọi khoản tiền bên ngoài kho dữ liệu. Chưa cần chọn công nghệ để làm rõ những điều đó.

### Phiếu và lịch sử phân công

Dữ kiện giả lập, tiền tính bằng đồng Việt Nam:

1. Trong luồng nghiệp vụ, trước tiên tiền phải là **số nguyên dương**.
2. Tiền hợp lệ nhưng thiếu chứng từ: trả bổ sung **trước khi chọn cấp duyệt**.
3. Hợp lệ, đủ chứng từ, **dưới 20.000.000 đồng**: trưởng bộ phận duyệt.
4. Hợp lệ, đủ chứng từ, **từ 20.000.000 đồng**: giám đốc duyệt.
5. Đo thời gian chờ và tỷ lệ sai cấp.

Không làm tròn phần lẻ hoặc đổi 0. Phiếu 25 triệu thiếu chứng từ chưa được chọn giám đốc; đúng 20 triệu đủ chứng từ thuộc giám đốc. Không áp ngưỡng này thành chính sách của giao hàng hoặc hoàn tiền.

Nếu câu hỏi là đối chiếu sai cấp lần đầu sau khi sửa phân công, chỉ lưu cấp hiện tại có thể không đủ. Cần mô hình/nguồn cho lịch sử cùng dữ liệu đầu vào tại thời điểm liên quan; chưa nhất thiết mọi thay đổi đều phải tạo một bản sao toàn bộ phiếu.

```text
Chờ tại cấp duyệt = Bắt đầu xem xét − Được giao vào hàng đợi duyệt

Tỷ lệ sai cấp (%) =
  số phiếu đủ điều kiện được phân lần đầu sai cấp
  / tổng phiếu đủ điều kiện đã được phân cấp lần đầu × 100
```

Đủ điều kiện là tiền nguyên dương và đủ chứng từ; mỗi phiếu tính lần phân đầu, sửa lại không xóa sai. Mẫu số bằng 0 thì chưa xác định tỷ lệ; phiếu chưa đủ điều kiện lọt vào hàng duyệt báo riêng. Phiếu còn chờ cần số lượng/tuổi ở mốc chốt, không gán chờ 0; đã bắt đầu nhưng thiếu mốc là vấn đề dữ liệu khác.

Mốc quyết định gồm cả xử lý, không thay bắt đầu xem xét. Chuẩn bị/bổ sung ngoài hàng đợi cần nguồn riêng nếu đo toàn hành trình. Mô hình có thể cần thêm thực thể lịch sử hoặc sự kiện theo nhu cầu; mức dừng là đủ đáp ứng phép đo và quyền, không phải chỉ có một ô thời gian trên phiếu.

## 9. Khi nào mô hình đã đủ dùng?

Có thể dùng các điều kiện rà soát:

- Các bên giải thích cùng nghĩa về đối tượng, thuộc tính và quan hệ quan trọng.
- Khóa/phạm vi duy nhất có nguồn hoặc câu hỏi đang được quản lý; không ghép theo tên/tiền tùy ý.
- Dữ liệu mẫu bình thường và ngoại lệ biểu diễn được mà không bịa giá trị hoặc ghi đè mất nguồn.
- Những câu hỏi sử dụng trong phạm vi có đường lấy thông tin hoặc khoảng trống rõ.
- Quy tắc, quyền và phép đo chưa thể hiện trên sơ đồ được liên kết đến nơi có căn cứ.
- Bản, trạng thái, người phụ trách, giả định và câu hỏi mở được nhận diện.

Chưa cần mọi kiểu vật lý, chỉ mục hoặc chi tiết hiệu năng nếu quyết định hiện tại chưa cần. Ngược lại, nếu đang chuẩn bị thực hiện một luồng tiền/đối soát, không thể dừng ở các hộp không có định danh và nguồn chỉ vì gọi đó là mô hình khái niệm.

Có thể tăng mức chi tiết theo rủi ro và phần việc sắp làm. Giữ lịch sử cùng quyết định khi thay mô hình, xem lại dữ liệu, yêu cầu, giao tiếp và báo cáo bị ảnh hưởng. Không chỉ đổi sơ đồ rồi để các đặc tả khác giữ ý nghĩa cũ.

## 10. Bài thực hành: một bảng có trả lời được các câu hỏi không?

### Đề bài

Dùng nguyên dữ kiện W01/W02, Q01 và N01–N04 mục 6. Một nhóm đề xuất một bảng:

```text
GIAO_HANG(
  ma_su_kien,
  ma_van_don,
  trang_thai,
  thoi_diem_cap_nhat
)
Khóa chính: ma_su_kien.
Mỗi lần nhận ghi đè dòng cùng mã; thoi_diem_cap_nhat là lúc nhận mới nhất.
Khi tra cứu thấy sự kiện thiếu, thêm một dòng nhận giả để đầy đủ lịch sử.
```

Nhóm gọi bảng này là “mô hình logic hoàn chỉnh, không cần hỏi thêm”. Không có căn cứ cho gộp E03 của hai vận đơn, ghi đè nguồn hoặc tạo thông báo giả.

Thực hiện:

1. Lập mô hình khái niệm đủ trả lời các câu hỏi mục 2; giải thích thực thể và quan hệ cần tách.
2. Đề xuất mô hình logic với khóa, liên kết, số lượng và thuộc tính tối thiểu; ghi giả định thay vì chốt vật lý.
3. Phân bố dữ liệu mẫu vào từng đối tượng; tính số vận đơn, sự kiện, lần nhận và bằng chứng tra cứu sau Q01.
4. Chỉ ra bản trùng, sai thứ tự và thông báo thiếu; phân biệt kiến thức trước/sau tra cứu.
5. Giải thích từng vấn đề của bảng nháp và cách sửa, không tự xóa/ghép dữ liệu thật trong lúc phân tích.
6. Nêu ít nhất bốn câu hỏi mở cần cho xung đột nội dung, nhiều đối tác, quyền/lưu giữ hoặc nguồn trạng thái.
7. Viết tiêu chí đủ dùng cho mô hình hiện tại cùng một điều chưa cần thiết kế ngay.

Hãy tự xây mô hình trước khi đọc phần đối chiếu.

### Tự đối chiếu

**1. Tách đối tượng theo câu hỏi**

Cần vận đơn, sự kiện, lần nhận và bằng chứng tra cứu hoặc một mô hình tương đương giữ được ý nghĩa nguồn. Một sự kiện thuộc một vận đơn; có thể nhiều lần nhận hoặc chưa có thông báo, đồng thời có bằng chứng từ tra cứu. Không dùng một dòng cuối cùng để thay mọi lớp.

Bộ khóa/thuộc tính ở mục 5 là một phương án. Có thể mô hình mọi quan sát nguồn trong một đối tượng chung nếu vẫn phân biệt loại kênh, lượt, nội dung, thời điểm và sự kiện đã được xác nhận; không bắt buộc đúng số bảng. Quan hệ cùng ràng buộc phải giải thích được dữ liệu mẫu và câu hỏi.

**2. Phân bố và số lượng**

Có hai đối tượng VAN_DON: W01, W02. Có bốn SU_KIEN theo cặp mã: W01/E01, W01/E02, W01/E03, W02/E03. Có bốn LAN_NHAN N01–N04; N01/N03 cùng liên kết W01/E03. Có bốn dòng BANG_CHUNG_TRA_CUU của Q01, mỗi dòng liên kết cặp mã tương ứng.

Không biến bốn dòng tra cứu thành bốn thông báo mới. Nếu mô hình thêm LUOT_TRA_CUU, có một lượt Q01 cùng bốn dòng kết quả, không thay số sự kiện hoặc lần nhận nêu trên.

**3. Đối soát và thời điểm biết thông tin**

N01/N03 là hai bản nhận của cùng W01/E03; W02/E03 không trùng W01/E03. W01/E02 xảy ra trước E03 nhưng nhận sau. W01/E01 có trong nguồn Q01, thiếu ở kênh thông báo đến 12:05.

Trước Q01 có ba cặp sự kiện đã biết qua thông báo, sau tra cứu có bốn cặp trong phạm vi được xác nhận. Giữ nguồn/thời điểm, không tạo N05 giả cho E01. Dữ kiện không giải thích nguyên nhân thiếu; không kết luận đối tác chưa thực hiện E01 hoặc mạng đã mất gói nếu chưa có bằng chứng.

**4. Vấn đề của bản nháp**

Khóa chỉ `ma_su_kien` gộp E03 của hai vận đơn. Ghi đè mỗi lần nhận làm mất N01/N03 cùng nguồn, không còn đối chiếu trùng hoặc biết bản đến lúc nào. Một `thoi_diem_cap_nhat` dùng nhận mới nhất làm mất thời điểm xảy ra và dễ bị dùng sai cho trạng thái. Tạo dòng nhận giả làm sai lịch sử nguồn.

Cần tách hoặc biểu diễn đủ đối tượng, cặp mã, các mốc và bằng chứng; xác định trạng thái từ nguồn/quy tắc đúng. Không tự gọi bảng mới hoàn chỉnh khi phạm vi mã, xung đột, quyền và lưu giữ còn chưa được xác nhận.

**5. Câu hỏi mở cùng mức dừng**

Cần hỏi khi cùng cặp mã khác nội dung có phải sửa hợp lệ hay lỗi, ai xác nhận; mã vận đơn/sự kiện có duy nhất giữa nhiều đối tác không; nguồn nào quyết định trạng thái và xử lý dữ liệu cũ/đảo; ai được xem dữ liệu nhận/tra cứu, loại thông tin nào cần giữ và trong thời hạn có căn cứ nào; khi tra cứu thất bại hoặc kết quả chưa đủ thì ai xử lý tiếp.

Mô hình hiện tại đủ dùng khi giải thích được bốn đối tượng, định danh, nguồn và các ca mẫu, trả lời trùng/thiếu/sai thứ tự trong phạm vi, có câu hỏi còn mở cùng người theo dõi. Chưa cần chọn chỉ mục, phân vùng hoặc sản phẩm cơ sở dữ liệu nếu quyết định đó chưa thuộc công việc; nếu chuẩn bị triển khai, nhóm có trách nhiệm sẽ tiếp tục từ nhu cầu đã rõ.

Mô hình dữ liệu tốt không phải sơ đồ nhiều hộp nhất hoặc ít bảng nhất. Nó giúp giữ đúng ý nghĩa đối tượng, liên kết và bằng chứng ở mức cần cho quyết định, đồng thời chỉ ra phần còn phải phân tích trước khi dữ liệu được sử dụng để hành động.