Câu 1. Vì sao closure còn đọc được biến của hàm ngoài sau khi hàm ngoài trả về?
A. Prototype giữ bản sao biến trên hàm được trả về.
B. Closure giữ binding trong môi trường từ vựng.
C. Hoisting nâng biến cục bộ thành biến toàn cục.
D. Runtime thay binding bằng thuộc tính static của hàm.
Đáp án đúng: B

Câu 2. Hai lần gọi cùng một factory tạo closure có biến đếm riêng sẽ giữ trạng thái thế nào?
A. Hai closure dùng chung một thuộc tính prototype.
B. Mỗi lần gọi có môi trường từ vựng độc lập.
C. Biến đếm được lưu trong global object mặc định.
D. Hai closure chia sẻ biến đếm ở phạm vi module.
Đáp án đúng: B

Câu 3. Callback tạo trong vòng for dùng let giữ chỉ số riêng của từng lượt do đâu?
A. Prototype của callback lưu chỉ số từ vòng lặp.
B. Mọi callback dùng một binding let sau vòng lặp.
C. Callback đọc chỉ số mới nhất từ global scope.
D. Mỗi lượt tạo binding let riêng cho closure.
Đáp án đúng: D

Câu 4. Với vòng for dùng var tạo callback chạy sau khi lặp xong, các callback thường đọc gì?
A. Biến var trên prototype của từng callback.
B. Giá trị đầu vòng lặp do closure giữ cố định.
C. Bản sao var được tạo độc lập cho từng lượt.
D. Cùng một binding var đã mang giá trị cuối.
Đáp án đúng: D

Câu 5. Đọc biến let trước dòng khai báo trong cùng block dẫn đến điều gì?
A. TypeError vì biến chưa xác định kiểu dữ liệu.
B. ReferenceError do binding chưa khởi tạo.
C. null vì block tự gán giá trị mặc định.
D. undefined vì let được cấp giá trị từ trước.
Đáp án đúng: B

Câu 6. Trong block có khai báo let x ở sau, typeof x trước khai báo có kết quả nào?
A. Chuỗi undefined vì typeof luôn tránh lỗi tên.
B. Chuỗi object do tên x đã được hoist lên.
C. ReferenceError vì x còn trong vùng TDZ.
D. Chuỗi null do chưa gán giá trị cụ thể.
Đáp án đúng: C

Câu 7. Với const tham chiếu object thường, thao tác nào vẫn hợp lệ?
A. Gán const sang object khác, không sửa field.
B. Đổi const thành var mà không đổi đối tượng.
C. Sửa field của object, không gán lại binding.
D. Xóa binding const rồi khai báo lại tên cũ.
Đáp án đúng: C

Câu 8. Khi gọi function declaration trước dòng định nghĩa trong cùng scope phù hợp, điều gì xảy ra?
A. Luôn gặp TypeError do hàm chưa có giá trị.
B. Có thể gọi vì binding hàm đã được tạo.
C. Chỉ gọi được khi hàm không dùng tham số.
D. Chỉ gọi được sau khi đặt hàm lên prototype.
Đáp án đúng: B

Câu 9. Closure đọc binding count sau khi count bị thay đổi sẽ nhận giá trị nào?
A. Giá trị hiện tại của binding được nắm giữ.
B. Giá trị cuối được lưu ngầm trong global object.
C. Giá trị đã sao chép tại thời điểm tạo closure.
D. Giá trị mặc định được tạo từ prototype của hàm.
Đáp án đúng: A

Câu 10. Hai closure được trả từ một lần gọi factory cùng sửa biến private sẽ ra sao?
A. Biến private tự chuyển thành thuộc tính toàn cục.
B. Mỗi closure có bản sao private hoàn toàn riêng.
C. Chúng chỉ đồng bộ khi gọi Object.assign với nhau.
D. Chúng chia sẻ cùng binding private của lượt gọi.
Đáp án đúng: D

