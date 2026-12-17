# Viết yêu cầu về dữ liệu, quyền truy cập, mức dịch vụ và khả năng chuyển nhà cung cấp

Một CRM có thể trình diễn chức năng tìm kiếm tốt nhưng vẫn không phù hợp để mua: nhân viên xuất được dữ liệu ngoài chi nhánh, người đề nghị tự duyệt gộp khách hàng, hoặc khi kết thúc hợp đồng chỉ lấy lại được danh sách khách mà mất tương tác và lịch sử xử lý. Vì vậy, BA không chỉ ghi “có phân quyền” hay “hỗ trợ xuất Excel”. BA phải biến nhu cầu thành yêu cầu có phạm vi, điều kiện, kết quả và bằng chứng nghiệm thu.

Bài này thuộc nội dung **lựa chọn nhà cung cấp** trong Business Analysis. Trọng tâm là xây dựng các điều kiện có thể đưa vào hồ sơ mời đề xuất và kiểm chứng khi demo, nghiệm thu, vận hành hoặc chuyển nhà cung cấp. Đây không phải bài chấm điểm Fit-Gap hay bài tính chi phí.

## 1. Kết quả cần đạt và ranh giới trách nhiệm

Sau bài học, bạn có thể:

- Viết yêu cầu bảo toàn dữ liệu khi nhập, gộp và xuất khỏi CRM.
- Đặc tả quyền bằng chủ thể, phạm vi dữ liệu và hành động, thay vì chỉ liệt kê tên vai trò.
- Diễn đạt một cam kết dịch vụ bằng mốc bắt đầu, mốc kết thúc, lịch tính và cách đo.
- Yêu cầu bàn giao đủ dữ liệu và tài liệu để bên nhận có thể kiểm tra, không lệ thuộc vào lời hứa “hỗ trợ chuyển đổi”.
- Liên kết yêu cầu với kịch bản demo, bằng chứng và quyết định đủ điều kiện.

Trong tình huống giả lập của một doanh nghiệp tư nhân:

| Bên liên quan | Trách nhiệm trong bài |
|---|---|
| BA | Làm rõ nhu cầu, viết yêu cầu và tiêu chí nghiệm thu, theo dõi bằng chứng và điểm chưa chứng minh. |
| Chủ dữ liệu/người được giao xác nhận | Xác nhận dữ liệu đúng, đủ, dùng được sau xuất và nhập thử. |
| Quản lý nghiệp vụ/người có thẩm quyền | Chốt phạm vi quyền, quy tắc gộp và các ngoại lệ nghiệp vụ. |
| Bộ phận mua hàng | Quản lý chào giá, điều khoản chi phí, đàm phán và hợp đồng. |
| Hội đồng | Chốt lựa chọn theo điều kiện và tiêu chí đã công bố. |
| Nhà cung cấp | Trả lời rõ mức đáp ứng, phụ thuộc, phiên bản, chi phí và cung cấp bằng chứng. |

BA không tự cam kết thay nhà cung cấp, tự đặt nghĩa vụ pháp lý hay tự quyết định mua. Nếu điều khoản giữ dữ liệu, quyền sử dụng, bảo mật hoặc xử lý tranh chấp cần đánh giá chuyên môn, BA ghi nhận yêu cầu nghiệp vụ rồi chuyển bộ phận có trách nhiệm rà soát.

## 2. Tình huống xuyên suốt: CRM cho hai chi nhánh

Đợt mua sắm này độc lập với bài Fit-Gap ở chương 25. Có ba nhà cung cấp, cùng phạm vi dự kiến **100 người dùng, 50.000 hồ sơ** ở hai chi nhánh Bắc và Nam. Các con số dưới đây là tập dữ liệu nhỏ dùng để kiểm chứng, không thay cho thử nghiệm quy mô 50.000 hồ sơ.

| Mã hồ sơ | Chi nhánh | Mã thành viên | Số tương tác | Dấu hiệu cần lưu ý |
|---|---|---|---:|---|
| B01 | Bắc | TV20 | 3 | Dùng chung số liên hệ với N02. |
| B03 | Bắc | TV20 | 4 | Được đề xuất gộp với B01. |
| N02 | Nam | TV21 | 2 | Không được coi là cùng khách với B01 chỉ vì chung số liên hệ. |

