# Monad và phép nối kết `flatMap` hoặc `bind`

Trong lập trình hàm (**Functional Programming**), một hàm có thể trả về giá trị thông thường như `Int`, nhưng cũng có thể trả về một **giá trị trong ngữ cảnh**: `Maybe Int` khi kết quả có thể vắng mặt, `Either Error Int` khi có thể thất bại, `[Int]` khi có nhiều khả năng, hoặc `IO Int` khi kết quả gắn với một hành động nhập xuất. Vấn đề xuất hiện khi **bước kế tiếp cần dùng giá trị của bước trước nhưng bản thân cũng trả về một ngữ cảnh**.

Ví dụ, đọc chuỗi `"24"` thành số nguyên có thể thất bại; nếu đọc được, ta tiếp tục kiểm tra số dương, rồi kiểm tra số chẵn và chia đôi. Ba bước phụ thuộc liên tiếp này đều có thể thất bại. Nếu chỉ dùng `map`, các lớp `Maybe` có thể lồng nhau; nếu tự viết các nhánh `case`, phần xử lý lỗi bị lặp. **`bind` (Haskell: `>>=`) hoặc `flatMap`** giúp diễn đạt trực tiếp việc **lấy giá trị từ một phép tính có ngữ cảnh rồi nối với một hàm cũng trả về ngữ cảnh**.

~~~haskell
import Text.Read (readMaybe)

halfIfEven :: Int -> Maybe Int
halfIfEven n =
  if even n then Just (n `div` 2) else Nothing

readThenHalf :: String -> Maybe Int
readThenHalf text =
  (readMaybe text :: Maybe Int) >>= halfIfEven

readThenHalf "24"     -- Just 12
readThenHalf "25"     -- Nothing
readThenHalf "hello"  -- Nothing
~~~

Đây là điểm khởi đầu của bài **“Monad và phép nối kết flatMap hoặc bind”**, thuộc chương **Monad** của module **FUNCTIONAL_PROGRAMMING**. Ta sẽ xây dựng tư duy từ kiểu hàm, theo dõi dữ liệu qua từng bước, kiểm tra các luật và phân biệt tác dụng phụ với cấu trúc hợp thành.

Sau bài học, bạn có thể:

- Đọc đúng kiểu của `>>=`/`flatMap` và hiểu vì sao nó khác `map`.
- Nối các phép tính phụ thuộc trong `Maybe`, `Either`, danh sách và `IO`; diễn giải cú pháp `do`.
- Hiểu `join`/`flatten` và hợp thành Kleisli (`>=>`) liên hệ với `bind` thế nào.
- Nhận diện ba **luật Monad** và áp dụng chúng khi suy luận, thiết kế API hoặc kiểm thử.
- Phân tích tính thuần, thứ tự hiệu ứng, đánh giá lười, dữ liệu bất biến và những đánh đổi khi áp dụng ý tưởng Monad trong ngôn ngữ đa phong cách.

## 1. Vấn đề thật sự: hàm trả về một ngữ cảnh

Xét ba hàm với đầu vào và đầu ra khác nhau:

~~~haskell
increment :: Int -> Int
increment x = x + 1

safeReciprocal :: Double -> Maybe Double
safeReciprocal 0 = Nothing
safeReciprocal x = Just (1 / x)

parseInteger :: String -> Maybe Int
parseInteger = readMaybe
~~~

`increment` trả một giá trị `Int` trực tiếp. Hai hàm còn lại trả `Maybe ...`, biểu diễn **có thể có kết quả** hoặc **không có kết quả**. Các phép tính này vẫn có thể là **hàm thuần**: `Nothing` không phải một tác dụng phụ, mà là **một nhánh giá trị** được biểu diễn bằng kiểu.

Giả sử cần kiểm tra một số nguyên dương rồi áp dụng một phép tính khác cũng có thể thất bại:

~~~haskell
positive :: Int -> Maybe Int
positive n = if n > 0 then Just n else Nothing
~~~

Nếu dùng `map` (`fmap`) để áp dụng `positive` cho một `Maybe Int`:

~~~haskell
fmap positive (Just 4)
-- Just (Just 4)

fmap positive (Just (-4))
-- Just Nothing

fmap positive Nothing
-- Nothing
~~~

Kết quả có kiểu **`Maybe (Maybe Int)`** vì `fmap` **giữ nguyên lớp ngữ cảnh bên ngoài**, còn hàm `positive` tự trả một `Maybe` mới. Đó không phải lỗi của `fmap`: nó đang thực hiện đúng hợp đồng.

Với `bind`:

~~~haskell
Just 4    >>= positive  -- Just 4
Just (-4) >>= positive  -- Nothing
Nothing   >>= positive  -- Nothing
~~~

Kết quả chỉ có kiểu **`Maybe Int`**. `bind` thực hiện hai việc có liên quan: **nối bước phụ thuộc** và **giải quyết việc lồng hai lớp ngữ cảnh cùng loại**, theo quy tắc của Monad đang dùng.

## 2. Chữ ký của `bind`: đọc từ trái qua phải

Trong Haskell:

~~~haskell
(>>=) :: Monad m => m a -> (a -> m b) -> m b
~~~

Diễn giải:

| Thành phần | Ý nghĩa |
| --- | --- |
| `m` | Ngữ cảnh/kiểu dữ liệu có triển khai Monad |
| `a` | Kiểu giá trị mà bước đầu có thể cung cấp |
| `b` | Kiểu giá trị của bước tiếp theo |
| `m a` | Phép tính đã ở ngữ cảnh, cung cấp giá trị kiểu `a` theo quy tắc của `m` |
| `a -> m b` | Hàm nhận **giá trị thường** và trả một **phép tính có ngữ cảnh** |
| `m b` | Kết quả của việc nối hai bước, giữ **một lớp ngữ cảnh `m`** |