Câu 11. Khi gọi obj.run() mà run là hàm thường, this thường chỉ tới đâu?
A. Đối tượng obj đứng trước lời gọi phương thức.
B. Lexical scope nơi hàm run đã được khai báo.
C. Hàm run được lưu trong thuộc tính của obj.
D. Prototype của obj đang sở hữu method run.
Đáp án đúng: A

Câu 12. Trong strict mode, tách obj.run thành fn rồi gọi fn(), this sẽ là gì?
A. Prototype của hàm vì run được gọi độc lập.
B. obj vì method ghi nhớ object nguồn ban đầu.
C. undefined do lời gọi không có receiver cụ thể.
D. globalThis vì lời gọi hàm không có dấu chấm.
Đáp án đúng: C

Câu 13. Arrow function xác định this bằng cách nào khi thực thi?
A. Luôn tạo this là object mới trước lần gọi.
B. Lấy this từ prototype trực tiếp của arrow.
C. Dùng object ở bên trái dấu chấm lúc gọi nó.
D. Dùng this từ lexical scope khi arrow được tạo.
Đáp án đúng: D

Câu 14. Với fn.bind(objA), sau đó gọi hàm đã bind bằng call(objB), this là gì?
A. Vẫn là objA do binding đã được cố định.
B. Chuyển thành objB do call có độ ưu tiên cao.
C. Chuyển thành globalThis khi gọi qua hai lớp.
D. Thành undefined vì call không có quyền đổi this.
Đáp án đúng: A

Câu 15. Dùng new trên hàm thường đã bind this tới objA sẽ dùng this nào trong constructor?
A. undefined vì new và bind không tương thích.
B. Đối tượng objA đã được gắn bởi phép bind.
C. globalThis do bound function không có receiver.
D. Instance mới do toán tử new vừa khởi tạo.
Đáp án đúng: D

Câu 16. Điểm khác nhau về truyền tham số của call và apply là gì?
A. call chỉ nhận this, apply chỉ nhận tham số.
B. call nhận đối số rời, apply nhận array-like.
C. call nhận array-like, apply nhận đối số rời.
D. Cả hai chỉ nhận được một iterable có iterator.
Đáp án đúng: B

Câu 17. Arrow function được gán làm field của object sẽ lấy this ở đâu?
A. Receiver truyền ngầm khi gọi qua dấu chấm.
B. Object sở hữu field arrow ở mỗi lần gọi.
C. Prototype của object lúc gọi thông qua field.
D. Lexical scope khi arrow được tạo, không từ object.
Đáp án đúng: D

Câu 18. Phương thức class bị tách khỏi instance rồi gọi độc lập nhận this nào?
A. undefined nếu không bind hoặc gắn receiver.
B. Prototype của instance nơi method được khai báo.
C. Constructor function của class tương ứng.
D. Instance gốc vì class tự bind mọi method.
Đáp án đúng: A

Câu 19. Khi thuộc tính không có trên object, cơ chế đọc property tiếp tục tìm ở đâu?
A. Trong closure của hàm tạo ra object ban đầu.
B. Chỉ ở constructor trực tiếp của object đó.
C. Trên chuỗi prototype cho tới khi hết chuỗi.
D. Trong global object trước khi trả undefined.
Đáp án đúng: C

Câu 20. Với child = Object.create(parent), field riêng trên parent được child đọc thế nào?
A. Chỉ đọc được nếu parent đã Object.freeze.
B. Qua prototype chain, không phải bản sao field.
C. Chỉ đọc được khi child có cùng constructor.
D. Qua bản copy tự tạo trong object child mới.
Đáp án đúng: B

Câu 21. Object.hasOwn(obj,key) cho biết điều gì về một thuộc tính?
A. Nó là own property, kể cả không enumerable.
B. Nó có kiểu dữ liệu primitive thay vì object.
C. Nó có mặt ở object hoặc prototype bất kỳ.
D. Nó là own property có enumerable bằng true.
Đáp án đúng: A

Câu 22. Object.keys(obj) liệt kê những khóa nào trên object bình thường?
A. Các khóa string riêng được đánh dấu enumerable.
B. Mọi khóa enumerable của cả prototype chain.
C. Mọi khóa string và symbol bất kể enumerable.
D. Chỉ các khóa được định nghĩa bằng cú pháp class.
Đáp án đúng: A