Ban đầu có **3 hồ sơ và 9 tương tác**. Nhân viên Bắc chỉ xem và xuất hai hồ sơ Bắc. Quản lý vùng xem được cả ba hồ sơ trước gộp.

Ba kịch bản bắt buộc:

- **M1:** Nhân viên Bắc tìm kiếm và xuất hồ sơ; quản lý vùng lặp lại trước gộp.
- **M2:** Đề xuất gộp B01 với B03, thử tự duyệt và thử gộp nhầm N02. Người duyệt phải là người khác có thẩm quyền. Sau gộp đúng còn hai khách, vẫn đủ chín tương tác; ghi nhật ký cả lần bị từ chối.
- **M3:** Xuất dữ liệu khi kết thúc hợp đồng rồi nhập vào môi trường kiểm tra. Bằng chứng phải cho thấy đủ khóa cũ, tương tác, lịch sử gộp và phê duyệt.

**Đạt cả M1–M3 mới được xếp hạng.** Một bên chỉ trình slide mô tả M2 chưa chứng minh đạt M2. Điều này khác với khẳng định sản phẩm chắc chắn không làm được: trạng thái đúng là “chưa chứng minh, cần chạy lại”.

## 3. Công thức viết một yêu cầu kiểm chứng được

Một yêu cầu tốt trả lời được sáu câu:

> Ai thực hiện? Trên dữ liệu nào? Khi nào? Hệ thống phải làm gì? Không được làm gì? Dùng bằng chứng nào để kết luận?

Mẫu hồ sơ yêu cầu:

| Trường | Nội dung cần ghi |
|---|---|
| Mã và mục đích | Mã ổn định, rủi ro nghiệp vụ cần kiểm soát. |
| Phạm vi/điều kiện | Vai trò, chi nhánh, dữ liệu đầu, trạng thái và phiên bản áp dụng. |
| Hành vi/kết quả | Kết quả quan sát được, bao gồm trường hợp từ chối. |
| Tiêu chí chấp nhận | Điều kiện đủ để kết luận đạt, không chỉ mô tả thao tác. |
| Cách kiểm chứng | Ca demo, đối chiếu dữ liệu, nhật ký hoặc nhập thử. |
| Người xác nhận | Chủ dữ liệu, quản lý nghiệp vụ hoặc người phụ trách dịch vụ. |
| Phụ thuộc và điểm chưa chốt | Cấu hình, tích hợp, lịch làm việc, chi phí hoặc quyết định còn thiếu. |

So sánh cách viết:

| Viết mơ hồ | Viết có thể kiểm chứng |
|---|---|
| CRM phải có phân quyền tốt. | Với tập dữ liệu M1 trước gộp, nhân viên Bắc tìm kiếm và xuất chỉ B01, B03; không nhận N02. Quản lý vùng nhận đủ B01, B03, N02. |
| Không được mất dữ liệu khi gộp. | Sau gộp B01–B03 được người khác có thẩm quyền duyệt, còn hai khách hoạt động và đủ chín tương tác; truy ngược được B01, B03, N02 và quyết định gộp. |
| Phải dễ chuyển nhà cung cấp. | Gói bàn giao được nhập thử vào môi trường kiểm tra, đối chiếu đủ khóa cũ, tương tác, lịch sử gộp và phê duyệt; kèm mô tả trường và liên kết dữ liệu. |
| Hỗ trợ xuất dữ liệu nhanh. | Với cam kết giả lập M3, bàn giao gói dữ liệu đầy đủ trong hai ngày làm việc kể từ lúc xác nhận yêu cầu xuất; lưu thời điểm xác nhận, bàn giao và kết quả nhập thử. |

Không nên gộp nhiều nghĩa vào một từ “đạt”. Ví dụ, tệp đã tải xuống không đồng nghĩa dữ liệu đã được nhập thử thành công.

## 4. Nhóm yêu cầu về dữ liệu: bảo toàn cả ý nghĩa và dấu vết

### 4.1. Liệt kê đối tượng và quan hệ phải giữ

Yêu cầu xuất “toàn bộ dữ liệu” dễ được hiểu khác nhau. Cần chỉ rõ tối thiểu:

| Đối tượng | Dữ liệu cần bảo toàn trong bài | Cách đối chiếu |
|---|---|---|
| Hồ sơ khách | Mã hồ sơ cũ, chi nhánh, mã thành viên, trường liên hệ phục vụ kịch bản. | Truy vết đủ B01, B03, N02; phân biệt hồ sơ cũ với khách đang hoạt động. |
| Tương tác | Mã tương tác, liên kết tới khách, nội dung và thời điểm theo phạm vi đã thống nhất. | Đủ chín tương tác; không thêm bản sao hoặc để liên kết mồ côi. |
| Lịch sử gộp | Hồ sơ nguồn, hồ sơ đích/kết quả, thời điểm, người đề nghị, kết quả xử lý. | Từ khách sau gộp truy được hai hồ sơ Bắc đã tham gia. |
| Phê duyệt | Người duyệt, quyết định, thời điểm, liên kết với đề nghị gộp. | Chứng minh người duyệt khác người đề nghị và có thẩm quyền. |
| Nhật ký từ chối | Ai thử thao tác gì, trên đối tượng nào, lúc nào, bị từ chối vì điều kiện nào. | Tìm được lần tự duyệt bị chặn và lần gộp sai theo kịch bản. |

Nếu hệ thống đích sinh mã mới, yêu cầu có bảng ánh xạ **mã cũ → mã mới**, không yêu cầu giữ nguyên mã vật lý bằng mọi giá. Điều không được mất là khả năng truy vết và các quan hệ dữ liệu.

Đừng chỉ so tổng số dòng. Hai gói có cùng chín tương tác vẫn có thể khác nhau vì một tương tác bị mất và một tương tác khác bị nhân đôi. Cần so tập mã, số lượng, liên kết và các trường nghiệp vụ quan trọng.

### 4.2. Phân biệt phát hiện trùng với quyết định gộp

Trong RFI, hỏi nhà cung cấp dùng trường nào để phát hiện trùng, có giới hạn gì, cần cấu hình gì và xử lý người dùng chung thông tin liên hệ như thế nào.

Trong RFP, yêu cầu chạy trực tiếp:

1. Nhận diện B01 và B03 là cặp được đề xuất gộp theo dữ liệu tình huống.
2. Không tự động kết luận N02 là cùng khách chỉ vì số liên hệ chung.
3. Chặn người đề nghị tự duyệt.
4. Chỉ thực hiện gộp đúng sau quyết định của người khác có thẩm quyền.
5. Giữ toàn bộ tương tác, khóa cũ và dấu vết quyết định.

Mã thành viên giống nhau ở B01 và B03 là dữ kiện của kịch bản này, không tự động trở thành quy tắc định danh cho mọi doanh nghiệp. BA phải làm rõ quy tắc nhận diện thực tế với chủ dữ liệu trước khi áp dụng vào vận hành.

### 4.3. Mẫu yêu cầu dữ liệu

> **DAT-01 — Bảo toàn dữ liệu khi gộp.** Với dữ liệu M2, sau khi đề nghị gộp B01 với B03 được một người khác có thẩm quyền phê duyệt, hệ thống phải thể hiện hai khách đang hoạt động và đủ chín tương tác trong toàn bộ tập kiểm tra. Bảy tương tác của B01, B03 liên kết được tới khách sau gộp; hai tương tác của N02 vẫn thuộc N02. Truy ngược được các mã cũ, người đề nghị, người duyệt, thời điểm và kết quả. Các lần bị từ chối không được làm thay đổi tập khách hoặc tương tác.

Yêu cầu này kiểm tra tính đúng nghiệp vụ. Chọn bảng dữ liệu, tên cột hoặc thuật toán gộp là vấn đề thiết kế, trừ khi có ràng buộc tích hợp đã được thống nhất.

## 5. Nhóm yêu cầu về quyền truy cập: kiểm soát cả xem và xuất

### 5.1. Viết quyền bằng ma trận

Không suy rằng quyền xem đương nhiên bao gồm quyền xuất hoặc quyền gộp. Với bài này, có thể đặc tả ma trận tối thiểu sau:

| Vai trò/ngữ cảnh | Tìm kiếm, xem | Xuất hồ sơ | Đề nghị gộp | Duyệt gộp |
|---|---|---|---|---|
| Nhân viên Bắc trong M1 | Chỉ B01, B03 trước gộp. | Chỉ B01, B03. | Chỉ cấp nếu được nghiệp vụ cho phép. | Không có quyền tự duyệt đề nghị của mình. |
| Quản lý vùng trong M1 | Đủ B01, B03, N02 trước gộp. | Đủ ba hồ sơ trong ca xuất M1. | Cần cấp quyền rõ ràng, không suy từ quyền xem. | Cần có thẩm quyền và khác người đề nghị. |
| Người đề nghị trong M2 | Theo phạm vi được cấp. | Theo quyền được cấp. | Tạo đề nghị B01–B03. | Bị từ chối khi tự duyệt chính đề nghị đó. |
| Người duyệt trong M2 | Đủ dữ liệu để xem xét theo phạm vi được cấp. | Không tự suy ra quyền xuất hàng loạt. | Không dùng việc tạo đề nghị để bỏ qua kiểm soát. | Được duyệt nếu có thẩm quyền và khác người đề nghị. |

Tên vai trò có thể khác giữa sản phẩm. Nhà cung cấp phải ánh xạ vai trò sản phẩm tới hành vi yêu cầu, không chỉ trả lời “có role admin”.

Phạm vi quyền của nhân viên Nam, tài khoản hỗ trợ nhà cung cấp và người quản trị kỹ thuật chưa được đề bài xác định đầy đủ. Ghi thành câu hỏi làm rõ, không tự coi họ được xem toàn bộ dữ liệu.

### 5.2. Kiểm tra nơi quyền có thể bị bỏ sót

Một màn hình tìm kiếm đúng chưa đủ. Yêu cầu quyền được áp dụng nhất quán ở những đường truy cập thuộc phạm vi mua, chẳng hạn:

- Kết quả tìm kiếm và chi tiết hồ sơ qua đường dẫn trực tiếp.
- Báo cáo và tệp xuất, kể cả xuất nền nếu sản phẩm có tính năng này.
- API hoặc tích hợp nếu chúng nằm trong phạm vi đề xuất.
- Thao tác gộp và màn hình phê duyệt.
- Xem nhật ký và tải gói bàn giao khi chuyển hệ thống.

Nếu API không thuộc phạm vi thì ghi rõ, không yêu cầu nhà cung cấp chứng minh một tính năng chưa mua. Với xuất nền, cần chốt quyền được kiểm tra vào lúc yêu cầu, lúc tạo tệp và lúc tải tệp để tránh tệp cũ trở thành đường vượt quyền sau khi tài khoản đổi vai trò.

### 5.3. Mẫu yêu cầu quyền và ca từ chối

> **ACC-01 — Phạm vi chi nhánh.** Trong M1 trước gộp, tài khoản nhân viên Bắc chỉ nhận B01 và B03 khi tìm kiếm và xuất hồ sơ. N02 không được xuất hiện trong kết quả hoặc tệp xuất của tài khoản này. Tài khoản quản lý vùng lặp lại cùng truy vấn và nhận đủ ba hồ sơ. Biên bản lưu vai trò, cấu hình quyền, truy vấn, kết quả và tệp xuất.

> **ACC-02 — Tách người đề nghị và người duyệt.** Trong M2, khi người đề nghị thử tự duyệt đề nghị của mình, hệ thống phải từ chối, không gộp dữ liệu và ghi nhật ký lần từ chối. Chỉ một tài khoản khác có thẩm quyền mới duyệt được. Biên bản phải ghi cả danh tính người đề nghị lẫn người duyệt.

Nhật ký là bằng chứng của việc kiểm soát, không phải vật thay thế kiểm soát. Hệ thống cho tự duyệt rồi ghi log vẫn không đạt ACC-02.

## 6. Nhóm yêu cầu về mức dịch vụ: biến lời hứa thành phép đo

### 6.1. Phân biệt phản hồi, khắc phục và bàn giao

Các cam kết sau không tương đương:

- **Phản hồi:** Nhà cung cấp xác nhận đã tiếp nhận và có người xử lý.
- **Khôi phục/khắc phục:** Dịch vụ hoặc chức năng đã trở lại trạng thái chấp nhận được.
- **Bàn giao:** Đã cung cấp sản phẩm cụ thể, ví dụ gói xuất dữ liệu đầy đủ.
- **Nghiệm thu:** Người có trách nhiệm xác nhận sản phẩm bàn giao đáp ứng tiêu chí.

“Hỗ trợ trong hai ngày” chưa cho biết cam kết là loại nào. Một email “đã nhận yêu cầu” không hoàn thành nghĩa vụ bàn giao dữ liệu.

### 6.2. Đặc tả cam kết giả lập M3

