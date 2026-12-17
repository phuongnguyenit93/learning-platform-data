Với -7 // 3, kết quả được tính là gì?
A. Số -3 vì phép chia làm tròn xuống
B. Số 2 vì kết quả luôn không âm
C. Số -2 vì lấy phần nguyên hướng về 0
D. Số -1 vì chỉ lấy phần dư của phép chia
Đáp án đúng: A

Với -7 % 3 trong Python, kết quả nào đúng?
A. Số -1 vì phần dư theo dấu số bị chia
B. Số 1 vì modulo luôn không âm
C. Số -2 vì modulo luôn cùng dấu số thứ nhất
D. Số 2 vì phần dư theo dấu của số chia
Đáp án đúng: D

Giá trị bool([0]) trong Python là gì?
A. False vì phần tử duy nhất là 0
B. False vì 0 được ép bool thành False
C. True vì danh sách có một phần tử
D. True vì Python luôn ép list thành True
Đáp án đúng: C

Kết quả None is None trong Python là gì?
A. False vì None không hỗ trợ toán tử is
B. False vì is chỉ so các giá trị bên trong
C. True vì None được tự ép thành boolean
D. True vì hai vế cùng trỏ đến None
Đáp án đúng: D

Biểu thức 1 == True cho kết quả gì trong Python?
A. False vì type của hai đối số khác nhau
B. TypeError vì int không được so với bool
C. None vì Python từ chối ép kiểu tự động
D. True vì bool là một kiểu con của int
Đáp án đúng: D

Với a = [1]; b = [1], a is b thường là gì?
A. False vì hai list là hai object riêng
B. True vì list tự được intern theo giá trị
C. True vì nội dung của hai list giống hệt
D. TypeError vì không thể dùng is với list
Đáp án đúng: A

Với 2 ** 3 ** 2, Python tính ra gì?
A. Số 256 vì hai số mũ được cộng trước
B. Số 512 vì mũ kết hợp từ bên phải
C. Số 64 vì mũ kết hợp từ bên trái
D. Số 36 vì kết quả hai phép nhân bằng nhau
Đáp án đúng: B

Với 0 or 'backup', giá trị biểu thức là gì?
A. Chuỗi 'backup' vì 0 là falsy
B. None vì các toán hạng không cùng kiểu
C. True vì or chỉ trả giá trị boolean
D. Số 0 vì or ưu tiên giá trị bên trái
Đáp án đúng: A

Với s = 'python', s[1:5:2] cho kết quả gì?
A. Chuỗi 'yh' từ chỉ số 1 và 3
B. Chuỗi 'tho' từ chỉ số 2 đến 4
C. Chuỗi 'yhn' do lấy cả điểm dừng 5
D. Chuỗi 'yto' từ chỉ số 1 đến 4
Đáp án đúng: A

Với 'abba'.replace('b','x',1), chuỗi trả về là gì?
A. 'abba' vì string không thể được sửa
B. 'axba' vì chỉ thay lần xuất hiện đầu
C. 'abxa' vì thay lần xuất hiện cuối
D. 'axxa' vì thay mọi lần xuất hiện
Đáp án đúng: B

Với 'a,b,'.split(','), kết quả nào đúng?
A. List ['a,b,'] vẫn giữ dấu phân cách
B. List ['a','b',None] thêm None cuối
C. List ['a','b'] bỏ phần tử trống cuối
D. List ['a','b',''] có phần tử rỗng cuối
Đáp án đúng: D

Gọi '-'.join(['a','b','c']) được gì?
A. Chuỗi 'abc-' chèn dấu vào sau
B. List ['a-b','c'] ghép theo cặp
C. Chuỗi '-abc' chèn dấu vào trước
D. Chuỗi 'a-b-c' nối ba phần tử
Đáp án đúng: D

Trong Python 3, len('🐍') thường trả về gì?
A. Số 1 vì đây là một Unicode code point
B. Số 0 vì emoji không được tính thành ký tự
C. Số 4 vì cần bốn bytes ở định dạng UTF-8
D. Số 2 vì biểu diễn bằng hai UTF-16 units
Đáp án đúng: A