Câu 23. Reflect.ownKeys(obj) trả khác Object.keys chủ yếu ở đâu?
A. Chỉ có khóa string riêng enumerable như Object.keys.
B. Có cả khóa symbol và khóa riêng không enumerable.
C. Chỉ có thuộc tính writable được gán trong object.
D. Có cả key từ prototype chain theo thứ tự kế thừa.
Đáp án đúng: B

Câu 24. Vòng for...in trên object có prototype thường duyệt loại khóa nào?
A. Các khóa symbol nằm trên cả chuỗi prototype.
B. Khóa string enumerable, kể cả khóa kế thừa.
C. Mọi khóa own string bất kể cờ enumerable.
D. Chỉ khóa numeric index của array và object.
Đáp án đúng: B

Câu 25. Object.getOwnPropertyDescriptor cung cấp gì cho một data property?
A. Tên biến trong lexical environment chứa object.
B. Một cặp getter và setter mặc định của field.
C. Giá trị cùng các cờ writable và cấu hình.
D. Tên class và danh sách method được kế thừa.
Đáp án đúng: C

Câu 26. Object.defineProperty tạo field mới chỉ khai báo value; các cờ mặc định ra sao?
A. Chỉ enumerable là true, hai cờ còn lại false.
B. writable, enumerable và configurable đều false.
C. Cả ba cờ mặc định true với data property mới.
D. Chỉ writable là true, hai cờ còn lại false.
Đáp án đúng: B

Câu 27. Object.freeze(obj) với một nested object bình thường có đặc điểm nào?
A. Chỉ cấm thêm key, các field vẫn writable.
B. Chỉ khóa prototype, vẫn có thể xóa own field.
C. Chỉ freeze nông; nested object không tự freeze.
D. Freeze đệ quy mọi object được field tham chiếu.
Đáp án đúng: C

Câu 28. Với Object.seal(obj), field cũ có writable true có thể thay đổi ra sao?
A. Vẫn sửa giá trị, nhưng không xóa được field.
B. Chỉ xóa được field nhưng không được gán giá trị.
C. Chỉ sửa được qua setter có sẵn ở prototype.
D. Không thể sửa vì seal biến tất cả thành readonly.
Đáp án đúng: A

Câu 29. Object.assign(target,source) xử lý own getter enumerable trên source thế nào?
A. Bỏ qua getter và chỉ sao chép data property.
B. Đọc getter và gán giá trị nhận được sang target.
C. Đọc prototype của source rồi gắn vào target.
D. Sao chép nguyên accessor descriptor vào target.
Đáp án đúng: B

Câu 30. Khi dùng object spread sao chép own getter enumerable, field trên bản sao thường là gì?
A. Accessor readonly chỉ được kế thừa qua prototype.
B. Property không enumerable được tạo thay thế.
C. Data property với giá trị đã đọc từ getter.
D. Getter descriptor được giữ nguyên ở bản sao.
Đáp án đúng: C

Câu 31. Toán tử in khác Object.hasOwn khi key nằm trên prototype thế nào?
A. in chỉ xét field writable trên object hiện tại.
B. in chỉ kiểm tra thuộc tính có accessor setter.
C. in chỉ nhận biết field riêng có enumerable true.
D. in vẫn nhận biết thuộc tính kế thừa đó.
Đáp án đúng: D

Câu 32. Với object có key Symbol, Object.keys và for...in sẽ xử lý key đó ra sao?
A. Cả hai luôn liệt kê Symbol sau string key.
B. Cả hai không liệt kê key kiểu Symbol.
C. Chỉ Object.keys liệt kê Symbol là own key.
D. Chỉ for...in liệt kê Symbol nếu enumerable.
Đáp án đúng: B

