Câu 1: Một biến đếm được khai báo bằng let và phải tăng sau mỗi lần người dùng nhấn nút; cách nào hợp lệ?
A. Dùng import để thay đổi binding của biến
B. Gán lại giá trị mới cho biến đã khai báo
C. Khai báo const rồi gán lại sau mỗi lần nhấn
D. Dùng typeof để cập nhật giá trị biến
Đáp án đúng: B

Câu 2: Một object cấu hình được gán vào biến const; thao tác nào vẫn hợp lệ nếu object chưa bị đóng băng?
A. Khai báo lại const cùng tên trong một scope
B. Gán lại toàn bộ object cho biến const đó
C. Sửa giá trị một thuộc tính bên trong object
D. Xóa binding const bằng toán tử delete
Đáp án đúng: C

Câu 3: Một hàm khai báo biến tạm bằng var trong khối if và đọc biến đó ở cuối cùng hàm; điều gì xảy ra?
A. Biến tự động trở thành thuộc tính của window
B. Biến vẫn thuộc phạm vi của hàm chứa if
C. Biến chỉ tồn tại trong khối if ban đầu
D. Biến bị xóa ngay sau khi khối if kết thúc
Đáp án đúng: B

Câu 4: Một vòng lặp khai báo let index trong một khối rồi cố đọc index ở bên ngoài khối; kết quả nào đúng?
A. Tên index được chuyển thành thuộc tính mảng
B. Tên index không khả dụng ngoài phạm vi khối
C. Tên index tự động trở thành biến toàn cục
D. Tên index luôn được gán giá trị undefined
Đáp án đúng: B

Câu 5: Khi ghi log biểu thức typeof null trong JavaScript, giá trị nào được tạo ra?
A. Chuỗi "object" theo hành vi ngôn ngữ
B. Chuỗi "undefined" do thiếu đối tượng
C. Chuỗi "null" theo tên của giá trị
D. Chuỗi "boolean" vì null là falsy
Đáp án đúng: A

Câu 6: Một API cần xác định giá trị arr là mảng, nhưng trước tiên ghi typeof [] để kiểm tra; phép typeof này trả gì?
A. Chuỗi "array" cho một danh sách phần tử
B. Chuỗi "function" do mảng có method
C. Chuỗi "undefined" khi mảng đang rỗng
D. Chuỗi "object" cho một giá trị mảng
Đáp án đúng: D

Câu 7: Một tiện ích kiểm tra typeof missingName khi chưa từng khai báo tên này ở bất kỳ scope nào; kết quả là gì?
A. Một TypeError do không tìm được binding
B. Chuỗi "null" thay vì tên kiểu dữ liệu
C. Một ReferenceError khi thực hiện typeof
D. Chuỗi "undefined" thay vì ném lỗi
Đáp án đúng: D

Câu 8: Một chương trình so sánh chuỗi "5" với số 5 bằng toán tử ba dấu bằng; điều gì được đánh giá?
A. Kết quả false vì khác kiểu dữ liệu
B. Kết quả false vì số nguyên không thể so sánh
C. Kết quả true vì hai giá trị đều truthy
D. Kết quả true vì tự chuyển chuỗi sang số
Đáp án đúng: A

Câu 9: Một chương trình dùng toán tử hai dấu bằng giữa null và undefined; kết quả của phép so sánh là gì?
A. Kết quả true theo quy tắc so sánh lỏng
B. Một ReferenceError vì undefined không tồn tại
C. Một TypeError vì null không có thuộc tính
D. Kết quả false do hai kiểu hoàn toàn khác
Đáp án đúng: A

Câu 10: Một input trả về chuỗi chỉ chứa khoảng trắng và code gọi Number lên chuỗi đó; kết quả chuyển đổi là gì?
A. Giá trị undefined vì đầu vào không hợp lệ
B. Giá trị số 0 sau khi loại khoảng trắng
C. Giá trị null do chuỗi không có ký tự số
D. Giá trị NaN vì không có chữ số rõ ràng
Đáp án đúng: B

