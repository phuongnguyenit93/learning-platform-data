1. Đội thư viện muốn đối tượng in ra biểu diễn có ích cho người debug bằng repr(obj), còn giao diện dùng str(obj); hook nào phục vụ repr trực tiếp?
A. __str__ tạo biểu diễn khi gọi repr
B. __format__ thay thế repr trong debugger
C. __bytes__ tạo chuỗi repr ở runtime
D. __repr__ tạo biểu diễn debug cho object
Đáp án đúng: D

2. Một kiểu có __repr__ nhưng không có __str__; lúc gọi str(instance) Python thường lấy biểu diễn dự phòng từ đâu?
A. str gọi __format__ với ký hiệu định dạng
B. str dùng __repr__ như phương án mặc định
C. str báo TypeError nếu thiếu method __str__
D. str chỉ sử dụng object.__class__.__name__
Đáp án đúng: B

3. Một class không định nghĩa __bool__ và có __len__ trả 0; kiểm tra bool(instance) cho kết quả nào theo giao thức truthiness?
A. Thiếu __bool__ luôn phát sinh TypeError
B. __iter__ rỗng khiến giá trị là False
C. Không có __bool__ nên kết quả là True
D. __len__ bằng 0 khiến giá trị là False
Đáp án đúng: D

4. Một lớp custom __len__ vô tình trả -1 từ bộ đếm lỗi; khi gọi len(instance), Python phản ứng thế nào với giá trị độ dài đó?
A. len raise ValueError khi độ dài âm
B. len tự chuyển kết quả thành trị tuyệt đối
C. len trả số âm nguyên vẹn cho người gọi
D. len tự thay mọi số âm bằng giá trị 0
Đáp án đúng: A

5. Phép so sánh == gặp kiểu đối số mà implementation __eq__ không xử lý; nên trả gì để Python có thể thử phép phản chiếu?
A. Trả None để hệ thống thử method __ne__
B. Raise StopIteration để thử toán hạng kia
C. Trả False để Python luôn thử phía đối diện
D. Trả NotImplemented để thử phía đối diện
Đáp án đúng: D

6. Lớp triển khai __eq__ theo giá trị nhưng không định nghĩa __hash__; khi thêm instance vào set trong Python 3, tình trạng nào xảy ra?
A. Hash tính từ tuple các key của __dict__
B. Hash dùng id object mà không phụ thuộc __eq__
C. Hash tự sinh từ các trường instance
D. Instance unhashable vì __hash__ bị vô hiệu
Đáp án đúng: D

7. Một collection có __iter__ nhưng thiếu __contains__; trong phép kiểm tra x in collection, Python có thể làm gì?
A. Gọi __hash__ để so sánh các phần tử
B. Đọc __dict__ để kiểm tra key tên x
C. Duyệt iterator để tìm phần tử x
D. Ném lỗi vì bắt buộc có __contains__
Đáp án đúng: C

8. Một class Config cho phép tạo instance rồi gọi instance(path) như gọi hàm; method đặc biệt nào biến instance thành callable?
A. __enter__ hỗ trợ cú pháp gọi instance(...)
B. __iter__ hỗ trợ cú pháp gọi instance(...)
C. __new__ hỗ trợ cú pháp gọi instance(...)
D. __call__ hỗ trợ cú pháp gọi instance(...)
Đáp án đúng: D

9. Một object dùng cơ chế thuộc tính dự phòng chỉ khi tìm tên thường thất bại; phương thức nào nhận những tên không tìm thấy?
A. __dir__ trả giá trị dự phòng cho thuộc tính
B. __getattribute__ chỉ đọc tên không tồn tại
C. __getattr__ xử lý tên sau tra cứu thất bại
D. __setattr__ trả giá trị mặc định khi đọc
Đáp án đúng: C

10. Một class cần ghi lại mọi thao tác đọc thuộc tính instance, kể cả thuộc tính đã có trong __dict__; hook nào can thiệp từ đầu?
A. __getattr__ được gọi trước mỗi lần đọc
B. __dir__ được gọi với mọi thuộc tính
C. __setattr__ kiểm soát thao tác đọc object
D. __getattribute__ xử lý mọi lần đọc
Đáp án đúng: D