Ký hiệu `m` ở đây là **type constructor** như `Maybe`, `Either String`, `[]`, `IO`, không phải một hàm xử lý đầu vào. Bước thứ hai **không có kiểu `a -> b`**: nó là `a -> m b`, bởi bản thân bước này có thể thiếu giá trị, thất bại hoặc tạo hành động mới.

Sơ đồ:

~~~text
       Bước thứ nhất                  Hàm chọn bước kế tiếp
           m a                 a --------------------> m b
            |                     ^                       ^
            +---------- >>= ------+-----------------------+
                                     kết quả: m b
~~~

Haskell viết `ma >>= f`. Một số ngôn ngữ/thư viện viết theo hướng đối tượng là `ma.flatMap(f)`. Hai tên diễn tả cùng **mẫu hợp thành** nếu kiểu dữ liệu có ngữ nghĩa Monad tương ứng, dù chi tiết API khác nhau.

### 2.1. Tại sao kết quả không phải `m (m b)`?

Nếu dùng `fmap`, kiểu là:

~~~haskell
fmap :: (a -> b) -> m a -> m b
~~~

Khi đầu ra của `f` cũng là ngữ cảnh `m b`, thay `b` bằng `m b` ta được:

~~~text
fmap f :: m a -> m (m b)      khi f :: a -> m b
~~~

`bind` thay vào đó cung cấp **`m b`**, thường được hiểu là kết quả của **map rồi flatten**.

## 3. `map`, `flatMap` và `join` khác nhau như thế nào?

Ba thao tác liên quan:

~~~haskell
fmap  :: Functor m => (a -> b) -> m a -> m b
(>>=) :: Monad m   => m a -> (a -> m b) -> m b
join  :: Monad m   => m (m a) -> m a
~~~

| Thao tác | Đầu vào điển hình | Kiểu kết quả |
| --- | --- | --- |
| `fmap f ma` | `f :: a -> b`, `ma :: m a` | `m b` |
| `fmap g ma` với `g :: a -> m b` | Hàm `g` tự tạo ngữ cảnh | `m (m b)` |
| `ma >>= g` | `g :: a -> m b` | `m b` |
| `join nested` | `nested :: m (m b)` | `m b` |

Với một Monad hợp lệ:

~~~haskell
ma >>= g = join (fmap g ma)

join nested = nested >>= id
~~~

Hai công thức trên là cách trình bày ý tưởng; dấu `=` biểu thị sự tương đương theo ngữ nghĩa và các luật của Monad. `join` **chỉ làm phẳng một lớp ngữ cảnh cùng loại**, không tự hòa trộn hai loại tùy ý như `Maybe (Either e a)` thành `Either e a`.

Ví dụ:

~~~haskell
join (Just (Just 5))
-- Just 5

join (Just Nothing :: Maybe (Maybe Int))
-- Nothing

join [[1,2],[3],[4,5]]
-- [1,2,3,4,5]
~~~

Với danh sách, `join` ghép một danh sách các danh sách thành một danh sách. Với `Maybe`, `join` giải quyết việc có **hai lần có thể vắng mặt**. Với `IO`, `join :: IO (IO a) -> IO a` nối hai lớp hành động theo ngữ nghĩa `IO`.

## 4. `Maybe` và chuỗi kiểm tra có thể thất bại

Một bài toán thực tế: nhận chuỗi điểm đầu vào, chuyển thành số nguyên, yêu cầu số dương, sau đó chỉ chấp nhận số chẵn và chia đôi. Mỗi bước có thể trả `Nothing`.

~~~haskell
import Text.Read (readMaybe)

parseInt :: String -> Maybe Int
parseInt = readMaybe

requirePositive :: Int -> Maybe Int
requirePositive n =
  if n > 0 then Just n else Nothing

halfEven :: Int -> Maybe Int
halfEven n =
  if even n then Just (n `div` 2) else Nothing

process :: String -> Maybe Int
process text =
  parseInt text
    >>= requirePositive
    >>= halfEven
~~~

Kết quả:

~~~haskell
process "24"    -- Just 12
process "25"    -- Nothing (lẻ)
process "-8"    -- Nothing (không dương)
process "abc"   -- Nothing (không phân tích được)
~~~

Theo từng bước với `"24"`:

~~~text
"24"
  |
  v
parseInt            --> Just 24
  |
  v
>>= requirePositive --> Just 24
  |
  v
>>= halfEven        --> Just 12
~~~

Nếu một bước là `Nothing`, các bước tiếp theo **không được gọi với một giá trị `Int`**. Đây là logic của `Maybe`, không phải một cơ chế ném ngoại lệ.

### 4.1. Viết thủ công để thấy giá trị của `bind`

~~~haskell
processWithoutBind :: String -> Maybe Int
processWithoutBind text =
  case parseInt text of
    Nothing -> Nothing
    Just n ->
      case requirePositive n of
        Nothing -> Nothing
        Just positiveN -> halfEven positiveN
~~~

Khi quy trình dài hơn, các nhánh `Nothing` lặp lại nhiều lần. `bind` **đóng gói quy tắc truyền kết quả hoặc dừng vì thiếu dữ liệu** vào chính kiểu `Maybe`, để logic nghiệp vụ trở nên tuyến tính và dễ đọc.

### 4.2. Định nghĩa trực giác của `bind` cho `Maybe`

~~~haskell
bindMaybe :: Maybe a -> (a -> Maybe b) -> Maybe b
bindMaybe Nothing  _ = Nothing
bindMaybe (Just x) f = f x
~~~

Hàm `bindMaybe` cho thấy:

1. `Nothing` không có giá trị `a` để truyền tiếp, nên trả `Nothing`.
2. `Just x` cung cấp `x` cho hàm `f`.
3. `f` đã trả `Maybe b` nên không cần bọc thêm `Just`.

Đây là một phép biến đổi **thuần túy**. Không có truy cập mạng, thao tác tệp hay trạng thái toàn cục nào bắt buộc trong Monad `Maybe`.