Câu 11: Một chuỗi dữ liệu bắt đầu bằng "12px" được đưa vào parseInt với cơ số 10; kết quả thu được là gì?
A. Giá trị số nguyên 12 từ phần đầu chuỗi
B. Giá trị số nguyên 0 vì thiếu đơn vị
C. Giá trị chuỗi "12" sau khi cắt hậu tố
D. Giá trị NaN vì chuỗi còn hậu tố px
Đáp án đúng: A

Câu 12: Một biểu mẫu chuyển chuỗi "false" sang Boolean trước khi kiểm tra cờ; kết quả của Boolean("false") là gì?
A. Giá trị NaN vì văn bản không phải số
B. Giá trị null vì không phải giá trị boolean
C. Giá trị false vì chuỗi viết chữ false
D. Giá trị true vì chuỗi không rỗng
Đáp án đúng: D

Câu 13: Một phép chia tạo ra NaN và ứng dụng cần nhận diện đúng chính giá trị đó; kiểm tra nào thích hợp?
A. Dùng typeof kết quả bằng chuỗi "NaN"
B. Dùng Boolean kết quả để nhận diện mọi NaN
C. Sử dụng Number.isNaN trên kết quả tính toán
D. So sánh trực tiếp kết quả với chính NaN
Đáp án đúng: C

Câu 14: Một trang đặt số lượng đã nhập là 0 và dùng toán tử nullish coalescing với giá trị mặc định 10; số lượng cuối là bao nhiêu?
A. Thay bằng null vì 0 được coi là thiếu
B. Trả undefined vì toán tử chỉ nhận chuỗi
C. Thay bằng số 10 vì 0 là giá trị falsy
D. Giữ số 0 vì nó không null hoặc undefined
Đáp án đúng: D

Câu 15: Một ứng dụng dùng toán tử logic OR để chọn 10 khi số lượng đầu vào bằng 0; giá trị biểu thức nhận được là gì?
A. Giá trị false vì hai vế là biểu thức
B. Giá trị NaN do phép chọn mặc định
C. Số 10 vì toán hạng đầu là falsy
D. Số 0 vì toán tử giữ mọi giá trị số
Đáp án đúng: C

Câu 16: Một developer kiểm tra Boolean([]) để quyết định có dữ liệu hay không; kết quả thực tế của biểu thức là gì?
A. Null vì mảng không chứa giá trị
B. True vì object mảng luôn là truthy
C. Undefined vì mảng chưa được duyệt
D. False vì mảng chưa có phần tử nào
Đáp án đúng: B

Câu 17: Một biểu thức logic AND có vế trái là số 0 và vế phải gọi hàm gửi request; điều gì xảy ra với lời gọi hàm?
A. Hàm không được gọi vì dừng ở vế trái
B. Hàm được gọi sau khi ép 0 thành 1
C. Hàm vẫn được gọi để kiểm tra vế phải
D. Hàm được gọi nhưng không nhận đối số
Đáp án đúng: A

Câu 18: Một giao diện dùng toán tử ba ngôi để hiển thị một trong hai nhãn theo cờ isActive; quy tắc nào đúng?
A. Cả hai nhánh được chuyển đổi thành boolean
B. Chỉ nhánh tương ứng với điều kiện được đánh giá
C. Cả hai nhánh luôn chạy rồi mới chọn nhãn
D. Nhánh sau dấu hai chấm luôn được chạy trước
Đáp án đúng: B

Câu 19: Một switch dùng case với số 2 nhưng giá trị được kiểm tra là chuỗi "2"; case số 2 có khớp không?
A. Có khớp vì switch tự chuyển chuỗi sang số
B. Không khớp vì switch chỉ hỗ trợ chuỗi
C. Không khớp vì so sánh case không ép kiểu
D. Có khớp vì hai giá trị cùng truthy
Đáp án đúng: C

Câu 20: Một vòng lặp for...of chạy qua mảng tên thành phố; biến lặp nhận nội dung nào ở mỗi lượt?
A. Giá trị phần tử tại vị trí đang duyệt
B. Tên thuộc tính chỉ số dạng chuỗi của mảng
C. Một object chứa toàn bộ mảng được duyệt
D. Cặp gồm index và phần tử cùng lúc
Đáp án đúng: A