11. Trong override __setattr__, việc gán self.x = v gây vòng gọi lặp vô hạn; cách nào ghi vào instance mà tránh lặp hook tự định nghĩa?
A. Gọi object.__getattribute__ để ghi x
B. Gọi getattr(self,"x") rồi thay giá trị
C. Gọi object.__setattr__ để gán
D. Gọi self.__setattr__ thêm một lần nữa
Đáp án đúng: C

12. Class dùng __slots__ = ("name", "age") và không kế thừa __dict__; khi gán city cho instance, hiện tượng nào phù hợp?
A. Thuộc tính city được đưa vào dict của class
B. Python thêm city vào __slots__ ở runtime
C. Python tự cấp phát __dict__ khi có city
D. Không có slot cho city nên gán bị từ chối
Đáp án đúng: D

13. Một class chỉ khai báo __slots__ và weakref.ref(instance) thất bại; cần điều chỉnh slot thế nào để hỗ trợ tham chiếu yếu?
A. Thêm __weakref__ vào __slots__
B. Khai báo __repr__ trong __slots__
C. Khai báo __bool__ trong __slots__
D. Khai báo __init__ trong __slots__
Đáp án đúng: A

14. Lớp override __new__ và trả về object không phải instance của lớp đang gọi; điều gì xảy ra với __init__ của chính lớp đó?
A. __init__ tự đổi kiểu object thành class gốc
B. __init__ không được gọi cho kiểu khác
C. __init__ chạy lại cho object được trả về
D. __init__ luôn chạy sau mọi kết quả __new__
Đáp án đúng: B

15. Trong hệ đa kế thừa, các method dùng super() để hợp tác; quy tắc nào quyết định phương thức kế tiếp được gọi?
A. super gọi toàn bộ base theo thứ tự song song
B. super tra cứu theo MRO của kiểu hiện hành
C. super luôn gọi lớp cha đứng đầu danh sách
D. super bỏ qua base có method trùng tên
Đáp án đúng: B

16. Kiểu Number custom phép cộng với int ở bên phải nhưng phải hỗ trợ khi đứng bên phải của toán hạng khác; method nào hỗ trợ reflected addition?
A. __iadd__ xử lý phép cộng ở vế phải
B. __matmul__ xử lý phép cộng phản chiếu
C. __radd__ xử lý phép cộng ở vế phải
D. __eq__ xử lý phép cộng phản chiếu
Đáp án đúng: C

17. Biểu thức a += b trên kiểu có __iadd__ được thực hiện; nếu __iadd__ không hỗ trợ, Python sẽ xem xét hành vi nào tiếp theo?
A. Gọi __add__ mà bỏ qua __iadd__
B. Không thể dùng toán tử += với class
C. Thử __iadd__ trước cộng thông thường
D. Thử __radd__ trước rồi gọi __iadd__
Đáp án đúng: C

18. Class được khớp bằng positional pattern trong câu lệnh match; muốn đặt thứ tự tên thuộc tính cần khớp, nên khai báo gì?
A. __match_args__ đặt tên field vị trí
B. __bases__ quyết định tên và vị trí field
C. __annotations__ quyết định vị trí runtime
D. __slots__ bắt buộc định thứ tự mẫu
Đáp án đúng: A

19. Một class Collection tự cài giao thức iterable để dùng trong for, thay vì dựa vào sequence fallback; phương thức nào phải trả iterator hợp lệ?
A. __next__ trả danh sách các phần tử
B. __iter__ trả iterator cho đối tượng chứa
C. __contains__ trả iterator mới mỗi lượt
D. __len__ tạo iterator để sử dụng trong for
Đáp án đúng: B

20. Một class GenericConfig hỗ trợ cú pháp GenericConfig[int] nhằm chọn loại tham số trên class object; hook chuyên biệt nào xử lý subscript này?
A. __getattr__ của instance xử lý class
B. __iter__ của instance xử lý class
C. __class_getitem__ hỗ trợ GenericConfig[int]
D. __getitem__ của instance xử lý class
Đáp án đúng: C