Với x = 3.14159, f'{x:.2f}' trả về gì?
A. Chuỗi '3.14' có hai chữ số sau dấu chấm
B. Chuỗi '3.1' do chỉ giữ hai chữ số
C. Chuỗi '3.142' vì lấy ba chữ số lẻ
D. Chuỗi '3.14159' vì f-string không làm tròn
Đáp án đúng: A

Gọi 'hi'.encode('utf-8') trả đối tượng kiểu nào?
A. bytearray là buffer luôn có thể sửa
B. list là tập ký tự nguyên bản
C. bytes là kết quả mã hóa chuỗi
D. str là chuỗi Unicode mới tương tự
Đáp án đúng: C

Với s='python', s[::-1] trả lại giá trị nào?
A. Chuỗi 'python' vì slice giữ hướng ban đầu
B. Chuỗi 'nohtyp' đảo thứ tự các ký tự
C. Chuỗi rỗng do bước -1 không được hỗ trợ
D. Chuỗi 'ypthon' vì chỉ đổi chỗ hai ký tự
Đáp án đúng: B

Trong vòng for ... else, khi có break thì else sẽ thế nào?
A. Chỉ chạy khi có continue trong vòng
B. Vẫn chạy sau break trong mọi trường hợp
C. Không chạy khi break kết thúc vòng lặp
D. Chạy ngay trước khi thực hiện break
Đáp án đúng: C

Trong for ... else, khi loop hết phần tử và không break thì sao?
A. Khối else bị bỏ qua vì đã hết phần tử
B. Khối else được chạy khi lặp xong
C. Chỉ chạy else nếu vòng lặp rỗng
D. Python tự sinh lỗi StopIteration
Đáp án đúng: B

Với for n in range(5), bỏ n == 2 bằng continue, tổng các số còn lại là gì?
A. Số 7 từ các phần tử 1,2,4
B. Số 8 từ các phần tử 0,1,3,4
C. Số 10 từ các phần tử 0,1,2,3,4
D. Số 6 từ các phần tử 0,1,2,3
Đáp án đúng: B

Với if []: print('A') else: print('B'), chương trình in gì?
A. In A vì list luôn là kiểu truthy
B. Không in gì vì list rỗng bị lỗi
C. In B vì list rỗng có giá trị falsy
D. In A và B do cả hai nhánh cùng chạy
Đáp án đúng: C

Với if not {}: print('yes'), kết quả nào xảy ra?
A. Không in vì dictionary rỗng truthy
B. Ném KeyError do dictionary chưa có khóa
C. In yes vì dictionary rỗng là falsy
D. In False vì toán tử not trả chuỗi
Đáp án đúng: C

Với x=3, biểu thức 1 < x < 5 có giá trị gì?
A. TypeError vì có ba toán hạng số
B. False vì chỉ thực hiện phép so sánh đầu
C. ValueError vì chuỗi so sánh không hợp lệ
D. True vì cả hai phép so sánh đều thỏa
Đáp án đúng: D

Nếu có hai vòng for lồng nhau, break ở vòng trong dừng những gì?
A. Chỉ kết thúc vòng trong đang chạy
B. Kết thúc đồng thời cả hai vòng lặp
C. Trả về khỏi function chứa hai vòng
D. Ném StopIteration ra vòng ngoài
Đáp án đúng: A

Khi chạy for x in []: ... else: print('done'), điều nào đúng?
A. Vòng for tự báo IndexError với list rỗng
B. Khối else bị bỏ qua vì list nguồn rỗng
C. Khối else vẫn chạy vì không gặp break
D. Khối else chỉ chạy nếu thân lặp đã chạy
Đáp án đúng: C

Với a=[1,2]; a.extend([3,4]), a thành gì?
A. [[1,2],[3,4]] vì nhóm thành cặp
B. [1,2,3,4] vì thêm từng phần tử
C. [1,2,[3,4]] vì thêm một list con
D. [3,4,1,2] vì chèn ở đầu
Đáp án đúng: B

Với a=[1,2,3], a.pop() trả giá trị gì?
A. Số 3 vì không truyền chỉ số cho pop
B. Số 1 vì pop mặc định lấy ở đầu
C. List [1,2] là bản sao sau khi pop
D. None vì pop chỉ sửa list tại chỗ
Đáp án đúng: A