Câu 21: Một vòng lặp for...in chạy qua một object dữ liệu với các property enumerable; biến lặp đại diện cho điều gì?
A. Giá trị của mọi thuộc tính được liệt kê
B. Tên khóa thuộc tính được liệt kê
C. Giá trị boolean cho biết có khóa đó
D. Một cặp key-value đã tách sẵn
Đáp án đúng: B

Câu 22: Một vòng lặp duyệt đơn hàng dùng continue khi gặp đơn bị hủy; tác động của continue là gì?
A. Bỏ phần còn lại của lượt lặp hiện tại
B. Kết thúc hoàn toàn vòng lặp đang chạy
C. Chạy ngay khối finally của cả chương trình
D. Thoát khỏi hàm chứa vòng lặp hiện tại
Đáp án đúng: A

Câu 23: Một hàm tính thuế dùng return ngay khi phát hiện dữ liệu không hợp lệ; hiệu ứng của return là gì?
A. Chỉ bỏ qua câu lệnh kế tiếp trong hàm
B. Khởi động lại hàm với đối số mặc định
C. Chuyển sang vòng lặp tiếp theo của caller
D. Kết thúc lời gọi hàm và trả giá trị
Đáp án đúng: D

Câu 24: Một hàm có tham số amount mặc định là 100, được gọi với đối số undefined; giá trị amount trong hàm là gì?
A. Giá trị undefined được giữ nguyên không đổi
B. Giá trị 0 do tự động chuyển sang số
C. Giá trị null sau khi tham số được khởi tạo
D. Số 100 do giá trị mặc định được áp dụng
Đáp án đúng: D

Câu 25: Một hàm nhận tham số rest được khai báo bằng dấu ba chấm ở cuối danh sách; trong thân hàm tham số rest là gì?
A. Iterator chỉ có thể duyệt một lần
B. Object chứa tên và giá trị mọi tham số
C. Mảng chứa các đối số còn lại của lời gọi
D. Chuỗi nối tất cả đối số theo thứ tự
Đáp án đúng: C

Câu 26: Một hàm sum nhận hai tham số số; khi gọi bằng spread trên mảng gồm hai số, các đối số được truyền như thế nào?
A. Hai phần tử được trải thành hai đối số
B. Hàm chỉ nhận độ dài của mảng đầu vào
C. Mảng nguyên vẹn được đưa vào đối số đầu
D. Mảng được đổi thành chuỗi chứa hai số
Đáp án đúng: A

Câu 27: Một arrow function một biểu thức không có ngoặc nhọn được dùng để nhân đôi số; giá trị trả về lấy từ đâu?
A. Giá trị tham số đầu tiên luôn được trả
B. Kết quả biểu thức được trả về ngầm định
C. Giá trị undefined vì không viết return
D. Object toàn cục được trả về mặc định
Đáp án đúng: B

Câu 28: Một function declaration đặt sau chỗ gọi trong cùng một phạm vi hợp lệ; vì sao lời gọi sớm có thể hoạt động?
A. Lời gọi tự động chuyển thành async function
B. Engine chạy mã nguồn từ cuối file lên đầu
C. Khai báo hàm được khởi tạo trong pha tạo scope
D. Mọi function chỉ được nạp lúc chạy lần đầu
Đáp án đúng: C

Câu 29: Một biến const giữ function expression nhưng được gọi trước dòng khai báo; điều gì xảy ra?
A. Kết quả undefined vì function còn trống
B. Hàm vẫn thực thi nhờ hoisting đầy đủ
C. ReferenceError do binding chưa khởi tạo
D. TypeError vì mọi const không thể giữ hàm
Đáp án đúng: C

Câu 30: Một hàm factory trả closure truy cập biến counter được khai báo trong factory; vì sao counter vẫn truy cập được sau khi factory trả về?
A. Counter được truyền ẩn qua mọi tham số của hàm
B. Closure giữ quyền truy cập lexical binding đã tạo
C. Counter tự động được chép thành biến toàn cục
D. Counter luôn được đặt lại khi callback chạy
Đáp án đúng: B