21. Trong lúc import module có khai báo @log phía trên hàm def run, dù run chưa được gọi, decorator được áp vào hàm ở thời điểm nào?
A. Decorator chạy khi hàm bị garbage collect
B. Decorator được áp dụng lúc tạo hàm
C. Decorator chỉ áp khi run gọi lần đầu
D. Decorator đợi sau khi module chạy hết
Đáp án đúng: B

22. Một wrapper trong decorator làm mất tên hàm và docstring khi introspection; helper nào sao chép metadata chuẩn từ hàm gốc?
A. functools.partial tự chuyển metadata hàm gốc
B. inspect.getsource sao chép metadata vào wrapper
C. types.MethodType tự chuyển metadata của wrapper
D. functools.wraps hỗ trợ giữ metadata hàm gốc
Đáp án đúng: D

23. Hàm có @outer trên @inner, và cả hai là decorator nhận hàm rồi trả hàm; thứ tự trang trí nào tương đương với cú pháp đó?
A. Kết quả tương đương outer(func, inner)
B. Kết quả tương đương inner(func, outer)
C. Dạng áp dụng outer(inner(func))
D. Kết quả tương đương inner(outer(func))
Đáp án đúng: C

24. Một nhóm muốn dùng @retry(3) để gắn số lần thử lại vào decorator trước khi bọc hàm; dạng cấu trúc nào phù hợp nhất?
A. Một class bắt buộc chỉ có __exit__
B. Factory trả decorator theo cấu hình
C. Một callback chỉ nhận giá trị trả về
D. Một generator dùng return thay yield
Đáp án đúng: B

25. Closure của decorator muốn tăng biến count ở hàm bao ngoài mà không sinh biến local mới; từ khóa nào cho phép gán như vậy?
A. global chỉ truy cập binding của hàm gần nhất
B. static tạo một biến cấp instance tự động
C. nonlocal truy cập binding ở enclosing scope
D. yield chuyển count thành biến local mới
Đáp án đúng: C

26. Vòng for tạo nhiều callback lambda cùng dùng biến i trong enclosing scope; lúc gọi sau vòng lặp, nguyên nhân nào làm chúng đọc giá trị cuối?
A. Python cấm callback tham chiếu biến ngoài
B. Vòng for tự tạo một bản sao i ở mỗi lượt
C. Lambda luôn thực thi ngay khi định nghĩa
D. Closure tra cứu binding khi hàm được gọi
Đáp án đúng: D

27. Một hàm thuần thường nhận cùng tham số hashable nhiều lần và cần cache kết quả theo LRU, cùng cache_info để theo dõi; decorator nào phù hợp?
A. functools.lru_cache nhớ kết quả theo args
B. functools.singledispatch cache mọi kết quả
C. functools.wraps lưu kết quả theo tham số
D. functools.partial lưu kết quả theo tham số
Đáp án đúng: A

28. Một hàm tổng quát chọn xử lý theo kiểu runtime của đối số đầu tiên nhưng vẫn giữ một điểm gọi chung; công cụ nào dành cho dispatch đó?
A. functools.singledispatch dựa kiểu đầu
B. functools.lru_cache chọn theo kiểu đầu
C. functools.wraps chọn theo kiểu đầu
D. functools.partial chọn theo kiểu đầu
Đáp án đúng: A

29. Method được đánh dấu singledispatchmethod trong class để xử lý nhiều kiểu payload; kiểu đối số nào thường được xét khi chọn implementation?
A. Kiểu của giá trị trả về quyết định method
B. Đối số đầu tiên không phải self hoặc cls
C. Tên biến truyền vào quyết định register
D. Kiểu của self được xét trước payload
Đáp án đúng: B

30. Một wrapper dùng functools.wraps và introspection muốn tìm callable được trang trí bên dưới; thuộc tính nào được gắn vào wrapper?
A. __wrapped__ tham chiếu callable được bọc
B. __qualname__ tham chiếu callable gốc
C. __closure__ luôn chứa callable được bọc
D. __defaults__ lưu callable gốc của wrapper
Đáp án đúng: A

31. Một decorator được biểu diễn bằng instance của class giữ số lần gọi và tự định nghĩa __call__; nhờ cơ chế nào instance vẫn bọc được hàm?
A. Instance phải kế thừa trực tiếp class function
B. Instance callable giữ trạng thái riêng
C. Instance không thể lưu trạng thái qua lần gọi
D. Instance được gọi khi garbage collector chạy
Đáp án đúng: B