## 5. `Either`: nối bước và giữ thông tin lỗi

Trong khi `Maybe` chỉ cho biết có hay không có kết quả, `Either e a` có thể giữ **thông tin lỗi** ở nhánh `Left e` và **thành công** ở nhánh `Right a`.

~~~haskell
import Text.Read (readMaybe)

readAge :: String -> Either String Int
readAge text =
  case readMaybe text of
    Nothing -> Left "Tuoi phai la so nguyen"
    Just n  -> Right n

checkAge :: Int -> Either String Int
checkAge n
  | n < 0     = Left "Tuoi khong duoc am"
  | n < 18    = Left "Chua du tuoi"
  | otherwise = Right n

classifyAdult :: Int -> Either String String
classifyAdult n =
  Right (if n >= 65 then "senior" else "adult")

validateCustomer :: String -> Either String String
validateCustomer input =
  readAge input
    >>= checkAge
    >>= classifyAdult
~~~

Kết quả:

~~~haskell
validateCustomer "30"
-- Right "adult"

validateCustomer "70"
-- Right "senior"

validateCustomer "17"
-- Left "Chua du tuoi"

validateCustomer "invalid"
-- Left "Tuoi phai la so nguyen"
~~~

Với `Either e`, `bind` theo hành vi:

~~~haskell
bindEither :: Either e a -> (a -> Either e b) -> Either e b
bindEither (Left err) _ = Left err
bindEither (Right x)  f = f x
~~~

Khi đã có `Left`, thông tin lỗi được giữ và hàm bước tiếp theo **không nhận giá trị thành công để xử lý**.

**Lưu ý:** Monad chuẩn của `Either` thể hiện kiểu xử lý **lỗi đầu tiên theo luồng phụ thuộc**. Nếu muốn **gom tất cả lỗi của các trường độc lập**, một kiểu `Validation` với Applicative tích lũy lỗi thường phù hợp hơn. Không nên kỳ vọng `>>=` của `Either` tự tổng hợp mọi lỗi ở các bước chưa được chạy.

## 6. Danh sách: `bind` kết hợp nhiều khả năng

Với `[]`, một giá trị `[a]` biểu diễn **nhiều khả năng**. Nếu mỗi khả năng lại tạo ra **một danh sách kết quả**, `bind` áp dụng hàm cho từng phần tử rồi **nối các danh sách kết quả**.

~~~haskell
choices :: Int -> [Int]
choices x = [x, x + 10]

[1,2] >>= choices
-- [1,11,2,12]
~~~

Các bước:

~~~text
[1,2]
   |\
   | \--> choices 1 = [1,11]
   +----> choices 2 = [2,12]
             |
             v
         [1,11,2,12]
~~~

Khác `Maybe`/`Either`, ở đây kết quả có thể chứa **nhiều phần tử**, thậm chí cùng một giá trị xuất hiện nhiều lần. Thứ tự của danh sách kết quả cũng có ý nghĩa.

Ví dụ tạo các cặp tọa độ từ hai tập giá trị:

~~~haskell
coordinates :: [(Int, Char)]
coordinates =
  [1,2] >>= \x ->
  ['A','B'] >>= \y ->
  pure (x,y)

-- [(1,'A'),(1,'B'),(2,'A'),(2,'B')]
~~~

Hàm `pure (x,y)` đối với danh sách tương đương một danh sách **đúng một khả năng** `[(x,y)]`. `>>=` ghép các nhánh lại theo thứ tự.

Vì thế, `bind` **không đồng nghĩa với "dừng nếu lỗi"**. Nó là phép nối kết với **ngữ nghĩa riêng của ngữ cảnh**: `Maybe` xử lý thiếu dữ liệu, `Either` truyền lỗi, danh sách mở rộng các khả năng.

## 7. `IO`: nối các hành động có thứ tự

`IO a` không phải giá trị `a` thông thường. Nó biểu diễn **một hành động** có thể tương tác với thế giới bên ngoài và cung cấp giá trị kiểu `a` khi được thực thi bởi runtime.

~~~haskell
main :: IO ()
main =
  getLine >>= \name ->
  putStrLn ("Xin chao, " ++ name)
~~~

Chữ ký:

~~~haskell
getLine  :: IO String
putStrLn :: String -> IO ()
~~~

Từ `getLine :: IO String`, `bind` chuyển chuỗi được đọc cho hàm `\name -> putStrLn ...`, mà hàm này trả một **hành động `IO ()`**. Kết quả toàn bộ cũng là `IO ()`.

`bind` trong `IO` giữ **thứ tự hiệu ứng quan sát được**: bước đọc phải cung cấp chuỗi thì mới xác định được nội dung cần in. Nó không loại bỏ hiệu ứng; nó **biểu diễn và hợp thành** chúng bằng kiểu.

### 7.1. Tách tính toán thuần khỏi ranh giới I/O

~~~haskell
greeting :: String -> String
greeting name = "Xin chao, " ++ name

main :: IO ()
main =
  getLine >>= \name ->
  putStrLn (greeting name)
~~~

`greeting` là hàm thuần; chỉ cần đầu vào để suy luận và kiểm thử. `getLine`, `putStrLn` là các hành động tương tác bên ngoài. Cách phân tách này thường được gọi là **functional core, imperative shell**: lõi nghiệp vụ dùng biến đổi giá trị, phần biên chịu trách nhiệm nhận và phát hiệu ứng.

Không nên hiểu `IO` có khả năng bảo đảm một hành động sẽ luôn thành công. Lỗi đọc tệp, lỗi mạng hoặc ngoại lệ vẫn có thể xảy ra; `bind` xác định cách nối hành động theo ngữ nghĩa `IO`, còn xử lý lỗi cần các cơ chế phù hợp.

## 8. Cú pháp `do`: cách viết dễ đọc của chuỗi `bind`

Khi có nhiều bước phụ thuộc, viết `>>=` lồng nhau khiến mã khó theo dõi:

~~~haskell
program :: IO ()
program =
  getLine >>= \first ->
  getLine >>= \second ->
  putStrLn (first ++ " " ++ second)
~~~

Haskell cho phép diễn đạt bằng `do`:

~~~haskell
program :: IO ()
program = do
  first  <- getLine
  second <- getLine
  putStrLn (first ++ " " ++ second)
~~~

Ở đây:

- `first <- getLine` lấy kết quả kiểu `String` từ hành động `IO String` và đặt tên `first` trong phạm vi còn lại.
- `second <- getLine` thực hiện hành động thứ hai, có thể dùng giá trị trước trong các bước sau.
- `putStrLn ...` là hành động cuối cùng, tạo ra kết quả kiểu `IO ()`.

**Dấu `<-` trong `do` không phải phép gán biến có thể sửa** theo nghĩa mệnh lệnh. Nó là cú pháp để **ràng buộc kết quả của một hành động/giá trị Monad** vào tên có phạm vi, tương ứng một lời gọi `>>=` trong cách viết đơn giản này.

### 8.1. `do` dùng được với `Maybe`, không chỉ `IO`

~~~haskell
import Text.Read (readMaybe)

sumInputs :: String -> String -> Maybe Int
sumInputs first second = do
  x <- readMaybe first
  y <- readMaybe second
  pure (x + y)
~~~

Kết quả:

~~~haskell
sumInputs "12" "30" -- Just 42
sumInputs "12" "abc" -- Nothing
~~~

Biểu thức tương đương khi bỏ `do`:

~~~haskell
sumInputs first second =
  readMaybe first >>= \x ->
  readMaybe second >>= \y ->
  pure (x + y)
~~~

`pure` đưa **giá trị tổng thông thường** vào cùng ngữ cảnh `Maybe`; không đọc dữ liệu bên ngoài và không tự gây hiệu ứng. Cú pháp `do` xuất hiện trong nhiều thư viện và kiểu Monad vì nó diễn đạt **đường đi dữ liệu qua các bước**.

### 8.2. `do` không có nghĩa mọi bước đều cần Monad

Nếu các kết quả độc lập, ta có thể dùng Applicative:

~~~haskell
import Text.Read (readMaybe)

sumInputsApplicative :: String -> String -> Maybe Int
sumInputsApplicative first second =
  (+) <$> readMaybe first <*> readMaybe second
~~~

Hai đầu vào được phân tích độc lập. Chỉ khi **cần kết quả bước trước để xác định phép tính tiếp theo** thì `bind` thể hiện rõ sức mạnh bổ sung của Monad. Dù một Monad có thể biểu diễn cả hai cách, dùng abstraction phù hợp giúp bộc lộ cấu trúc phụ thuộc và đôi khi tạo cơ hội tối ưu hoặc tích lũy lỗi tốt hơn.

## 9. Hợp thành Kleisli: nối những hàm `a -> m b`

Trong lập trình hàm thông thường, có thể hợp thành:

~~~haskell
f :: a -> b
g :: b -> c
g . f :: a -> c
~~~

Nhưng hai hàm có ngữ cảnh:

~~~text
f : a -> m b
g : b -> m c
~~~

không hợp thành trực tiếp bằng `(.)`, vì kết quả của `f` là `m b`, trong khi `g` cần một giá trị `b`. **Kleisli composition** giải quyết đúng chỗ lệch kiểu này.

Trong Haskell:

~~~haskell
import Control.Monad ((>=>))

(>=>) :: Monad m => (a -> m b) -> (b -> m c) -> a -> m c
~~~

Với hai hàm `f`, `g`:

~~~haskell
(f >=> g) x = f x >>= g
~~~

Ví dụ:

~~~haskell
import Control.Monad ((>=>))
import Text.Read (readMaybe)

parseInt :: String -> Maybe Int
parseInt = readMaybe

positive :: Int -> Maybe Int
positive n = if n > 0 then Just n else Nothing

halfEven :: Int -> Maybe Int
halfEven n = if even n then Just (n `div` 2) else Nothing

pipeline :: String -> Maybe Int
pipeline = parseInt >=> positive >=> halfEven

pipeline "12"  -- Just 6
pipeline "-2"  -- Nothing
~~~

Biểu thức này cho thấy `bind` có thể coi là cách **nối một giá trị Monad với bước tiếp theo**, còn `>=>` là cách **nối hai hàm trả về Monad** thành một hàm mới cùng dạng. Nó giúp xây pipeline từ các phép biến đổi thuần và phân tách trách nhiệm.

## 10. Ba luật Monad: điều kiện để phép nối kết nhất quán

Một kiểu có `pure`/`return` và `>>=` được coi là Monad đúng nghĩa khi tuân theo các **luật đại số**. Các luật giúp suy luận rằng một số phép biến đổi cú pháp không làm đổi ý nghĩa quan sát được.

Giả sử `m` là giá trị trong Monad, `f`, `g` là các hàm trả kết quả Monad, `x` là giá trị thông thường:

| Luật | Biểu thức | Ý nghĩa |
| --- | --- | --- |
| **Đơn vị trái** (*left identity*) | `pure x >>= f = f x` | Đưa x vào ngữ cảnh rồi nối f không thêm hành vi |
| **Đơn vị phải** (*right identity*) | `m >>= pure = m` | Nối với phép chỉ đưa giá trị về ngữ cảnh không thay đổi phép tính |
| **Kết hợp** (*associativity*) | `(m >>= f) >>= g = m >>= (\x -> f x >>= g)` | Đổi cách nhóm những bước nối kết không làm thay đổi ngữ nghĩa |

Các luật nói về **sự tương đương theo ngữ nghĩa của Monad**; với các hành động `IO`, phải xét cùng hành vi quan sát và thứ tự hiệu ứng. Không thể thay các luật bằng mỗi việc so sánh chuỗi in ra của một vài ví dụ.

### 10.1. Đơn vị trái