Câu 31: Một block khai báo let name trùng với biến name ngoài block và thay đổi nó; biến name ngoài block thế nào?
A. Tự động bị xóa do trùng tên biến mới
B. Vẫn giữ giá trị cũ do có hai binding khác nhau
C. Bị thay thế bằng giá trị của name trong block
D. Trở thành undefined khi block kết thúc
Đáp án đúng: B

Câu 32: Một khối đọc biến let count trước dòng khởi tạo count ở chính khối đó; điều gì xảy ra?
A. Giá trị undefined vì chưa có phép gán
B. Giá trị 0 vì let mặc định là số
C. Một Promise đợi khai báo hoàn tất
D. ReferenceError vì vùng temporal dead zone
Đáp án đúng: D

Câu 33: Một mảng giỏ hàng gọi push với sản phẩm mới và gán kết quả cho count; count chứa gì?
A. Mảng mới độc lập có chứa phần tử vừa thêm
B. Giá trị sản phẩm vừa được đẩy vào mảng
C. Độ dài mới của mảng sau khi thêm phần tử
D. Chỉ số của phần tử trước khi thêm mới
Đáp án đúng: C

Câu 34: Một trang dùng slice để lấy ba sản phẩm đầu của array và sau đó kiểm tra array gốc; đặc tính nào đúng?
A. slice xóa các phần tử được chọn khỏi mảng gốc
B. slice luôn trả về cùng tham chiếu với mảng gốc
C. slice đảo thứ tự mảng rồi lấy phần tử
D. slice tạo mảng kết quả mà không sửa mảng gốc
Đáp án đúng: D

Câu 35: Một bảng đơn hàng gọi splice để xóa một phần tử bắt đầu ở index 2; tác động nào xảy ra?
A. Mảng gốc giữ nguyên còn kết quả mới bị rút ngắn
B. splice chỉ đọc dữ liệu rồi trả iterator
C. Mảng gốc thay đổi và các phần tử sau dịch vị trí
D. splice đổi toàn bộ phần tử còn lại thành null
Đáp án đúng: C

Câu 36: Một màn hình dùng map trên mảng giá sản phẩm để tạo giá sau thuế; kết quả map là gì?
A. Mảng mới từ các giá trị callback trả về
B. Số phần tử đã được callback gọi thành công
C. Mảng nguồn bị thay thế mà không có giá trị trả
D. Một boolean xác nhận mọi giá đều hợp lệ
Đáp án đúng: A

Câu 37: Một danh sách người dùng gọi filter với điều kiện isActive; giá trị trả về có dạng nào?
A. Phần tử đầu tiên có isActive là true
B. Số lượng người dùng có isActive true
C. Một object ánh xạ ID đến người dùng
D. Mảng mới gồm các phần tử vượt qua điều kiện
Đáp án đúng: D

Câu 38: Một mảng nhân viên gọi find với điều kiện id khớp mã cần tìm; nếu không có phần tử thỏa điều kiện thì nhận gì?
A. Giá trị false vì phép tìm thất bại
B. Giá trị undefined do không tìm thấy phần tử
C. Mảng rỗng vì kết quả không có phần tử
D. Giá trị -1 như chỉ số của phần tử cuối
Đáp án đúng: B

Câu 39: Một hàm kiểm tra có ít nhất một đơn đã trễ hạn dùng some; khi một phần tử thỏa predicate thì kết quả là gì?
A. True, không cần kiểm tra mọi phần tử còn lại
B. Mảng các đơn đã trễ được tìm thấy
C. Index của đơn trễ đầu tiên trong mảng
D. False, vì không phải tất cả đơn đều trễ
Đáp án đúng: A

Câu 40: Một mảng rỗng gọi every với callback kiểm tra dữ liệu hợp lệ; kết quả trả về là gì?
A. Undefined vì callback chưa từng được gọi
B. Null vì không thể xác định điều kiện
C. False vì mảng không có phần tử nào
D. True theo logic mọi phần tử đều thỏa
Đáp án đúng: D