32. Một decorator bắt exception của hàm được bọc rồi trả None, khiến người gọi nhầm lỗi thành dữ liệu hợp lệ; vấn đề kỹ thuật cốt lõi là gì?
A. Wrapper tự giữ traceback đầy đủ khi trả None
B. Wrapper chỉ thay đổi cách định dạng exception
C. Wrapper đã thay đổi hợp đồng lỗi của hàm gốc
D. Wrapper chỉ thay đổi __name__ của hàm gốc
Đáp án đúng: C

33. Với iterator tự tạo, mỗi lời gọi next(obj) cần trả phần tử tiếp hoặc báo hết dãy; phương thức nào được protocol dùng để lấy bước tiếp?
A. __next__ trả item hoặc StopIteration
B. __contains__ lấy phần tử ở vị trí hiện tại
C. __iter__ tự trả phần tử ở mỗi lần next
D. __len__ trả từng phần tử rồi giảm dần
Đáp án đúng: A

34. Iterator triển khai __next__ và muốn iter(iterator) hợp lệ đúng giao thức; __iter__ của chính iterator thông thường trả gì?
A. __iter__ tạo một list mới mỗi lần
B. __iter__ thường trả chính self
C. __iter__ trả số phần tử còn lại
D. __iter__ trả bản sao tuple phần tử
Đáp án đúng: B

35. Một collection cần cho phép duyệt hai vòng for liên tiếp bắt đầu từ dữ liệu gốc, khác với iterator dùng một lần; thiết kế nào phù hợp?
A. __next__ của collection luôn reset
B. __iter__ trả list thay cho iterator
C. __iter__ tạo iterator mới mỗi lượt
D. __iter__ trả iterator đã duyệt hết
Đáp án đúng: C

36. Khi gọi hàm có yield để nhận generator object, phần code nằm trong thân hàm bắt đầu chạy khi nào theo cơ chế thực thi lazy?
A. Khi generator được thu gom bộ nhớ
B. Ngay lúc tạo generator object từ hàm
C. Khi một thread mới được runtime tạo
D. Khi generator được advance lần đầu
Đáp án đúng: D

37. Generator mới tạo chưa thực thi đến yield đầu, caller cần khởi động bằng send; giá trị nào được phép gửi khi này?
A. send(1) được phép dùng trước yield đầu
B. send(False) tương đương send(None) lúc đầu
C. send("") tương đương send(None) lúc đầu
D. send(None) được phép dùng để khởi động
Đáp án đúng: D

38. Generator đang dừng tại x = yield item, sau đó caller thực hiện send(7); biểu thức yield cung cấp giá trị nào cho x?
A. Giá trị 7 trả về từ biểu thức yield
B. Biến x không thể nhận dữ liệu từ send
C. Giá trị 7 là chỉ số phần tử tiếp theo
D. Biến x luôn nhận lại item vừa phát ra
Đáp án đúng: A

39. Generator cha muốn phát các phần tử từ một iterator con và chuyển tiếp các thao tác send hoặc throw khi phù hợp; cú pháp nào được thiết kế để ủy quyền?
A. yield from iterable chuyển quyền cho con
B. for element in iterable rồi return element
C. yield iterable phát từng phần tử của iterable
D. return iterable tự phát mọi phần tử từ con
Đáp án đúng: A

40. Generator con có return "done", generator cha viết result = yield from child(); sau khi con kết thúc, result nhận kết quả từ đâu?
A. Phần tử yield cuối được truyền vào result
B. Biến result luôn có giá trị None khi xong
C. Biến result nhận generator object của child
D. StopIteration.value giữ return của con
Đáp án đúng: D

41. Một generator bên trong tự raise StopIteration và kết thúc bằng RuntimeError thay vì dừng vòng lặp bình thường; cơ chế nào gây chuyển đổi này?
A. PEP 479 đổi StopIteration thành RuntimeError
B. with tự đổi mọi exception thành RuntimeError
C. return trong generator bị cấm hoàn toàn
D. asyncio đổi StopIteration thành TimeoutError
Đáp án đúng: A