~~~haskell
pure 4 >>= (\n -> Just (n * 2)) :: Maybe Int
-- Just 8

(\n -> Just (n * 2)) 4
-- Just 8
~~~

`pure` của `Maybe` là `Just`. Vì vậy `Just 4 >>= f` tương đương `f 4`.

### 10.2. Đơn vị phải

~~~haskell
Just 9 >>= pure
-- Just 9

Nothing >>= pure
-- Nothing
~~~

`pure` không nên gây thêm nhánh lỗi, biến mất giá trị hoặc thực thi tác dụng phụ mới.

### 10.3. Luật kết hợp

~~~haskell
positive n = if n > 0 then Just n else Nothing
halfEven n = if even n then Just (n `div` 2) else Nothing

left  = (Just 12 >>= positive) >>= halfEven
right = Just 12 >>= (\n -> positive n >>= halfEven)

-- Cả hai đều cho Just 6.
~~~

Lưu ý đây là **tính kết hợp của phép nối kết Monad**, không phải khẳng định phép cộng floating-point bên trong mọi callback luôn kết hợp. Nếu `f` và `g` tính toán trên `Double`, các biểu thức số cụ thể vẫn chịu sai số làm tròn; luật Monad liên quan đến **cách nhóm bind khi giữ nguyên thứ tự và ngữ nghĩa các bước**.

### 10.4. Dùng luật để thiết kế và kiểm thử API

Nếu tự xây dựng một kiểu có `flatMap`, ba luật này là điều kiện cần kiểm tra. Ví dụ, nếu `flatMap` lặng lẽ nhân đôi một hiệu ứng khi nối thêm `pure`, luật đơn vị phải có thể bị vi phạm.

Không chỉ kiểm tra ba giá trị mẫu; với API tự định nghĩa, cần tập kiểm thử đại diện hoặc property-based tests, đặc biệt khi ngữ cảnh có lỗi, thứ tự, khả năng phát sinh nhiều kết quả hoặc tài nguyên bên ngoài.

## 11. `Functor`, `Applicative`, `Monad`: khác nhau ở kiểu của bước tiếp theo

Ba cấu trúc thường được học theo độ biểu đạt tăng dần:

| Cấu trúc | Thao tác cốt lõi | Khi nào phù hợp |
| --- | --- | --- |
| **Functor** | `fmap :: (a -> b) -> m a -> m b` | Biến đổi giá trị trong ngữ cảnh bằng **hàm thường** |
| **Applicative** | `pure :: a -> m a`, `<*> :: m (a -> b) -> m a -> m b` | Kết hợp các phép tính có **cấu trúc đã xác định** |
| **Monad** | `(>>=) :: m a -> (a -> m b) -> m b` | Kết quả của bước đầu có thể **quyết định bước tiếp theo** |

Trong Haskell hiện đại, có mối quan hệ lớp kiểu:

~~~haskell
class Functor f => Applicative f where ...
class Applicative m => Monad m where ...
~~~

Monad là lớp có khả năng diễn đạt thêm so với Applicative. Nhưng **không phải mọi pipeline đều nên dùng `bind`**: nếu các phép tính độc lập và không cần cấu trúc hiệu ứng phụ thuộc, biểu thức Applicative có thể rõ ràng hơn, đồng thời cho phép những kiểu như `Validation` tích lũy lỗi.

### 11.1. Tình huống Applicative là đủ

~~~haskell
import Text.Read (readMaybe)

addParsed :: String -> String -> Maybe Int
addParsed a b =
  (+) <$> readMaybe a <*> readMaybe b
~~~

Việc phân tích `a` không quyết định có nên phân tích `b` theo quy tắc nào. Hai kết quả được kết hợp bằng một hàm thuần.

### 11.2. Tình huống Monad cần thiết

~~~haskell
import Text.Read (readMaybe)

readVector :: String -> Maybe [Int]
readVector countText = do
  count <- readMaybe countText
  if count >= 0 && count <= 1000
    then pure [1 .. count]
    else Nothing
~~~

Ta phải **biết `count`** để quyết định tạo danh sách nào. Phép tính kế tiếp phụ thuộc giá trị đã giải ra. `Monad` diễn đạt mối phụ thuộc này trực tiếp.

## 12. Viết `flatMap` trong TypeScript: `Option` tối giản

TypeScript không có lớp kiểu `Monad` dựng sẵn như Haskell, nhưng có thể triển khai thao tác tương ứng trên một kiểu `Option`. Dưới đây là ví dụ **độc lập**, dùng discriminated union để biểu diễn có/không có giá trị:

~~~typescript
type Option<T> =
  | Readonly<{ kind: "some"; value: T }>
  | Readonly<{ kind: "none" }>;

const some = <T>(value: T): Option<T> => ({
  kind: "some",
  value
});

const none = <T>(): Option<T> => ({ kind: "none" });

function map<A, B>(
  source: Option<A>,
  f: (value: A) => B
): Option<B> {
  return source.kind === "some"
    ? some(f(source.value))
    : none<B>();
}

function flatMap<A, B>(
  source: Option<A>,
  f: (value: A) => Option<B>
): Option<B> {
  return source.kind === "some"
    ? f(source.value)
    : none<B>();
}

function parseIntStrict(text: string): Option<number> {
  const trimmed = text.trim();
  if (!/^[+-]?\d+$/.test(trimmed)) return none<number>();
  const value = Number(trimmed);
  return Number.isSafeInteger(value)
    ? some(value)
    : none<number>();
}

function positive(n: number): Option<number> {
  return n > 0 ? some(n) : none<number>();
}

function halfIfEven(n: number): Option<number> {
  return n % 2 === 0 ? some(n / 2) : none<number>();
}

function process(text: string): Option<number> {
  return flatMap(
    flatMap(parseIntStrict(text), positive),
    halfIfEven
  );
}

console.log(process("24"));   // { kind: "some", value: 12 }
console.log(process("-8"));   // { kind: "none" }
console.log(process("25"));   // { kind: "none" }
console.log(process("abc"));  // { kind: "none" }
~~~