Câu 41: Một ứng dụng tính tổng các số bằng reduce với accumulator bắt đầu ở 0; kết quả biểu diễn điều gì?
A. Phần tử đầu tiên của mảng đầu vào
B. Giá trị cuối sau khi gộp các phần tử
C. Số lần callback được gọi trên mảng
D. Một mảng mới lưu từng giá trị trung gian
Đáp án đúng: B

Câu 42: Một mảng số chứa 2, 10 và 3 được gọi sort mà không truyền compare function; thứ tự nào hình thành?
A. 3, 10, 2 theo thứ tự các chữ số cuối
B. 2, 10, 3 do sort giữ nguyên thứ tự số
C. 10, 2, 3 theo so sánh chuỗi mặc định
D. 2, 3, 10 theo thứ tự giá trị số tăng
Đáp án đúng: C

Câu 43: Một lập trình viên destructure phần tử thứ hai từ mảng ngắn chỉ có một phần tử, với mặc định là "N/A"; biến thứ hai nhận gì?
A. Chuỗi "N/A" do phần tử là undefined
B. Phần tử đầu tiên do mảng tự quay vòng
C. Mảng rỗng vì thiếu phần tử thứ hai
D. Giá trị null vì không có phần tử ở vị trí đó
Đáp án đúng: A

Câu 44: Một object có property firstName và code destructure nó sang biến tên displayName; cú pháp đổi tên cho kết quả gì?
A. displayName nhận giá trị từ firstName
B. Cả hai property mới được thêm vào object
C. Biến firstName bị xóa khỏi scope hiện tại
D. Object bị đổi tên khóa firstName thành displayName
Đáp án đúng: A

Câu 45: Một giao diện đọc user?.profile?.name khi user là null; kết quả của biểu thức là gì?
A. Chuỗi "name" vì không có dữ liệu người dùng
B. Null vì toàn bộ chuỗi thuộc tính rỗng
C. Undefined do chuỗi truy cập dừng tại null
D. TypeError vì không thể đọc thuộc tính từ null
Đáp án đúng: C

Câu 46: Một object đơn hàng được sao chép bằng object spread, nhưng cả hai bản có property address là object; điều nào đúng?
A. Hai bản buộc phải dùng chung tất cả property
B. Mọi property của bản gốc trở thành readonly
C. Spread tự deep copy toàn bộ object bên trong
D. Hai bản vẫn chia sẻ tham chiếu tới address
Đáp án đúng: D

Câu 47: Một object có thuộc tính own enumerable và một thuộc tính kế thừa enumerable; Object.keys trả nội dung nào?
A. Chỉ các symbol keys có trong object
B. Tên property own và enumerable dạng chuỗi
C. Tất cả property kể cả không enumerable
D. Cả khóa own và khóa kế thừa enumerable
Đáp án đúng: B

Câu 48: Một property role có trên prototype nhưng không có trên instance; phép kiểm tra nào xác định role ở bất kỳ tầng prototype nào?
A. JSON.stringify sẽ lưu role kế thừa
B. Object.keys luôn liệt kê role kế thừa
C. Object.hasOwn sẽ báo true cho role đó
D. Toán tử in có thể tìm role qua prototype
Đáp án đúng: D

Câu 49: Một object có thuộc tính tạm undefined được đưa qua JSON.stringify; thuộc tính ấy được xử lý thế nào?
A. Làm toàn bộ JSON.stringify ném SyntaxError
B. Được đổi thành giá trị null trong object
C. Được ghi thành chuỗi văn bản "undefined"
D. Thuộc tính bị bỏ khỏi JSON kết quả
Đáp án đúng: D

Câu 50: Một dịch vụ gọi JSON.parse với chuỗi dữ liệu không hợp cú pháp JSON; lỗi nào thường phát sinh?
A. Không phát sinh lỗi và trả về undefined
B. Ném SyntaxError khi parse chuỗi không hợp lệ
C. ReferenceError do thiếu biến JSON trong scope
D. RangeError do giá trị chuỗi quá dài
Đáp án đúng: B