Đề bài đưa ra ví dụ: **trả đủ dữ liệu trong hai ngày làm việc kể từ khi xác nhận yêu cầu xuất**. Để áp dụng được, BA cần hoàn thiện những trường sau trước khi chốt hồ sơ:

| Thành phần | Cách diễn đạt |
|---|---|
| Đối tượng dịch vụ | Xuất dữ liệu M3 với danh mục đối tượng, trường và lịch sử đã thống nhất. |
| Người được yêu cầu | Vai trò được chủ dữ liệu cho phép đề nghị xuất toàn bộ dữ liệu. |
| Mốc bắt đầu | Thời điểm nhà cung cấp xác nhận yêu cầu xuất hợp lệ, có mã yêu cầu. |
| Giới hạn | Hai ngày làm việc tính theo lịch dịch vụ đã thống nhất. |
| Mốc bàn giao | Thời điểm bên nhận truy cập được gói dữ liệu kèm danh mục và tài liệu cần thiết. |
| Bằng chứng hoàn thành | Gói bàn giao và biên bản nhập thử của chủ dữ liệu xác nhận đủ dữ liệu theo M3. |
| Điểm cần chốt | Múi giờ, lịch làm việc, ngày nghỉ, cách quy đổi “hai ngày”, thời hạn xác nhận yêu cầu và cách xử lý gói thiếu. |
| Xử lý vi phạm | Người tiếp nhận, cấp leo thang, thời hạn sửa/bàn giao lại và chế tài do mua hàng cùng các bên có trách nhiệm thống nhất. |

**Không để mốc xác nhận trở thành khoảng trống.** Nếu chỉ đo từ lúc xác nhận, nhà cung cấp có thể chậm xác nhận mà số đo bàn giao vẫn đẹp. Vì vậy nên theo dõi cả thời điểm gửi yêu cầu và đề nghị bổ sung một cam kết xác nhận riêng. Ngưỡng cho cam kết bổ sung chưa có trong đề bài, không được tự trình bày như điều kiện đã được hội đồng phê duyệt.

### 6.3. Quy tắc tính và ghi nhận

Với từng yêu cầu xuất, ghi:

- `t_gui`: lúc gửi yêu cầu.
- `t_xac_nhan`: lúc xác nhận yêu cầu xuất hợp lệ.
- `t_ban_giao`: lúc cung cấp gói có thể truy cập.
- `t_nghiem_thu`: lúc chủ dữ liệu kết luận sau nhập thử.
- Kết quả đầy đủ/thiếu và mã các lần bàn giao sửa đổi.

Gọi `B(a, b, lich)` là thời lượng làm việc giữa hai thời điểm theo lịch đã thỏa thuận:

```text
Thời gian xác nhận = B(t_gui, t_xac_nhan, lich)
Thời gian bàn giao = B(t_xac_nhan, t_ban_giao, lich)
Tỷ lệ đúng hạn = số yêu cầu bàn giao đầy đủ, đúng hạn
                / tổng yêu cầu đến hạn trong kỳ × 100%
```

Nếu chưa có yêu cầu đến hạn thì báo “chưa có mẫu”, không báo 100%. Không tự quy đổi hai ngày làm việc thành 48 giờ liên tục. Cũng không trừ khoảng dừng chỉ vì có một email trao đổi: trường hợp được dừng đồng hồ và người xác nhận việc dừng phải được thỏa thuận trước.

Nếu gói đầu thiếu lịch sử phê duyệt, giữ lại mốc bàn giao đầu để truy vết nhưng không kết luận “đủ dữ liệu đúng hạn”. Cần ghi mốc gói sửa hoàn chỉnh. Việc xác nhận hoàn chỉnh nên được thực hiện trong khoảng thời gian nghiệm thu đã chốt để tránh nhập nhằng giữa chậm bàn giao và chậm kiểm tra phía nhận.

## 7. Nhóm yêu cầu về chuyển nhà cung cấp: lấy lại dữ liệu phải dùng được

### 7.1. Phân biệt xuất tệp và chuyển đổi thành công

Một gói CSV hoặc JSON có thể đọc được nhưng vẫn không dùng được nếu thiếu mã liên kết, mã hóa trường, thời gian hoặc lịch sử. Cần yêu cầu **khả năng nhập và đối chiếu**, không chỉ nút tải xuống.

Gói bàn giao đề xuất nên gồm:

1. **Danh mục tệp:** mỗi tệp chứa gì, phiên bản lược đồ, số bản ghi và thời điểm chốt dữ liệu.
2. **Dữ liệu:** hồ sơ, tương tác, ánh xạ khóa cũ và lịch sử gộp/phê duyệt theo phạm vi M3.
3. **Từ điển dữ liệu:** ý nghĩa trường, kiểu, trường bắt buộc, bảng mã, cách biểu diễn giá trị rỗng, múi giờ và mã hóa ký tự.
4. **Mô tả quan hệ:** khóa định danh, khóa liên kết, quy tắc giữ mã cũ khi gộp.
5. **Hướng dẫn nhập thử:** thứ tự nhập, lỗi đã biết và cách đối chiếu.
6. **Thông tin kiểm tra tính nguyên vẹn:** số dòng và dấu kiểm tệp nếu được thống nhất.
7. **Biên bản bàn giao:** phiên bản, người nhận, thời điểm, kết quả kiểm tra và các tồn tại.

Tài liệu này phải thuộc gói bàn giao hoặc chi phí đã thống nhất. Nếu nhà cung cấp nói “có thể thuê thêm dịch vụ”, cần ghi rõ phụ thuộc và chi phí, không coi khả năng đó mặc nhiên nằm trong báo giá.

### 7.2. Chốt phạm vi thời gian và bảo mật bàn giao

Ở demo, dùng tập dữ liệu kiểm tra đã biết. Khi triển khai thật, phải xác định dữ liệu được chốt tại thời điểm nào và xử lý các thay đổi phát sinh sau mốc chốt ra sao. Không đối chiếu một tệp chốt hôm qua với màn hình đang thay đổi hôm nay rồi kết luận thiếu dữ liệu.

Trước khi kết thúc hợp đồng, cần làm rõ thêm:

- Ai được yêu cầu xuất, ai được tải gói và bên nào được nhận.
- Kênh truyền, cách cấp/thu hồi quyền tải và bảo vệ dữ liệu trong quá trình bàn giao.
- Có hạn chế số lần xuất, khối lượng hoặc thời hạn tải hay không.
- Chi phí xuất, hỗ trợ chuyển đổi, phí rời hệ thống và khoản loại trừ.
- Thời gian chuyển tiếp, trách nhiệm hỗ trợ nhập thử và xử lý gói lỗi.
- Việc giữ lại hoặc xóa bản sao, bản sao lưu, nhật ký và bằng chứng xác nhận theo quy định áp dụng và thỏa thuận đã rà soát.

Không mặc định “đã xuất xong” là được xóa ngay dữ liệu nguồn. Mốc xóa cần gắn với việc xác nhận bàn giao và các yêu cầu lưu giữ có liên quan. Các điều kiện chi tiết chưa có trong dữ kiện phải được ghi là nội dung cần thống nhất.

### 7.3. Mẫu yêu cầu M3

> **EXT-01 — Xuất và nhập thử khi kết thúc hợp đồng.** Nhà cung cấp phải bàn giao gói dữ liệu theo danh mục được chốt, cho phép nhập vào môi trường kiểm tra và truy vết đủ các mã hồ sơ cũ B01, B03, N02, chín tương tác, lịch sử gộp và phê duyệt của M2. Sau gộp đúng, dữ liệu nhập thử phải thể hiện hai khách đang hoạt động, không mất lịch sử của hồ sơ đã gộp. Chủ dữ liệu đối chiếu và xác nhận bằng biên bản nhập thử. Báo giá phải nêu riêng phí rời hệ thống và các khoản hỗ trợ chuyển đổi bị loại trừ.

M3 có thể dùng môi trường kiểm tra trung lập hoặc môi trường đích đã thỏa thuận. Không nên bắt nghiệm thu phụ thuộc vào một hệ thống đích chưa được xác định.

## 8. Đưa yêu cầu vào RFI, RFP và RFQ mà không mất dấu

Ba hồ sơ có mục đích khác nhau nhưng phải dùng cùng định nghĩa phạm vi:

| Hồ sơ | Câu hỏi tập trung cho bài này | Đầu ra cần nhận |
|---|---|---|
| RFI — khảo sát thông tin | Cách phát hiện trùng; phạm vi quyền; định dạng xuất; giới hạn và phụ thuộc. | Khả năng sản phẩm, điều kiện cấu hình, điểm cần khảo sát thêm. |
| RFP — yêu cầu đề xuất | Nhà cung cấp đáp ứng DAT-01, ACC-01, ACC-02, EXT-01 và M1–M3 như thế nào? | Trả lời theo mã, phiên bản, mức đáp ứng, bằng chứng demo và nội dung phải làm bổ sung. |
| RFQ — yêu cầu báo giá | Với 100 tài khoản trong 36 tháng, di chuyển một lần, hỗ trợ và xuất toàn bộ dữ liệu khi kết thúc, chi phí bao nhiêu? | Phí một lần, phí năm, phí rời hệ thống, khoản loại trừ, hiệu lực báo giá và thuế tách riêng. |

Mỗi dòng trả lời RFP nên phân biệt:

- **Sẵn có:** đã có trong phiên bản/gói được chào.
- **Cấu hình:** có sau khi đặt tham số hoặc quyền; nêu ai làm và chi phí.
- **Tùy chỉnh:** phải phát triển; nêu sản phẩm bàn giao, thời gian và cách chứng minh.
- **Chưa đáp ứng:** không đáp ứng trong phạm vi đề xuất.

Các nhãn trên không thay thế kết quả kiểm chứng. Một dòng “sẵn có” vẫn cần demo. Một cam kết tùy chỉnh trong tương lai không tự trở thành “đạt M2” ở vòng hiện tại.

Khi làm rõ, ghi mã câu hỏi, mã yêu cầu bị ảnh hưởng, câu trả lời, phiên bản hồ sơ cập nhật và ảnh hưởng chi phí/tiêu chí. Phát cùng một phiên bản giải đáp cho cả ba bên; không âm thầm đổi cách hiểu tiêu chí chỉ cho một bên.

## 9. Từ yêu cầu đến bằng chứng và điều kiện loại

Một ma trận truy vết gọn giúp hội đồng không nhầm lời giới thiệu với kết quả đạt:

| Yêu cầu | Kịch bản | Tiêu chí quan sát chính | Bằng chứng cần lưu |
|---|---|---|---|
| ACC-01 | M1 | Bắc thấy/xuất hai hồ sơ Bắc; quản lý vùng nhận đủ ba trước gộp. | Vai trò, cấu hình, kết quả truy vấn và tệp xuất. |
| DAT-01 | M2 | Sau gộp đúng còn hai khách, đủ chín tương tác; giữ khóa và quan hệ cũ. | Dữ liệu trước/sau, bảng ánh xạ, đối chiếu mã tương tác. |
| ACC-02 | M2 | Từ chối tự duyệt; người khác có thẩm quyền mới duyệt được. | Nhật ký từ chối và bản ghi phê duyệt. |
| EXT-01 | M3 | Nhập thử được, đủ khóa cũ và lịch sử đã chốt. | Gói xuất, từ điển dữ liệu, biên bản nhập thử. |
| Cam kết xuất dữ liệu | M3/vận hành | Gói đầy đủ được bàn giao trong thời hạn đã thống nhất. | Các mốc xác nhận, bàn giao, bản sửa và nghiệm thu. |

Phiếu demo cần có **mã yêu cầu, phiên bản, người thao tác, dữ liệu đầu, kết quả mong đợi, kết quả thực, liên kết bằng chứng, người xác nhận và việc phải kiểm tra lại**.

Ví dụ ghi nhận nhà cung cấp B chỉ đưa slide về M2:

> “Đã nhận mô tả luồng gộp và tách vai trò. Chưa chạy trên B01, B03, N02; chưa thấy kết quả từ chối tự duyệt, nhật ký và bảo toàn chín tương tác. M2: chưa chứng minh. Cần demo lại theo cùng kịch bản.”

Ở vòng hiện tại, B chưa đủ điều kiện xếp hạng dù có cam kết hoặc điểm kỹ thuật dự kiến cao. BA ghi rõ thiếu bằng chứng gì và thủ tục kiểm tra lại theo quy trình mua sắm, không tự bỏ điều kiện bắt buộc.

## 10. Bài thực hành

### Đề bài

Dùng tình huống hai chi nhánh ở mục 2. Không cộng dữ liệu hoặc báo giá từ bài Fit-Gap.

Soạn một phụ lục yêu cầu cho ba nhà cung cấp, gồm:

1. Bốn yêu cầu có mã: bảo toàn dữ liệu khi gộp; giới hạn xem/xuất theo phạm vi; tách người đề nghị và duyệt; bàn giao dữ liệu có thể nhập thử.
2. Một dòng cam kết M3 sử dụng mốc **hai ngày làm việc từ lúc xác nhận yêu cầu xuất**, kèm danh sách các định nghĩa còn phải chốt.
3. Ma trận truy vết từ bốn yêu cầu tới M1–M3, kết quả mong đợi và bằng chứng.
4. Ba câu hỏi làm rõ để phân biệt khả năng sản phẩm với phụ thuộc và chi phí, trong đó có ít nhất một câu về rời hệ thống.
5. Phiếu ghi nhận khi bên B chỉ dùng slide để mô tả M2.

Không tự điền ngưỡng thời gian phản hồi hỗ trợ, lịch ngày nghỉ hoặc thời hạn lưu giữ dữ liệu như thể đó là dữ kiện đã được thống nhất.

### Tự đối chiếu

Bài làm đạt trọng tâm nếu:

- M1 kiểm tra cả tìm kiếm và xuất; nhân viên Bắc nhận B01, B03, quản lý vùng nhận đủ ba hồ sơ trước gộp.
- M2 chặn tự duyệt, thử cả gộp nhầm N02 và gộp đúng B01–B03; người khác có thẩm quyền duyệt.
- Sau gộp đúng còn hai khách hoạt động, đủ chín tương tác; bảy tương tác của hai hồ sơ Bắc không bị mất, hai tương tác N02 không bị chuyển nhầm.
- Có nhật ký cả lần bị từ chối, không chỉ nhật ký lần gộp thành công.
- M3 giữ khóa cũ hoặc bảng ánh xạ đủ để truy vết, cùng tương tác, lịch sử gộp và phê duyệt; nhập thử có chủ dữ liệu xác nhận.
- Cam kết hai ngày được đo từ mốc xác nhận, có lịch tính rõ ràng và không coi tệp thiếu là hoàn thành.
- Phí xuất và chuyển đổi được hỏi trong cùng phạm vi báo giá; không coi một nút xuất trên demo là bằng chứng không có phí rời hệ thống.
- B được ghi “chưa chứng minh M2”, chưa đủ điều kiện xếp hạng, không được nhận điểm đạt chỉ vì slide hay cam kết.

Ba câu hỏi làm rõ có thể là:

1. “Phân quyền chi nhánh có áp dụng đồng nhất cho tìm kiếm, tệp xuất và các kênh truy cập thuộc phạm vi đề xuất không? Phần nào cần cấu hình hoặc mua thêm?”
2. “Gói M3 chứa những đối tượng, khóa, lịch sử và tài liệu nào? Hãy nhập thử để chứng minh quan hệ được giữ.”
3. “Trong phạm vi 100 tài khoản, 36 tháng, phí xuất toàn bộ dữ liệu khi kết thúc và hỗ trợ bàn giao đã nằm ở khoản nào? Có giới hạn, phụ thuộc hay khoản loại trừ nào?”

## 11. Checklist trước khi đưa vào hồ sơ

- [ ] Mỗi yêu cầu có mã, phạm vi, người xác nhận và tiêu chí chấp nhận.
- [ ] Có ca cho phép và ca từ chối; kiểm tra cả dữ liệu lẫn quyền.
- [ ] Mã cũ, tương tác và lịch sử không bị bỏ quên trong yêu cầu xuất.
- [ ] Cam kết dịch vụ có mốc bắt đầu/kết thúc, lịch tính và nguồn bằng chứng.
- [ ] Những ngưỡng chưa được quyết định được đánh dấu cần làm rõ.
- [ ] Báo giá phản ánh cả di chuyển, hỗ trợ và rời hệ thống.
- [ ] Kết quả demo phân biệt rõ đã chứng minh với mới cam kết.
- [ ] M1–M3 vẫn là điều kiện bắt buộc trước khi xếp hạng.
- [ ] Phụ lục giải đáp có cùng phiên bản cho cả ba bên.

**Điểm nhớ:** Yêu cầu tốt không chỉ giúp chọn được nhà cung cấp hôm nay. Nó còn giúp xác định dữ liệu ai được dùng, bằng chứng nào xác nhận dịch vụ đã hoàn thành và doanh nghiệp sẽ lấy lại được gì khi muốn rời đi.