**`map`** tự đặt giá trị trả về của `f` vào `some(...)`; **`flatMap`** trả **trực tiếp** kết quả kiểu `Option<B>` mà `f` đã tạo, nên không sinh `Option<Option<B>>`.

Các hàm này không đọc biến toàn cục hay gọi I/O. `Option` trả về các giá trị mới thay vì sửa object đầu vào, giúp việc suy luận bằng **pure function** và **dữ liệu bất biến** thuận lợi hơn. Tuy nhiên, `readonly` của TypeScript là bảo đảm kiểm tra kiểu ở thời điểm biên dịch, không tự làm object bất biến sâu ở runtime.

### 12.1. Cài đặt `join` từ `flatMap`

~~~typescript
function join<T>(nested: Option<Option<T>>): Option<T> {
  return flatMap(nested, (inner) => inner);
}

console.log(join(some(some(3))));
// { kind: "some", value: 3 }

console.log(join(some(none<number>())));
// { kind: "none" }
~~~

Tương tự Haskell `join = (>>= id)`: hàm đồng nhất đưa `Option<T>` bên trong trở thành kết quả trực tiếp.

### 12.2. Luật Monad dưới dạng `flatMap`

Với `of = some`, `flatMap` và các hàm thuần `f`, `g`:

~~~typescript
// Đơn vị trái
flatMap(some(x), f)  // tương đương f(x)

// Đơn vị phải
flatMap(ma, some)    // tương đương ma

// Kết hợp
flatMap(flatMap(ma, f), g)
// tương đương
flatMap(ma, (x) => flatMap(f(x), g))
~~~

Trong đoạn này `x`, `ma`, `f`, `g` là ký hiệu minh họa, không phải các biến được khai báo để chạy độc lập. Khi viết kiểm thử thật, phải cấp giá trị và so sánh theo **ngữ nghĩa kết quả**, chẳng hạn cùng nhánh `none` hoặc cùng `some(value)`, chứ không so sánh địa chỉ object.

## 13. `Promise.then` cũng nối kết, nhưng cần hiểu ngữ nghĩa

JavaScript Promise hỗ trợ cách nối kết:

~~~typescript
function fetchId(): Promise<number> {
  return Promise.resolve(7);
}

function fetchLabel(id: number): Promise<string> {
  return Promise.resolve(`ID-${id}`);
}

const label: Promise<string> =
  fetchId().then((id) => fetchLabel(id));

label.then(console.log); // "ID-7"
~~~

Callback của `.then` trả `Promise<string>`, nhưng kết quả cuối vẫn là **`Promise<string>`**, không thành `Promise<Promise<string>>` theo cách quan sát của API. Điều này **giống mẫu nối kết `flatMap`**.

Dù vậy, **Promise là một cơ chế runtime cụ thể**:

- Promise **có thể bắt đầu công việc ngay khi được tạo**, không bảo đảm trì hoãn toàn bộ tác vụ tới lúc consumer yêu cầu.
- `.then` lập lịch callback và có quy tắc **hấp thụ Promise/thenable**; chi tiết này rộng hơn phép làm phẳng một cấu trúc dữ liệu thuần đơn giản.
- Lỗi của Promise được biểu diễn qua trạng thái **rejected**, khác với kiểu `Either` có `Left` là giá trị thuần.
- Promise có thể bao quanh tác vụ I/O hoặc thao tác dùng chung, nên gọi `.then` không biến phép tính thành hàm thuần.

Nếu cần **mô tả tác vụ trì hoãn**, có thể dùng kiểu `Task<A> = () => Promise<A>` trong thiết kế ứng dụng hoặc một thư viện hiệu ứng chuyên dụng. Tuy nhiên, luật và hành vi tài nguyên của từng thư viện cần được đánh giá riêng; chỉ một phương thức tên `flatMap` chưa đủ chứng minh cả kiểu tuân theo mọi luật Monad.

## 14. Thứ tự hiệu ứng và điều kiện để biến đổi chương trình

Các phép chuyển đổi dựa trên luật Monad thường **giữ nguyên thứ tự logic của các bước phụ thuộc**. Nó **không** cho phép tùy tiện hoán đổi thứ tự của hai hành động có hiệu ứng.

~~~haskell
main :: IO ()
main = do
  putStrLn "A"
  putStrLn "B"
~~~

Đổi vị trí hai dòng sẽ in `"B"` trước `"A"`, tức **thay đổi hành vi quan sát được**. Luật kết hợp của `bind` nói về việc đổi **dấu ngoặc** trong phép nối, không phải **giao hoán** hai hành động.

So sánh:

~~~text
(ma >>= f) >>= g           -- nhóm trái

ma >>= (\x -> f x >>= g)   -- nhóm phải
~~~

Hai biểu thức giữ cùng **chuỗi phụ thuộc**. Nhưng:

~~~text
do { a <- first; b <- second; pure (a,b) }

do { b <- second; a <- first; pure (a,b) }
~~~

hai cách trên có thể khác nhau nếu `first` và `second` là các hành động hiệu ứng không giao hoán.

Tương tự, `bind` không tự cho phép **song song hóa mọi bước**. Bước sau có thể cần giá trị bước trước để quyết định **có làm gì, gọi API nào hay dùng thông số nào**. Khi có các tác vụ độc lập, `Applicative` hoặc API song song có hợp đồng rõ ràng có thể phù hợp hơn.

### 14.1. Phân biệt lỗi, hiệu ứng và trạng thái