Câu 51: Một thao tác có thể ném Error được đặt trong try và catch cùng phạm vi; khối catch thực hiện khi nào?
A. Khi có ngoại lệ phát sinh trong khối try
B. Trước khi chạy lệnh đầu tiên của khối try
C. Sau mọi lần try hoàn tất dù có lỗi hay không
D. Chỉ khi hàm dùng từ khóa return bình thường
Đáp án đúng: A

Câu 52: Một khối try có finally để giải phóng tài nguyên và mã bên trong try ném lỗi; finally có vai trò gì?
A. Chỉ chạy nếu từ khóa throw nằm trong finally
B. Chỉ chạy khi catch không có bất kỳ câu lệnh nào
C. Tự động bỏ qua mọi lỗi trong khối try
D. Được chạy khi thoát try, kể cả lúc có lỗi
Đáp án đúng: D

Câu 53: Một hàm kiểm tra dữ liệu đầu vào thấy ID không hợp lệ và cần báo lỗi cho caller; thao tác nào thích hợp?
A. Gán biến lỗi bằng undefined rồi tiếp tục bình thường
B. Trả về console.log như một ngoại lệ có thể bắt
C. Ném Error để báo điều kiện không hợp lệ
D. Dùng typeof để thay thế trực tiếp câu lệnh throw
Đáp án đúng: C

Câu 54: Một đoạn code đặt then lên Promise đã resolve rồi chạy một console.log đồng bộ; callback trong then được thực thi lúc nào?
A. Sau mã đồng bộ, trong hàng đợi microtask
B. Chỉ khi trình duyệt nhận thêm sự kiện click
C. Ngay trước console.log vì Promise đã thành công
D. Trên thread mới và chạy song song với log
Đáp án đúng: A

Câu 55: Một async function trả trực tiếp số 42 không có await bên trong; caller nhận loại giá trị nào?
A. Một Iterator phát ra số 42 khi next được gọi
B. Một Promise fulfilled với giá trị 42
C. Số 42 trực tiếp như hàm đồng bộ thông thường
D. Undefined vì không dùng await trong function
Đáp án đúng: B

Câu 56: Một async function dùng await trên Promise resolve thành chuỗi "ok"; biến nhận kết quả await chứa gì?
A. Undefined vì await không trả kết quả
B. Chuỗi "ok" là giá trị sau await
C. Toàn bộ Promise còn nguyên chưa resolve
D. Object chứa cả status và chuỗi "ok"
Đáp án đúng: B

Câu 57: Một thao tác gọi Promise.all trên ba Promise và một Promise reject; kết quả chung sẽ ra sao?
A. Promise chung reject với lỗi xuất hiện
B. Promise kết quả luôn resolve với mảng ba trạng thái
C. Chỉ Promise lỗi bị bỏ còn các giá trị khác giữ
D. Hai kết quả thành công được trả trước như mảng
Đáp án đúng: A

Câu 58: Một hệ thống muốn nhận trạng thái từng tác vụ dù một số Promise reject; công cụ nào phù hợp?
A. Promise.all luôn trả cả lỗi và thành công
B. Promise.resolve tự gộp các Promise đầu vào
C. Promise.race luôn đợi mọi tác vụ hoàn thành
D. Promise.allSettled trả trạng thái mỗi tác vụ
Đáp án đúng: D

Câu 59: Một module export const formatPrice theo named export; file khác phải import theo cách nào?
A. Import formatPrice mặc định mà không cần ngoặc
B. Gọi trực tiếp window.formatPrice từ file khác
C. Import formatPrice bằng cặp ngoặc nhọn
D. Dùng require trong mọi module ECMAScript
Đáp án đúng: C

Câu 60: Một module có export default là hàm tạo báo cáo; file khác có thể nhận bằng cách nào?
A. Named import bắt buộc dùng tên export default
B. Dùng Object.keys để tự động nhận hàm export
C. Default import với tên cục bộ tự chọn
D. Đọc thuộc tính trên globalThis khi load script
Đáp án đúng: C