Với a=[3,1,2]; b=sorted(a), phát biểu nào đúng?
A. b là None còn a đã được sort
B. b đã sort còn a không bị thay đổi
C. a và b đều được sort tại chỗ
D. a trở thành rỗng còn b đủ ba số
Đáp án đúng: B

Với a=[3,1,2]; r=a.sort(), r có giá trị gì?
A. [1,2,3] là mảng đã được sắp xếp
B. [3,1,2] là mảng trước khi sắp xếp
C. True vì tác vụ sort đã thành công
D. None vì sort thay đổi list tại chỗ
Đáp án đúng: D

Với a=[1,2]; b=a; b[0]=9, giá trị a[0] là gì?
A. None vì b không được phép sửa list
B. Số 1 vì phép gán b clone list a
C. Số 2 vì list tự dịch phần tử sau gán
D. Số 9 vì hai biến chỉ cùng một list
Đáp án đúng: D

Với a=[[1]]; b=a.copy(); b[0].append(2), a là gì?
A. [[2]] vì append thay thế giá trị 1
B. [1,2] vì append tự làm phẳng list
C. [[1,2]] vì list con là reference chung
D. [[1]] vì copy mặc định là deep copy
Đáp án đúng: C

Với a=[[]]*3; a[0].append(7), a sẽ là gì?
A. [[],[],[]] vì phép nhân clone sâu
B. [7,[],[]] vì append thay cả vị trí
C. [[7],[7],[7]] vì ba ô cùng list con
D. [[7],[],[]] vì ba list con độc lập
Đáp án đúng: C

Với t=([1],); t[0].append(2), điều nào đúng?
A. Tuple bị tự chuyển thành list có giá trị 1,2
B. Lời gọi append gây TypeError từ tuple bất biến
C. Tuple luôn cấm sửa các object bên trong nó
D. List con bên trong tuple đổi thành [1,2]
Đáp án đúng: D

Với d={'x':1}, d.get('y',0) trả gì?
A. Số 0 do khóa y không có và được đặt default
B. KeyError vì khóa y không có trong d
C. None do get luôn bỏ qua tham số default
D. Số 1 do lấy giá trị của khóa đầu tiên
Đáp án đúng: A

list(dict.fromkeys(['a','b','a'])) sẽ trả về gì?
A. [1,2] vì key được đổi sang index
B. ['b','a'] vì thứ tự khóa bị đảo
C. ['a','b'] với thứ tự xuất hiện ban đầu
D. ['a','b','a'] vì không bỏ giá trị lặp
Đáp án đúng: C

Với {1,2} | {2,3}, phép toán cho gì?
A. Set {1,3} là phép hiệu đối xứng
B. Set {1} là phép hiệu tập bên trái
C. Set {2} là phép giao hai tập
D. Set {1,2,3} là phép hợp hai tập
Đáp án đúng: D

Với {1,2} & {2,3}, phép toán cho gì?
A. Set {1,3} là hiệu đối xứng
B. Set {1} là hiệu của tập bên trái
C. Set {1,2,3} là phần hợp hai tập
D. Set {2} là phần giao hai tập
Đáp án đúng: D

Trong Python, biểu thức {} tạo object kiểu gì?
A. tuple rỗng vì không khai báo phần tử
B. list rỗng vì thiếu key và value
C. dict rỗng chứ không phải một set rỗng
D. set rỗng vì dùng cặp dấu ngoặc nhọn
Đáp án đúng: C

Muốn tạo một set rỗng thì dùng cách nào?
A. Ghi {} vì đây là cú pháp set rỗng
B. Gọi set() không truyền dữ liệu đầu vào
C. Gọi tuple() rồi ép ngầm thành set
D. Ghi [] vì ngoặc vuông tạo set rỗng
Đáp án đúng: B

Với d={'a':1,'b':2}, for x in d duyệt gì?
A. Các key 'a' rồi 'b' theo thứ tự chèn
B. Các value 1 rồi 2 theo thứ tự chèn
C. Các index 0 rồi 1 theo thứ tự chèn
D. Các tuple ('a',1) rồi ('b',2)
Đáp án đúng: A

Với d=dict.fromkeys(['a','b'],[]); d['a'].append(7), d['b'] là gì?
A. KeyError vì b không được thêm vào dict
B. List [] vì mỗi key có list độc lập
C. None vì append trả None làm giá trị mới
D. List [7] vì cả hai key chia sẻ một list
Đáp án đúng: D