42. Caller gọi generator.close() trên một generator đang tạm dừng ở yield; exception điều khiển nào được đưa vào nó để chạy xử lý kết thúc?
A. SystemExit được ném vào toàn chương trình
B. StopAsyncIteration được ném vào generator
C. GeneratorExit phát khi close generator
D. KeyboardInterrupt được ném vào generator
Đáp án đúng: C

43. Generator dùng try/finally quanh thao tác giữ tài nguyên và consumer dừng duyệt sớm; cách nào giúp đảm bảo cleanup không phụ thuộc thời điểm GC?
A. Chờ GC để finally chạy đúng thời hạn
B. Đóng generator để chạy phần finally
C. Gọi repr(generator) để kích hoạt finally
D. Gọi len(generator) để thực thi cleanup
Đáp án đúng: B

44. Một hàm read_chunk không nhận tham số và trả b"" khi hết dữ liệu; cách tạo iterator nào gọi hàm liên tiếp cho đến sentinel này?
A. iter(read_chunk) hiểu giá trị b"" là EOF
B. next(read_chunk, b"") tạo iterator mới
C. iter([read_chunk, b""]) tự gọi hàm
D. iter(read_chunk, b"") dừng tại sentinel
Đáp án đúng: D

45. Hai consumer dùng itertools.tee trên cùng iterator nguồn, nhưng một consumer chậm hơn rất xa consumer kia; chi phí nào có thể tăng?
A. tee giữ buffer cho consumer chậm
B. tee tự bỏ bản ghi của consumer chậm
C. tee sẽ gọi lại nguồn từ đầu cho cả hai
D. tee luôn sao chép toàn nguồn ngay khi gọi
Đáp án đúng: A

46. Khi tạo generator expression dùng phép biến đổi có side effect trên mỗi item nhưng chưa duyệt nó, chuyện gì xảy ra với phép biến đổi đó?
A. Phép biến đổi chạy ngay khi tạo expression
B. Expression tạo sẵn list của các bản ghi
C. Side effect tự bị loại bỏ khỏi expression
D. Xử lý trì hoãn đến lúc duyệt iterator
Đáp án đúng: D

47. Một generator đã được duyệt hết bằng for và tiếp tục dùng lại trong for khác, hành vi nào thường xảy ra ở vòng lặp thứ hai?
A. Generator tự sao chép khi bắt đầu for
B. Generator tự nhớ kết quả đã được yield
C. Vòng lặp sau rỗng vì iterator đã kiệt
D. Generator tự reset về yield đầu tiên
Đáp án đúng: C

48. Lời gọi enumerate(records, start=5) tạo các cặp chỉ số và phần tử khi duyệt dữ liệu; các cặp thường bắt đầu với thành phần nào?
A. Độ dài còn lại và phần tử tiếp theo
B. Chỉ số luôn bắt đầu từ 0 bất kể start
C. Chỉ số bắt đầu từ 5 và giá trị
D. Giá trị hash của phần tử và vị trí
Đáp án đúng: C

49. Một kiểu sequence muốn định nghĩa cách duyệt đảo riêng khi dùng reversed(obj) mà không dựa vào index fallback; hook nào phù hợp?
A. __reversed__ cung cấp iterator đảo
B. __contains__ trả vị trí các item đảo
C. __getitem__ bị vô hiệu khi gọi reversed
D. __len__ tự lặp và phát phần tử đảo
Đáp án đúng: A

50. Async iterator được dùng trong async for và cần báo rằng không còn phần tử để lấy; exception nào là tín hiệu chuẩn cho giao thức này?
A. StopAsyncIteration báo hết async iterator
B. GeneratorExit báo hoàn thành async iterator
C. EOFError là tín hiệu của async for
D. StopIteration báo kết thúc mọi async iterator
Đáp án đúng: A

51. Một hàm async def chứa yield trong thân hàm, caller gọi hàm rồi muốn tiêu thụ từng giá trị theo thời gian; kết quả là loại nào?
A. Context manager chỉ dùng with bình thường
B. Async generator tiêu thụ bằng async for
C. Coroutine thông thường await ra list
D. Iterator đồng bộ đọc bằng next trực tiếp
Đáp án đúng: B