Câu 33. Object.create(null) hữu ích cho dictionary vì tính chất nào?
A. Không kế thừa các method từ Object.prototype.
B. Tất cả field được tự gán thành unique Symbol.
C. Mọi key tự động readonly và không thể xóa.
D. Mọi phép lookup đều bỏ qua own property.
Đáp án đúng: A

Câu 34. Trên array, for...of và for...in thường khác nhau ở điều gì?
A. Cả hai đọc value theo hai thứ tự trái ngược.
B. Cả hai chỉ duyệt own field không enumerable.
C. for...of đọc value; for...in duyệt tên khóa.
D. for...of duyệt key; for...in đọc value.
Đáp án đúng: C

Câu 35. Một object muốn trực tiếp dùng trong for...of phải cung cấp gì?
A. valueOf trả value được tăng qua từng lần lặp.
B. Symbol.toStringTag trả tên của từng phần tử.
C. toJSON trả array chứa tất cả phần tử ban đầu.
D. Symbol.iterator trả iterator có phương thức next.
Đáp án đúng: D

Câu 36. Hàm next của iterator tùy biến trả đối tượng có cấu trúc gì?
A. Có key cùng cờ enumerable của phần tử.
B. Có Promise trả về primitive cho mỗi lần gọi.
C. Có mảng hai phần tử gồm key và value.
D. Có value và cờ done cho trạng thái lặp.
Đáp án đúng: D

Câu 37. Phần thân generator function bắt đầu thực thi ở thời điểm nào?
A. Ngay lúc hàm generator được gọi để tạo iterator.
B. Khi iterator được tiến lần đầu bằng next.
C. Khi prototype của iterator được đọc lần đầu.
D. Chỉ sau khi iterator được gọi phương thức return.
Đáp án đúng: B

Câu 38. Lệnh yield trong generator ảnh hưởng luồng thực thi thế nào?
A. Tạm dừng rồi tiếp tục khi iterator được tiến.
B. Kết thúc ngay generator như lệnh return.
C. Tạo một thread chạy phần thân generator còn lại.
D. Tự động tiến mọi iterator khác đang hoạt động.
Đáp án đúng: A

Câu 39. Nếu break sớm khỏi for...of và iterator có return, chuyện gì xảy ra?
A. Iterator.next tiếp tục tới khi done bằng true.
B. Iterator.return chỉ được gọi sau khi đọc hết.
C. Iterator.return được gọi khi thoát vòng lặp sớm.
D. Symbol.iterator được gọi lại trước khi break.
Đáp án đúng: C

Câu 40. Với array spread trên object iterable tùy biến, các giá trị đến từ đâu?
A. Iterator do Symbol.iterator của object cung cấp.
B. Các key enumerable lấy ra bằng vòng for...in.
C. Các own value được Object.values tự duyệt.
D. Các descriptor được liệt kê bởi Reflect.ownKeys.
Đáp án đúng: A

Câu 41. Giao thức lặp bất đồng bộ trực tiếp cho for await...of sử dụng gì?
A. Symbol.iterator bắt buộc trả trước một array.
B. Symbol.toPrimitive trả Promise cho mỗi item.
C. Symbol.asyncIterator trả về async iterator.
D. Symbol.hasInstance nhận biết kiểu AsyncIterator.
Đáp án đúng: C

Câu 42. Proxy với get trap can thiệp loại thao tác nào của proxy?
A. Chỉ lấy giá trị từ iterator.next của mảng.
B. Chỉ tạo instance mới bằng toán tử new.
C. Thao tác đọc thuộc tính thông qua receiver.
D. Chỉ đóng băng object bằng Object.freeze.
Đáp án đúng: C

Câu 43. Reflect.get(target,key,receiver) giúp get trap xử lý getter kế thừa thế nào?
A. Giữ đúng receiver làm this khi getter được gọi.
B. Buộc getter luôn dùng this là target ban đầu.
C. Bỏ qua prototype để chỉ tìm field riêng.
D. Sao chép getter thành data property trên target.
Đáp án đúng: A