Với def f(x, a=[]): a.append(x); return a, gọi f(1), f(2) thì lần hai trả gì?
A. [2] vì default list tạo mỗi lần gọi
B. [1,2] vì default list được dùng chung
C. TypeError vì Python cấm default là list
D. None vì append chỉ trả về None
Đáp án đúng: B

Tham số mặc định của function được đánh giá vào thời điểm nào?
A. Khi Python thoát scope của function
B. Mỗi lần function được gọi từ caller
C. Khi chạy lệnh định nghĩa function
D. Khi caller bỏ qua tất cả các tham số
Đáp án đúng: C

Với def f(x,/,y):return x+y, lời gọi nào hợp lệ?
A. f(2,x=3) vì x có thể gán hai lần
B. f(x=2,y=3) vì x là tham số keyword
C. f(y=3,x=2) vì keyword tùy thứ tự
D. f(2,y=3) vì x là tham số chỉ vị trí
Đáp án đúng: D

Với def f(**kwargs):return kwargs, f(a=1) trả gì?
A. tuple ('a',1) chứa tham số tên a
B. string 'a=1' chứa tham số tên a
C. list [('a',1)] chứa cặp tên và số
D. dict {'a':1} chứa tham số tên a
Đáp án đúng: D

Trong hàm có x += 1 và x chỉ được khai báo ở global, rủi ro gì?
A. TypeError vì x += 1 không thể dùng cho int
B. NameError vì không được đọc global từ hàm
C. UnboundLocalError vì x được xem là local
D. SyntaxError vì Python cấm toán tử +=
Đáp án đúng: C

Khi gán lại biến ở enclosing function từ closure, dùng từ khóa nào?
A. global để sửa biến của enclosing scope
B. static để giữ biến giữa các lần gọi
C. nonlocal để sửa biến của enclosing scope
D. local để gán lại biến trong closure
Đáp án đúng: C

Hàm Python không có câu return sẽ trả gì?
A. 0 vì chương trình kết thúc bình thường
B. None vì mặc định không có kết quả tường minh
C. False vì đây là giá trị trả về mặc định
D. '' vì không xây dựng được chuỗi kết quả
Đáp án đúng: B

Khai báo def f(x: int) có bắt runtime kiểm tra x là int khi gọi không?
A. Có, chuỗi số tự được đổi thành int
B. Không, annotation không tự ép hay chặn kiểu
C. Có, mọi lời gọi sai kiểu đều ném TypeError
D. Không, vì cú pháp annotation bị bỏ qua hoàn toàn
Đáp án đúng: B

Biểu thức (x*x for x in range(3)) tạo giá trị gì?
A. List chứa mọi bình phương tính sẵn
B. Tuple chứa mọi bình phương tính sẵn
C. Set chứa các bình phương khác nhau
D. Generator tạo bình phương khi được duyệt
Đáp án đúng: D

Với enumerate(['a','b'],start=1), phần tử đầu tiên là gì?
A. Tuple (1,'a') theo chỉ số bắt đầu 1
B. Tuple ('a',1) do phần tử đứng trước
C. Tuple (0,'a') theo chỉ số mặc định 0
D. String 'a' do enumerate không trả index
Đáp án đúng: A

Với list(zip([1,2],['a'])), kết quả nào đúng?
A. [(1,'a'),(2,None)] vì thêm phần tử trống
B. [(1,'a')] vì dừng ở iterator ngắn hơn
C. [(2,'a')] vì chọn phần tử cuối list
D. [(1,'a'),(2,'a')] vì tái sử dụng phần tử
Đáp án đúng: B

Với any([0,'',5]), giá trị nào trả về?
A. ValueError vì mảng có nhiều kiểu dữ liệu
B. 5 vì any trả phần tử đầu tiên truthy
C. False vì có ít nhất một phần tử falsy
D. True vì có ít nhất một phần tử truthy
Đáp án đúng: D

Với all([1,True,0]), giá trị nào trả về?
A. 0 vì all trả phần tử falsy tìm thấy
B. False vì có một giá trị falsy là 0
C. TypeError vì có bool và int cùng list
D. True vì hai phần tử đầu đều truthy
Đáp án đúng: B