52. Một context manager trả file object từ __enter__ rồi được dùng trong with manager as f; giá trị f thực tế được gán từ đâu?
A. Giá trị trả về của __exit__ được gán vào f
B. Chính manager luôn được gán dù __enter__ trả gì
C. Giá trị trả về của __enter__ được gán vào f
D. None luôn được gán trước khi thoát block
Đáp án đúng: C

53. Khi body của with phát exception và __exit__ xử lý nó rồi trả một giá trị truthy, Python có thể thực hiện hành động nào?
A. Body của with tự động được gọi lại lần nữa
B. __exit__ truthy có thể suppress exception
C. Exception được chuyển thành giá trị của with
D. __exit__ truthy sẽ raise lại cùng exception
Đáp án đúng: B

54. Context manager muốn exception trong body tiếp tục lan truyền vì nó không xử lý lỗi; __exit__ nên trả giá trị nào trong trường hợp đó?
A. Trả self để runtime báo chưa xử lý lỗi
B. False hoặc None để lỗi tiếp tục lan truyền
C. Trả True để Python tự raise lại lỗi
D. Trả object exception thay cho giá trị bool
Đáp án đúng: B

55. Một hàm generator có @contextlib.contextmanager và thực thi setup, yield tài nguyên, rồi cleanup; số lần yield hợp lệ trong một lần dùng with là bao nhiêu?
A. Generator phải yield đúng một lần trong một with
B. Generator phải yield hai lần cho enter và exit
C. Generator không được yield khi dùng contextmanager
D. Generator phải yield sau từng bước cleanup
Đáp án đúng: A

56. Với contextmanager dựa trên generator, nếu body của with ném exception khi generator đang dừng ở yield thì exception được truyền thế nào?
A. Generator tự được chạy lại từ lúc đầu
B. Exception throw vào generator tại yield
C. Exception chỉ được lưu trong biến global
D. Exception biến thành None được gửi bằng send
Đáp án đúng: B

57. Một hàm phải mở số lượng tệp chỉ biết lúc runtime và đóng chúng ngược thứ tự khi ra khỏi block, công cụ nào hỗ trợ quản lý cleanup động?
A. itertools.chain quản lý trạng thái các file
B. contextlib.suppress tạo stack cleanup FIFO
C. functools.partial quản lý close khi ra with
D. contextlib.ExitStack dọn theo LIFO
Đáp án đúng: D

58. Một hàm bất đồng bộ muốn dùng async setup và cleanup trong async with theo khuôn generator; decorator nào giúp tạo context manager phù hợp?
A. contextlib.contextmanager tự động await cleanup
B. asynccontextmanager cho async with
C. contextlib.suppress chuyển with thành async with
D. functools.wraps tạo được async context
Đáp án đúng: B

59. Một iterator có phương thức close nhưng không triển khai __enter__/__exit__, người gọi muốn bảo đảm close lúc ra khỏi with; helper nào phù hợp?
A. contextlib.suppress luôn gọi close
B. contextlib.closing gọi close lúc thoát
C. itertools.tee tự đóng iterator khi kết thúc
D. contextlib.nullcontext luôn gọi close
Đáp án đúng: B

60. Một with đang giữ tài nguyên gặp ValueError, rồi __exit__ trả False sau khi cleanup; kết quả nào là đúng đối với exception gốc?
A. ValueError tiếp tục được ném sau __exit__
B. __enter__ tự chạy lại để thử body lần nữa
C. __exit__ bị bỏ qua ngay khi body ném lỗi
D. ValueError bị suppress vì đã chạy cleanup
Đáp án đúng: A

61. Một async context manager chỉ định nghĩa __aenter__/__aexit__, caller lại dùng with thường thay cho async with; vì sao giao thức không khớp?
A. with thường tự await __aenter__ và __aexit__
B. with cần __enter__ và __exit__ đồng bộ
C. with thường tự chuyển manager sang generator
D. with thường bỏ qua các hook quản lý resource
Đáp án đúng: B

62. Hàm có khai báo tham số x: int và return type str nhưng caller truyền giá trị khác kiểu; Python mặc định xử lý chú thích kiểu khi thực thi thế nào?
A. Annotation không tự kiểm tra kiểu
B. Annotation ép kiểu đầu vào tự động
C. Annotation bỏ qua body khi bị sai kiểu
D. Annotation luôn buộc raise TypeError
Đáp án đúng: A