Câu 44. Trong strict mode, set trap của Proxy trả false khi gán field dẫn đến gì?
A. Phép gán lập tức gọi get trap để xác minh.
B. Phép gán tự tạo field trên target không báo lỗi.
C. Phép gán ném TypeError do trap báo thất bại.
D. Phép gán trả null và vẫn sửa field trên proxy.
Đáp án đúng: C

Câu 45. Trong ownKeys trap của Proxy, các key own non-configurable phải ra sao?
A. Chỉ cần hiện nếu target đã bị freeze.
B. Có thể ẩn nếu enumerable của key là false.
C. Chỉ cần hiện nếu key thuộc kiểu string.
D. Phải nằm trong danh sách key trap trả về.
Đáp án đúng: D

Câu 46. Reflect.set(target,key,value) có kiểu kết quả nào theo giao thức?
A. Trả descriptor của field sau khi gán value.
B. Trả giá trị cũ lưu trong trường key trước đó.
C. Luôn trả về target bất kể thành công hay lỗi.
D. Trả boolean báo thao tác gán thành công hay không.
Đáp án đúng: D

Câu 47. Toán tử in trên Proxy có thể được can thiệp bằng trap nào?
A. Trap has kiểm soát phép kiểm tra tồn tại.
B. Trap ownKeys chỉ kiểm tra một key cụ thể.
C. Trap get kiểm soát mọi kiểm tra tồn tại.
D. Trap apply xử lý khi key có kiểu function.
Đáp án đúng: A

Câu 48. Với Proxy get của own data property không configurable và không writable, quy tắc nào đúng?
A. Trap luôn phải trả undefined cho field đó.
B. Trap phải trả chính giá trị cố định trên target.
C. Trap có thể trả tùy ý để override property.
D. Trap bắt buộc ném lỗi với mọi phép đọc field.
Đáp án đúng: B

Câu 49. WeakMap có key là object khác Map đáng kể về lưu giữ bộ nhớ ra sao?
A. WeakMap không giữ mạnh key để ngăn thu gom.
B. WeakMap tự clone object trước khi làm key.
C. WeakMap hỗ trợ for...of liệt kê toàn bộ key.
D. WeakMap luôn giữ key sống tới khi gọi clear.
Đáp án đúng: A

Câu 50. Một object còn nằm làm key trong Map toàn cục có thể ảnh hưởng GC thế nào?
A. Map giữ weak reference khi value là undefined.
B. Map giữ mạnh key nên object vẫn có thể tồn tại.
C. Map đổi mọi object key thành primitive string.
D. Object luôn được thu gom dù Map còn giữ key.
Đáp án đúng: B

Câu 51. WeakRef.deref() có thể trả gì sau khi đối tượng đích bị thu gom?
A. Promise chờ object được phục hồi vào heap.
B. Một object rỗng làm bản thay thế cho đích.
C. ReferenceError ngay khi garbage collector chạy.
D. undefined khi đối tượng đích không còn tồn tại.
Đáp án đúng: D

Câu 52. FinalizationRegistry không phù hợp làm cơ chế cleanup bắt buộc vì sao?
A. Callback chạy đồng bộ trước mọi lần cấp phát.
B. Callback chỉ chạy khi còn strong reference.
C. Callback luôn chạy ngay khi xóa property đích.
D. Callback không được bảo đảm chạy đúng hạn.
Đáp án đúng: D

Câu 53. Listener gắn trên window giữ closure tham chiếu DOM node đã tháo có nguy cơ gì?
A. Closure tự hủy theo DOM node dù gắn trên window.
B. Node chắc chắn được thu gom ngay sau remove.
C. Node bị giữ sống nếu listener không được gỡ.
D. Listener tự chuyển WeakRef khi node biến mất.
Đáp án đúng: C

Câu 54. Một setInterval giữ closure tới object lớn sau khi màn hình đã đóng gây gì?
A. Timer có thể giữ object và gây rò bộ nhớ.
B. setInterval chỉ giữ số ID mà không giữ callback.
C. Object chắc chắn được GC vì đã ẩn giao diện.
D. Closure bị xóa sau chu kỳ timer đầu tiên.
Đáp án đúng: A