Câu 61: Một module muốn cho bên ngoài dùng biến rate đã khai báo, theo kiểu named export; cú pháp nào có ý nghĩa?
A. Chỉ dùng const rate và chờ import tự nhận
B. Dùng return rate ở top level của module
C. Dùng window.rate làm tên export tường minh
D. Khai báo export const rate tại module đó
Đáp án đúng: D

Câu 62: Một ứng dụng cần chỉ tải module biểu đồ khi người dùng mở trang báo cáo; cách import nào hỗ trợ yêu cầu này?
A. Đặt import tĩnh trong khối if lúc runtime
B. Sử dụng import() động trả về một Promise
C. Chỉ gọi export default bên trong event handler
D. Dùng typeof để kích hoạt module từ URL
Đáp án đúng: B

Câu 63: Một project chuyển file JS sang ECMAScript module và gọi function thường ở top level; strict mode trong module có tác động gì?
A. this của lời gọi hàm thường không mặc định là global object
B. Các biến const trở thành property của window
C. Mọi hàm thường đều tự trỏ this tới window
D. Mọi biểu thức thiếu return sẽ ném SyntaxError
Đáp án đúng: A

Câu 64: Một lớp nhập dữ liệu dùng biểu thức kiểm tra typeof NaN để nhận dạng lỗi số học; typeof NaN thực tế trả gì?
A. Chuỗi "number" dù NaN không phải số hữu hạn
B. Chuỗi "undefined" vì giá trị không xác định
C. Chuỗi "NaN" để phân biệt lỗi chuyển đổi
D. Chuỗi "object" vì NaN là đối tượng đặc biệt
Đáp án đúng: A

Câu 65: Một trang cần xác định dữ liệu là mảng trước khi gọi map; phép kiểm tra nào đúng với mảng JavaScript?
A. Kiểm tra dữ liệu là một Promise đã resolve
B. So sánh typeof dữ liệu với chuỗi "array"
C. Dùng Array.isArray để nhận diện dữ liệu mảng
D. Dùng Number.isInteger trên length của dữ liệu
Đáp án đúng: C

Câu 66: Một ứng dụng so sánh hai object có cùng thuộc tính và giá trị bằng ba dấu bằng; khi chúng được tạo tách biệt, kết quả nào đúng?
A. True vì object được tự chuyển thành chuỗi JSON
B. True vì tất cả property đều có giá trị giống nhau
C. False chỉ khi một object có thêm symbol key
D. False do hai object có tham chiếu khác nhau
Đáp án đúng: D

Câu 67: Một ứng dụng dùng Object.entries trên object chứa name và age để xuất bảng key-value; kết quả trả về có dạng nào?
A. Chuỗi nối tất cả tên thuộc tính theo thứ tự
B. Object mới với toàn bộ key đã đảo thành value
C. Set các value duy nhất từ object đầu vào
D. Mảng chứa cặp key-value của property own enumerable
Đáp án đúng: D

Câu 68: Một service gọi Object.assign(target, source) để cập nhật cấu hình; giá trị nào được trả về và bị thay đổi?
A. Object mới độc lập, hai tham số không đổi
B. Source được trả về và target giữ nguyên dữ liệu
C. Object target được sửa và trả về từ lời gọi
D. Boolean cho biết có property nào được sao chép
Đáp án đúng: C

Câu 69: Một ứng dụng tạo Set từ mảng mã gồm "A", "B", "A"; Set có bao nhiêu giá trị chuỗi khác nhau?
A. Ba giá trị vì Set giữ nguyên mọi lần thêm
B. Một giá trị vì Set chỉ giữ phần tử đầu tiên
C. Không có giá trị vì Set chỉ nhận được số
D. Có hai chuỗi phân biệt trong Set kết quả
Đáp án đúng: D

Câu 70: Một hệ thống dùng Map với object làm key, nhưng lookup bằng object mới có cùng nội dung; kết quả truy cập sẽ thế nào?
A. Không khớp do object key khác tham chiếu
B. Khớp key cũ vì Map tự deep compare object
C. Map chuyển object thành chuỗi JSON để tìm
D. Map chỉ cho phép key dạng primitive dữ liệu
Đáp án đúng: A