| Ngữ cảnh | `bind` diễn đạt điều gì? | Điều không nên suy ra |
| --- | --- | --- |
| `Maybe` | Chuyển tiếp giá trị nếu có | Mọi `Nothing` là ngoại lệ runtime |
| `Either e` | Chuyển tiếp thành công; giữ nhánh lỗi | Mọi lỗi được tích lũy |
| `[]` | Mở rộng và gộp các khả năng | Chỉ có tối đa một kết quả |
| `IO` | Nối các hành động theo ngữ nghĩa I/O | Hành động luôn thành công hoặc không gây hiệu ứng |
| `Option` tự định nghĩa | Nối các bước thuần có/không giá trị | Kiểu tự động có mọi luật nếu chưa kiểm chứng |

**Monad là giao diện về cách hợp thành phép tính có ngữ cảnh**, không đồng nghĩa với "thứ gây side effect". `Maybe`, `Either` và danh sách có thể dùng hoàn toàn thuần, trong khi `IO` mô hình hóa tác dụng phụ tường minh.

## 15. Đánh đổi về hiệu năng, đệ quy và đánh giá lười

`bind` mang lại cách mô tả chuỗi bước mạch lạc nhưng không tự bảo đảm tối ưu về bộ nhớ, độ trễ hay tính kết thúc.

**Với danh sách**, mỗi bước `>>=` có thể nhân số lượng kết quả. Ví dụ nếu một hàm trả hai lựa chọn cho mỗi đầu vào, nhiều bước liên tiếp có thể tạo **số nhánh tăng theo cấp số nhân**. Khi cần tìm một phần kết quả, nên cân nhắc cách sinh và cắt tỉa, cũng như thứ tự duyệt.

~~~haskell
choices :: Int -> [Int]
choices n = [n, n + 1]

take 8 ([0] >>= choices >>= choices >>= choices)
-- [0,1,1,2,1,2,2,3]
~~~

Tính lười của danh sách Haskell cho phép **tiêu thụ tiền tố hữu hạn** trong nhiều pipeline; tuy nhiên, một nhánh vô hạn hoặc không kết thúc có thể khiến các nhánh sau **không bao giờ được xét** tùy chiến lược duyệt. `bind` không tự cung cấp tìm kiếm công bằng (*fair search*).

**Với `Maybe`/`Either`**, chi phí nối bước thường nhỏ, nhưng thuật toán trong callback có thể rất đắt hoặc không kết thúc. Hàm thuần vẫn có thể có đệ quy vô hạn; `flatMap` không tự giải quyết bài toán này.

**Với `IO`/tác vụ bất đồng bộ**, độ trễ phụ thuộc thao tác thực tế, chính sách lập lịch, hủy, timeout, retry và kiểm soát tài nguyên. Nối kết tường minh giúp thấy sự phụ thuộc, còn thiết kế hiệu năng đòi công cụ thích hợp với runtime.

**Với trạng thái bất biến**, mỗi bước có thể trả một trạng thái mới; chi phí sao chép lớn có thể được giảm bằng cấu trúc dữ liệu chia sẻ có kiểm soát. Không nên suy ra rằng "mọi Monad đều chậm" hoặc "mọi bước `bind` đều không cấp phát": điều đó phụ thuộc triển khai, trình biên dịch và mô hình dữ liệu.

## 16. Những ngộ nhận cần tránh

| Nhận định | Cách hiểu đúng |
| --- | --- |
| “Monad chỉ dùng cho I/O.” | `Maybe`, `Either`, danh sách và nhiều cấu trúc thuần cũng có Monad. |
| “`bind` luôn giải nén rồi trả giá trị thường.” | Kết quả có kiểu **`m b`**, vẫn ở trong ngữ cảnh. |
| “`map` và `flatMap` khác nhau ở tên.” | `map` nhận `a -> b`; `flatMap` nhận `a -> m b`, rồi nối/phẳng theo ngữ cảnh. |
| “`flatMap` luôn giống nối danh sách.” | Nối danh sách là ngữ nghĩa của `[]`; `Maybe` và `Either` có quy tắc khác. |
| “`join` làm phẳng được mọi hai ngữ cảnh.” | `join` của Monad tổng quát có kiểu `m (m a) -> m a`, cùng một `m`. |
| “Viết `do` có nghĩa đã tạo biến có thể gán lại.” | `<-` trong `do` ràng buộc kết quả vào tên, không phải phép gán cập nhật. |
| “Luật kết hợp cho phép đảo thứ tự hai thao tác I/O.” | Luật kết hợp chỉ đổi nhóm bind, không cho phép đổi thứ tự hiệu ứng. |
| “Monad nào cũng chạy song song được.” | Bước sau có thể phụ thuộc dữ liệu bước trước; cần xét ngữ nghĩa và API riêng. |
| “Dùng Monad sẽ tự động gom mọi lỗi kiểm tra.” | `Either` Monad chuẩn truyền một lỗi theo luồng; tích lũy lỗi độc lập thường dùng Validation Applicative. |
| “Một `Promise.then` thuần vì giống `flatMap`.” | Promise có lập lịch và có thể bao quanh I/O; cần xét thời điểm thực thi và hiệu ứng. |
| “Chỉ cần đặt tên phương thức là `flatMap` thì kiểu trở thành Monad.” | Triển khai phải có `pure` thích hợp và giữ ba luật Monad. |

## 17. Thực hành có lời giải

### Bài 1 — Phân biệt `map` và `bind`

Cho:

~~~haskell
f :: Int -> Maybe Int
f n = if n > 0 then Just (n * 2) else Nothing
~~~

Hãy cho kiểu và kết quả của:

~~~haskell
A. fmap f (Just 3)
B. Just 3 >>= f
C. Just (-3) >>= f
~~~

**Lời giải:** A có kiểu `Maybe (Maybe Int)` và kết quả `Just (Just 6)`. B có kiểu `Maybe Int`, kết quả `Just 6`. C có kiểu `Maybe Int`, kết quả `Nothing`. `fmap` giữ lớp `Maybe` ngoài; `bind` nối với lớp `Maybe` mới.

### Bài 2 — Phát hiện bước nào thất bại

Cho:

~~~haskell
checkEven :: Int -> Maybe Int
checkEven n = if even n then Just n else Nothing