Với next(iter([]),'end'), kết quả nào đúng?
A. Chuỗi 'end' được dùng làm giá trị fallback
B. StopIteration vẫn ném dù có fallback
C. List [] được trả thay giá trị iterator
D. None được dùng khi iterator không có phần tử
Đáp án đúng: A

Với a,*mid,b=[1,2,3,4], mid có giá trị nào?
A. list [2,3] gồm hai phần tử ở giữa
B. int 2 là phần tử giữa đầu tiên
C. list [1,2,3] bỏ phần tử cuối
D. tuple (2,3) gồm hai phần tử ở giữa
Đáp án đúng: A

Với sum(x for x in range(4)), kết quả nhận được là gì?
A. Số 4 vì đếm số phần tử được sinh
B. Số 6 do cộng bốn số từ 0 tới 3
C. Số 3 vì chỉ lấy phần tử cuối
D. Số 10 vì range cũng bao gồm số 4
Đáp án đúng: B

Với c=C(); c.count=5, C.count ban đầu là 0 sẽ ra sao?
A. Vẫn là 0 vì đã gán thuộc tính trên instance c
B. Ném TypeError vì instance không được gán count
C. Bị xóa vì instance che thuộc tính class
D. Thành 5 vì thuộc tính class bị đổi bởi instance
Đáp án đúng: A

Với def method(self,x), gọi obj.method(3) thì self nhận gì?
A. Số 3 được ràng buộc vào cả self và x
B. Instance obj được ràng buộc ngầm vào self
C. None do Python tự chèn giá trị rỗng
D. Class của obj được ràng buộc ngầm vào self
Đáp án đúng: B

Khi __init__ của class trả tường minh số 5, việc tạo object gặp gì?
A. Không lỗi vì return luôn bị bỏ qua
B. ValueError vì 5 không phải tên lớp
C. Object mới được tạo và trả về số 5
D. TypeError vì __init__ phải trả None
Đáp án đúng: D

Với @classmethod def create(cls), Sub.create() nhận cls là gì?
A. Class Sub được tự động truyền làm cls
B. None vì classmethod loại bỏ tham số
C. Instance Sub mới được tạo làm cls
D. Class cha cố định làm cls ở mọi lời gọi
Đáp án đúng: A

Một @staticmethod khác instance method ở điểm nào?
A. Chỉ chạy đúng một lần lúc module import
B. Không tự động nhận self hay cls khi gọi
C. Luôn tự động nhận self như instance method
D. Luôn tự động nhận cls như classmethod
Đáp án đúng: B

Với class Child(Parent), isinstance(Child(),Parent) trả gì?
A. False vì instance được tạo từ Child
B. None vì Parent chưa có đăng ký đặc biệt
C. TypeError vì isinstance không xét lớp cha
D. True vì Child là subclass của Parent
Đáp án đúng: D

Khi Child.__init__ gọi super().__init__(), điều gì thường được thực hiện?
A. Logic khởi tạo kế tiếp theo MRO của lớp
B. Đổi class của instance hiện tại thành Parent
C. Bỏ qua các phương thức của Parent hoàn toàn
D. Tạo thêm một object Parent không liên quan
Đáp án đúng: A

Khi class định nghĩa __str__, str(obj) ưu tiên phương thức nào?
A. Gọi __repr__ dù đã khai báo __str__
B. Gọi __dict__ để lấy thuộc tính dưới dạng str
C. Gọi __str__ để tạo chuỗi biểu diễn object
D. Gọi __init__ để khởi tạo lại trạng thái
Đáp án đúng: C

Khi module được import lần đầu, phần code ở top-level sẽ thế nào?
A. Chỉ chạy nếu tự gọi module.main()
B. Được chạy khi module được nạp lần đầu
C. Luôn chạy lại mỗi lần import cùng tên
D. Không chạy trừ khi class được tạo
Đáp án đúng: B

Biến __name__ là '__main__' khi nào?
A. Khi function main được gọi qua import
B. Khi file chạy như chương trình chính
C. Khi file chỉ được import từ script khác
D. Khi file nằm trong thư mục có __init__
Đáp án đúng: B