63. Một class có đầy đủ method read theo typing.Protocol nhưng không khai báo kế thừa Protocol; công cụ kiểm tra kiểu tĩnh dựa vào cơ chế gì để chấp nhận class?
A. Runtime bắt buộc biến class thành Protocol
B. Structural typing xét các thành viên phù hợp
C. Nominal typing bắt buộc subclass của Protocol
D. Metaclass tự thêm Protocol vào bases
Đáp án đúng: B

64. Một Protocol được đánh dấu @runtime_checkable rồi dùng isinstance trên object; hạn chế quan trọng của phép kiểm tra đó là gì?
A. Kiểm tra mọi kiểu tham số và kiểu trả về
B. Gọi thử method để xác minh hành vi cụ thể
C. Xét sự hiện diện member, không xét đủ chữ ký
D. Tự bảo đảm không có exception từ method
Đáp án đúng: C

65. Payload mô tả bằng TypedDict có các key bắt buộc và tùy chọn; khi tạo giá trị runtime từ kiểu đó, kiểu đối tượng nền vẫn là gì?
A. TypedDict là dict thông thường ở runtime
B. TypedDict là tuple của các key được khai báo
C. TypedDict là Protocol object khi chạy
D. TypedDict là instance tách biệt khỏi dict
Đáp án đúng: A

66. Một hàm có nhiều bản @typing.overload để mô tả đầu vào/đầu ra cho type checker; khi gọi runtime, phần implementation nào thực sự chạy?
A. Runtime chọn implementation theo return type
B. Overload phù hợp nhất tự chạy bằng runtime
C. Implementation không có @overload thực thi
D. Các overload được gọi tuần tự rồi hợp kết quả
Đáp án đúng: C

67. Hàm generic trả về cùng kiểu T nhận vào và muốn thể hiện quan hệ đầu vào/đầu ra cho type checker; cơ chế nào phù hợp?
A. Any ép output giữ kiểu input tự động
B. TypeVar T liên kết kiểu input và output
C. TypedDict liên kết kiểu đầu vào và đầu ra
D. Literal luôn suy luận mọi quan hệ kiểu
Đáp án đúng: B

68. Một base method trả self để hỗ trợ fluent API trên subclass và muốn annotation phản ánh subtype của caller; kiểu annotation nào phù hợp?
A. typing.Self giữ subtype lúc trả self
B. ClassVar giữ kiểu của kết quả method
C. Protocol tự sửa annotation lúc runtime
D. object luôn suy luận ra subtype của caller
Đáp án đúng: A

69. API nhận mode chỉ là chuỗi "r" hoặc "w" theo type checker và không cần runtime validation; annotation nào mô tả bộ giá trị đó?
A. Enum được sinh từ default value của hàm
B. str ép giá trị vào hai chuỗi đã quy định
C. Optional[str] loại mọi giá trị ngoài r và w
D. Literal["r", "w"] mô tả hai giá trị cụ thể
Đáp án đúng: D

70. Một thư viện muốn gắn metadata validation vào chú thích kiểu mà công cụ type checking vẫn hiểu kiểu cơ sở int; cú pháp nào phù hợp?
A. Final[int] thêm validator vào kiểu int
B. Required[int] kiểm tra int ở runtime
C. ClassVar[int] đặt metadata trên instance
D. Annotated gắn metadata vào kiểu int
Đáp án đúng: D

71. Decorator typing muốn giữ signature đầu vào của callable khi tạo wrapper nhận nhiều tham số bất kỳ; thành phần typing nào phù hợp?
A. ClassVar mô tả danh sách tham số hàm
B. LiteralString sao chép mọi kwargs từ hàm
C. ParamSpec giữ danh sách tham số callable
D. TypeGuard giữ signature của mọi decorator
Đáp án đúng: C

72. Một module Python 3.12+ dùng câu lệnh type Vector = list[float] để mô tả kiểu dữ liệu công khai; câu lệnh đó có vai trò gì?
A. type statement tạo một biến list rỗng
B. type statement khai báo một type alias
C. type statement tạo subclass của list
D. type statement tạo validator cho append
Đáp án đúng: B