Câu 71: Một module dùng map trên mảng số nhưng callback có ngoặc nhọn mà quên return; các phần tử mảng kết quả có giá trị gì?
A. Từng phần tử kết quả là undefined
B. Trở thành null do callback không trả biểu thức
C. Bị loại khỏi kết quả giống phương thức filter
D. Giữ nguyên từng số vì map tự bảo toàn dữ liệu
Đáp án đúng: A

Câu 72: Một giao diện dùng findIndex để tìm dòng có mã đơn không tồn tại; giá trị nào được trả về?
A. Số 0 vì tìm kiếm bắt đầu từ đầu mảng
B. Trả -1 vì không có index phù hợp
C. Mảng rỗng vì tìm không có dữ liệu phù hợp
D. Giá trị undefined vì không thấy phần tử
Đáp án đúng: B

Câu 73: Một codebase cần sắp xếp giá theo số tăng dần thay vì theo thứ tự chuỗi mặc định; giải pháp nào đúng?
A. Dùng filter() với điều kiện giá là số dương
B. Dùng reverse() trước rồi gọi sort() mặc định
C. Gọi sort() mặc định không có tham số nào
D. Truyền compare function tính hiệu hai giá trị
Đáp án đúng: D

Câu 74: Một template literal chèn biến customerName vào văn bản chào khách; cú pháp nào cho phép nội suy biểu thức?
A. Dùng dấu hai chấm sau tên biến trong chuỗi
B. Dùng toán tử typeof trên nội dung chuỗi
C. Dùng dấu đô-la và ngoặc nhọn trong backtick
D. Dùng dấu ngoặc vuông trong chuỗi dấu nháy
Đáp án đúng: C

Câu 75: Một object được destructure với giá trị mặc định khi property level không có; biến nhận giá trị nào?
A. Object gốc thay đổi để bổ sung property mới
B. Một lỗi ReferenceError tại mọi lần destructure
C. Nhận giá trị mặc định nếu level là undefined
D. Giá trị null dù property không được khai báo
Đáp án đúng: C

Câu 76: Một ứng dụng cần kiểm tra một giá trị là số hữu hạn nhưng không muốn ép kiểu từ chuỗi "12"; phương thức nào đúng?
A. parseFloat trả boolean về tính hữu hạn
B. Dùng Number.isFinite để không ép kiểu chuỗi
C. typeof xác nhận mọi number đều hữu hạn
D. isFinite toàn cục kiểm tra mà không ép kiểu
Đáp án đúng: B

Câu 77: Một module khai báo hai default export tách biệt trong cùng một file và cố build; kết quả nào xảy ra?
A. Export thứ hai ghi đè export thứ nhất ở runtime
B. Tự chuyển cả hai thành named exports khác nhau
C. Lỗi cú pháp vì module chỉ cho một default export
D. Cả hai export được gộp thành một mảng mặc định
Đáp án đúng: C

Câu 78: Một vòng lặp xử lý bản ghi dùng break khi gặp dấu hiệu kết thúc; hành vi của break là gì?
A. Thoát khỏi mọi hàm bao quanh vòng lặp đó
B. Chuyển bộ đếm vòng lặp về giá trị ban đầu
C. Kết thúc vòng lặp hiện tại ngay lúc break
D. Chỉ bỏ qua phần còn lại của lần lặp hiện tại
Đáp án đúng: C

Câu 79: Một async function await một Promise reject bên trong khối try và có catch tương ứng; catch nhận điều gì?
A. Một giá trị undefined và không chạy khối catch
B. Lý do reject trở thành ngoại lệ tại await
C. Một chuỗi luôn chứa tên của Promise bị lỗi
D. Toàn bộ Promise chưa settle được trả nguyên vẹn
Đáp án đúng: B

Câu 80: Một danh sách chứa giá trị NaN và sử dụng includes(NaN) để kiểm tra; kết quả sẽ như thế nào?
A. True vì includes dùng so sánh SameValueZero
B. TypeError vì NaN không phải phần tử hợp lệ
C. Undefined vì includes chỉ làm việc với chuỗi
D. False vì NaN không bằng chính nó khi so sánh
Đáp án đúng: A