increase :: Int -> Maybe Int
increase n = Just (n + 1)

pipeline :: Int -> Maybe Int
pipeline n = Just n >>= checkEven >>= increase
~~~

**Câu hỏi:** `pipeline 4` và `pipeline 5` là gì?

**Đáp án:** `pipeline 4` là `Just 5`; `pipeline 5` là `Nothing`, vì `checkEven 5` trả `Nothing`, nên bước `increase` không được gọi với giá trị thành công.

### Bài 3 — Nối hai hàm bằng Kleisli composition

Giả sử:

~~~haskell
import Text.Read (readMaybe)
import Control.Monad ((>=>))

parseInt :: String -> Maybe Int
parseInt = readMaybe

halfEven :: Int -> Maybe Int
halfEven n = if even n then Just (n `div` 2) else Nothing
~~~

Hãy viết một hàm `String -> Maybe Int` bằng `>=>`.

**Lời giải:**

~~~haskell
parseThenHalf :: String -> Maybe Int
parseThenHalf = parseInt >=> halfEven

parseThenHalf "8"   -- Just 4
parseThenHalf "7"   -- Nothing
~~~

### Bài 4 — Danh sách mở rộng khả năng

Tính tay:

~~~haskell
[1,2] >>= (\x -> [x, x * 10])
~~~

**Đáp án:** `[1,10,2,20]`. Hàm được áp dụng với `1` rồi `2`, mỗi kết quả là một danh sách; các danh sách kết quả được nối theo thứ tự.

### Bài 5 — Viết `do` thành `bind`

~~~haskell
sumMaybe :: Maybe Int -> Maybe Int -> Maybe Int
sumMaybe left right = do
  a <- left
  b <- right
  pure (a + b)
~~~

**Lời giải:**

~~~haskell
sumMaybe left right =
  left >>= \a ->
  right >>= \b ->
  pure (a + b)
~~~

Đây là chuỗi hai phép ràng buộc; nếu một đối số là `Nothing`, kết quả là `Nothing`.

### Bài 6 — Kiểm tra ba luật Monad

Cho `m = Just 4`, `f x = Just (x+1)` và `g x = if even x then Just (x*2) else Nothing`. Hãy tính hai phía của:

~~~haskell
(m >>= f) >>= g
m >>= (\x -> f x >>= g)
~~~

**Lời giải:** `m >>= f` là `Just 5`; áp dụng `g 5` ra `Nothing`. Ở phía phải, `f 4` ra `Just 5` và `>>= g` cũng ra `Nothing`. Hai phía cùng `Nothing`, minh họa luật kết hợp. Một trường hợp cụ thể **không phải chứng minh tổng quát** cho một Monad bất kỳ.

### Bài 7 — Lựa chọn Applicative hay Monad

Một hệ thống nhận **tên** và **số điện thoại**, hai trường có thể được kiểm tra độc lập; hệ thống khác lấy **mã quốc gia** rồi chọn bộ quy tắc kiểm tra số điện thoại tùy theo mã đó. Nên ưu tiên mô hình nào?

**Gợi ý:** trường độc lập phù hợp **Applicative** (đặc biệt nếu muốn tích lũy nhiều lỗi bằng `Validation`). Khi cần mã quốc gia **để quyết định hàm kiểm tra ở bước kế**, **Monad/flatMap** thể hiện rõ sự phụ thuộc; kiểu trả về và chính sách xử lý lỗi cụ thể phải được thiết kế tương ứng.

## 18. Checklist khi dùng `flatMap` hoặc `bind`

Trước khi nối các bước xử lý, hãy hỏi:

1. **Ngữ cảnh là gì?** Có thể thiếu giá trị (`Maybe`), báo lỗi (`Either`), nhiều kết quả (`[]`), hay thực thi hiệu ứng (`IO`/Task)?
2. **Hàm ở bước tiếp theo trả về giá trị thường hay giá trị có ngữ cảnh?** Dùng `map` cho `a -> b`; dùng `bind` cho `a -> m b`.
3. **Các bước có thực sự phụ thuộc nhau không?** Nếu độc lập, `Applicative` có thể biểu đạt cấu trúc tốt hơn.
4. **Có đang vô tình tạo ngữ cảnh lồng nhau không?** Cần `join`/`flatMap`, hay phải giữ lớp lồng nhau vì nó có ý nghĩa nghiệp vụ?
5. **Các luật Monad có được giữ không?** Đặc biệt khi tự triển khai một kiểu `Option`, `Result`, `Task` hoặc trạng thái.
6. **Thứ tự hiệu ứng có quan trọng không?** Đổi dấu ngoặc bind khác với hoán đổi hai hành động.
7. **Lỗi được xử lý ra sao?** Trả `Nothing`, giữ `Left`, ném ngoại lệ, retry hay tích lũy lỗi là các hợp đồng khác nhau.
8. **Có giới hạn về thời gian và bộ nhớ không?** Danh sách có thể nở số nhánh; I/O có thể timeout; đệ quy/lazy có thể không kết thúc.
9. **Lõi tính toán đã thuần và dễ kiểm thử chưa?** Giữ bất biến dữ liệu và tách biên hiệu ứng giúp việc suy luận rõ hơn.

**Monad cung cấp một cách nối kết thống nhất cho các hàm dạng `a -> m b`.** `bind`/`flatMap` nhận kết quả bước trước trong ngữ cảnh, đưa giá trị vào bước tiếp theo và giữ kết quả ở **một ngữ cảnh cùng loại** theo các quy tắc của Monad. Nhờ đó, ta diễn đạt được chuỗi kiểm tra có thể thất bại, những lựa chọn tạo nhiều kết quả, hành động I/O phụ thuộc và pipeline nghiệp vụ dưới cùng một mô hình. Giá trị của phương pháp nằm ở **kiểu dữ liệu tường minh, luật hợp thành rõ ràng và kiểm soát được sự phụ thuộc lẫn tác dụng phụ**.