73. Một lớp có data descriptor khai báo __get__ và __set__, đồng thời instance.__dict__ có key trùng tên; nguồn nào được ưu tiên lúc đọc thuộc tính?
A. Data descriptor hơn giá trị instance dict
B. Instance dict luôn được ưu tiên với cùng tên
C. Python cấm instance dict giữ key giống descriptor
D. Python bắt buộc gọi __getattr__ trước descriptor
Đáp án đúng: A

74. Descriptor chỉ có __get__ và không có __set__, trong khi instance dict có giá trị cùng key; điều gì thường xảy ra với lần tra cứu tên đó?
A. Instance dict có thể che non-data descriptor
B. Python raise AttributeError cho tên trùng nhau
C. Python tự xóa key trong instance dict
D. Non-data descriptor luôn đè lên instance dict
Đáp án đúng: A

75. Descriptor muốn biết tên field và class sở hữu trong thời điểm class được định nghĩa, thay vì đợi truy cập instance; hook nào được gọi cho mục đích này?
A. __init_subclass__ chạy trực tiếp trên descriptor
B. __getattr__ nhận owner class lúc định nghĩa
C. __new__ của instance truyền tên field cho descriptor
D. __set_name__ nhận owner class và tên field
Đáp án đúng: D

76. Một @property có setter để validate price, nhưng client ghi vào instance.__dict__ key price nhằm bỏ qua validation; vì sao getter vẫn có thể chạy khi đọc obj.price?
A. Property chỉ chạy khi dict chưa có price
B. Setter tự xóa key trùng tên khỏi dict
C. Property là data descriptor ưu tiên
D. __getattr__ gọi getter khi instance lỗi
Đáp án đúng: C

77. Một class dùng functools.cached_property cho tính toán đắt; so với @property thông thường, điểm khác quan trọng khi truy cập lặp là gì?
A. cached_property lưu kết quả trên instance
B. cached_property tính lại sau mỗi truy cập
C. cached_property chỉ lưu trong closure của class
D. cached_property lưu một kết quả chung của class
Đáp án đúng: A

78. Metaclass muốn cấp mapping đặc biệt để chứa namespace trước khi body class chạy, ví dụ giữ thứ tự khai báo; hook nào được gọi trước class body?
A. __enter__ chạy khi class được khai báo
B. __call__ tạo namespace khi có instance mới
C. __prepare__ cấp namespace cho class
D. __getattr__ trả mapping tại mỗi lần đọc
Đáp án đúng: C

79. Metaclass cần can thiệp khi code gọi MyClass(...) để tạo hoặc thay instance, không chỉ lúc class được định nghĩa; hook nào liên quan trực tiếp?
A. __prepare__ của metaclass tạo instance
B. __init_subclass__ thay luôn __call__
C. Metaclass.__call__ điều phối tạo instance
D. __get__ của instance tạo instance mới
Đáp án đúng: C

80. Base class muốn kiểm tra các subclass ngay thời điểm chúng được định nghĩa mà không cần custom metaclass; hook nào nên sử dụng?
A. __getattr__ của base chạy khi tạo subclass
B. __iter__ của base chạy khi định nghĩa subclass
C. __del__ của base chạy khi định nghĩa subclass
D. __init_subclass__ được gọi khi tạo subclass
Đáp án đúng: D

81. Class kế thừa abc.ABC và có @abstractmethod chưa được subclass triển khai; việc tạo instance của subclass thường dẫn đến tình trạng nào?
A. Abstract method tự có implementation mặc định
B. Runtime tự sinh method rỗng rồi tiếp tục
C. Instance được tạo trước, lỗi lúc gọi method
D. ABCMeta chặn instance còn abstract methods
Đáp án đúng: D

82. Hai base class có metaclass không tương thích, và class con muốn kế thừa cả hai bị lỗi lúc định nghĩa; ràng buộc nào giải thích sự cố đó?
A. Python cấm kế thừa từ hai class khác nhau
B. Metaclass phải hợp lệ với các base
C. Metaclass bị bỏ qua khi có nhiều lớp base
D. Metaclass chỉ dùng khi class không có base
Đáp án đúng: B