Với import math, math.sqrt(9) trả gì?
A. int 3 vì đầu vào là số nguyên
B. float 9.0 do sqrt giữ số gốc
C. TypeError vì sqrt chỉ nhận float
D. float 3.0 do sqrt trả giá trị thực
Đáp án đúng: D

Gọi int('abc') trong try với except ValueError xử lý thế nào?
A. Chạy except TypeError vì tham số là string
B. Tiếp tục try vì int trả None khi sai
C. Chạy else vì lỗi chỉ xảy ra với float
D. Chạy nhánh except ValueError do chuỗi sai
Đáp án đúng: D

Khi khối try có finally nhưng không có exception, điều gì xảy ra?
A. finally chỉ chạy khi có exception
B. finally chỉ chạy nếu try có return
C. finally vẫn được thực hiện sau try
D. finally chỉ chạy nếu có except
Đáp án đúng: C

Khi thoát with open(path) as f, điều gì xảy ra?
A. Context manager sẽ đóng file ở lúc thoát
B. File được giữ mở tới khi thoát interpreter
C. File được tự đổi tên thành biến path
D. Nội dung file bị xóa khi biến f mất
Đáp án đúng: A

json.dumps({'a':1}) trả về kiểu gì?
A. bytes chứa JSON mã hóa sẵn UTF-8
B. dict chứa bản sao các khóa và value
C. str chứa dữ liệu JSON đã được serialize
D. file handle dùng để ghi JSON xuống đĩa
Đáp án đúng: C

json.loads('{"a":1}') trong Python trả về kiểu dữ liệu nào?
A. str có nội dung giống JSON đầu vào
B. list chứa đúng một tuple khóa và value
C. dict với khóa a và giá trị số nguyên 1
D. bytes chứa dạng nhị phân của JSON
Đáp án đúng: C

Khi dùng assert để kiểm tra nghiệp vụ production, cần lưu ý điều gì?
A. Các assert có thể bị tắt khi chạy chế độ -O
B. assert tự ghi log lỗi nhưng vẫn chạy tiếp
C. assert không thể bị vô hiệu bởi các option chạy
D. assert chỉ chạy trong module được import
Đáp án đúng: A

Khi test int('abc') ném ValueError, cấu trúc nào phù hợp?
A. self.assertTrue(int('abc') is ValueError)
B. self.assertEqual(ValueError,int('abc'))
C. with self.assertRaises(ValueError): int('abc')
D. with self.assertRaises(TypeError): int('abc')
Đáp án đúng: C

Với max([],default=0), Python trả giá trị gì?
A. [] vì max sẽ giữ nguyên đầu vào
B. Số 0 là default cho sequence rỗng
C. ValueError vì sequence chưa có phần tử
D. None vì không tìm được phần tử max
Đáp án đúng: B

Hàm được yêu cầu không mutate đầu vào list; test nào phù hợp?
A. So nguồn trước và sau lời gọi của hàm
B. Chỉ kiểm tra chiều dài list kết quả
C. Chỉ kiểm tra số lần hàm được gọi
D. Chỉ kiểm tra kiểu giá trị trả về
Đáp án đúng: A

Với sum([]) không có start, kết quả là gì?
A. Số 0 là giá trị mặc định của start
B. [] vì Python giữ nguyên kiểu list
C. ValueError vì list đầu vào rỗng
D. None vì không có phần tử để cộng
Đáp án đúng: A

Trong Python, 1 / 0 gây lỗi loại nào?
A. OverflowError vì kết quả vô hạn
B. TypeError vì cả hai toán hạng là int
C. ZeroDivisionError do chia cho số 0
D. ValueError do phép chia không hợp lệ
Đáp án đúng: C

Trong test hàm nhận danh sách, vì sao nên thử input rỗng?
A. Để tăng độ dài chuỗi kết quả tối đa
B. Để tránh mọi exception trong những lần chạy
C. Để xác minh hợp đồng và các nhánh biên
D. Để giảm thời gian import tất cả module
Đáp án đúng: C

Với unittest.TestCase, assertRaises(ValueError) kiểm tra điều gì?
A. Khối bên trong tạo ra object thuộc class ValueError
B. Khối bên trong phát sinh ngoại lệ ValueError
C. Khối bên trong không hề phát sinh exception
D. Khối bên trong luôn trả về giá trị ValueError
Đáp án đúng: B
